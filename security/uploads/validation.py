import hashlib
import re
import unicodedata

from dataclasses import dataclass
from collections.abc import Mapping
from types import MappingProxyType
from typing import BinaryIO


CHUNK_SIZE = 1024 * 1024
MAX_FILENAME_UTF16_UNITS = 255
_WINDOWS_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
})
_INVALID_FILENAME_CHARACTERS = frozenset('<>:"/\\|?*')


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails security validation."""


@dataclass(frozen=True)
class UploadPolicy:
    max_size_bytes: int
    signatures: Mapping[str, tuple[bytes, ...]]

    def __post_init__(self):
        if (
            not isinstance(self.max_size_bytes, int)
            or isinstance(self.max_size_bytes, bool)
            or self.max_size_bytes <= 0
        ):
            raise ValueError("Maximum file size must be positive.")

        if not isinstance(self.signatures, Mapping) or not self.signatures:
            raise ValueError("At least one file format is required.")

        immutable_signatures = {}
        for extension, signatures in self.signatures.items():
            if (
                not isinstance(extension, str)
                or not re.fullmatch(r"\.[a-z0-9]{1,10}", extension)
                or not signatures
                or not isinstance(signatures, tuple)
                or not all(
                    isinstance(signature, bytes) and signature
                    for signature in signatures
                )
            ):
                raise ValueError("Invalid upload format policy.")

            immutable_signatures[extension] = tuple(signatures)

        # A frozen dataclass does not freeze a mutable object stored in a field.
        # Copy the mapping and expose a read-only view so callers cannot change
        # the accepted file signatures after policy validation.
        object.__setattr__(
            self,
            "signatures",
            MappingProxyType(immutable_signatures),
        )


@dataclass(frozen=True)
class ValidatedUpload:
    original_filename: str
    extension: str
    size_bytes: int
    sha256: str


def validate_filename(filename: str) -> str:
    """Reject unsafe filenames and return a normalized extension."""

    if not isinstance(filename, str) or not filename:
        raise UploadValidationError("Filename is required.")

    try:
        filename_length = len(filename.encode("utf-16-le")) // 2
    except UnicodeEncodeError as exc:
        raise UploadValidationError("Filename contains invalid characters.") from exc

    if filename_length > MAX_FILENAME_UTF16_UNITS:
        raise UploadValidationError("Filename is too long.")

    if (
        filename in (".", "..")
        or filename != filename.strip()
        or filename.endswith((".", " "))
        or any(char in _INVALID_FILENAME_CHARACTERS for char in filename)
        or any(unicodedata.category(char).startswith("C") for char in filename)
    ):
        raise UploadValidationError("Unsafe filename.")

    name_parts = filename.rsplit(".", 1)

    if len(name_parts) != 2 or not name_parts[0] or not name_parts[1]:
        raise UploadValidationError("A filename and extension are required.")

    # Windows reserves device names even when followed by an extension.
    first_name_part = filename.split(".", 1)[0].rstrip(" .").upper()
    if first_name_part in _WINDOWS_RESERVED_NAMES:
        raise UploadValidationError("Reserved filename is not accepted.")

    return "." + name_parts[1].lower()


def validate_upload(
    filename: str,
    file_stream: BinaryIO,
    policy: UploadPolicy,
) -> ValidatedUpload:
    """
    Validate an uploaded binary stream.

    Checks filename, extension, actual file signature and size.
    Calculates SHA-256 using streaming reads.
    Does not trust browser-supplied MIME types.
    """

    extension = validate_filename(filename)

    if extension not in policy.signatures:
        raise UploadValidationError("Unsupported file extension.")

    if not hasattr(file_stream, "seek") or not hasattr(file_stream, "read"):
        raise UploadValidationError("Invalid file stream.")

    digest = hashlib.sha256()
    size = 0
    signatures = policy.signatures[extension]
    max_signature_length = max(map(len, signatures))
    signature_prefix = bytearray()

    try:
        file_stream.seek(0)

        while True:
            chunk = file_stream.read(CHUNK_SIZE)

            if not chunk:
                break

            if not isinstance(chunk, bytes):
                raise UploadValidationError(
                    "File stream must contain binary data."
                )

            if len(chunk) > CHUNK_SIZE:
                raise UploadValidationError(
                    "File stream returned more data than requested."
                )

            if len(signature_prefix) < max_signature_length:
                needed = max_signature_length - len(signature_prefix)
                signature_prefix.extend(chunk[:needed])

            size += len(chunk)

            if size > policy.max_size_bytes:
                raise UploadValidationError("File exceeds size limit.")

            digest.update(chunk)

    except UploadValidationError:
        raise
    except (OSError, ValueError) as exc:
        raise UploadValidationError("Unable to read uploaded file.") from exc

    finally:
        try:
            file_stream.seek(0)
        except (OSError, ValueError):
            pass

    if size == 0:
        raise UploadValidationError("Empty files are not accepted.")

    if not any(
        signature_prefix.startswith(signature)
        for signature in signatures
    ):
        raise UploadValidationError("File content does not match its extension.")

    return ValidatedUpload(
        original_filename=filename,
        extension=extension,
        size_bytes=size,
        sha256=digest.hexdigest(),
    )
