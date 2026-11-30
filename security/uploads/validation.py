
import hashlib

from dataclasses import dataclass
from collections.abc import Mapping
from typing import BinaryIO


CHUNK_SIZE = 1024 * 1024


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

        if not self.signatures:
            raise ValueError("At least one file format is required.")

        for extension, signatures in self.signatures.items():
            if (
                not isinstance(extension, str)
                or not extension.startswith(".")
                or extension != extension.lower()
                or not signatures
                or not all(
                    isinstance(signature, bytes) and signature
                    for signature in signatures
                )
            ):
                raise ValueError("Invalid upload format policy.")


@dataclass(frozen=True)
class ValidatedUpload:
    original_filename: str
    extension: str
    size_bytes: int
    sha256: str


def validate_filename(filename: str) -> str:
    """Reject unsafe filenames and return a normalized name."""

    if not isinstance(filename, str) or not filename:
        raise UploadValidationError("Filename is required.")

    if (
        filename in (".", "..")
        or "/" in filename
        or "\\" in filename
        or "\x00" in filename
        or ":" in filename
    ):
        raise UploadValidationError("Unsafe filename.")

    extension = filename.rsplit(".", 1)

    if len(extension) != 2 or not extension[1]:
        raise UploadValidationError("File extension is required.")

    return "." + extension[1].lower()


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
    first_chunk = b""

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

            if not first_chunk:
                first_chunk = chunk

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

    valid_signatures = policy.signatures[extension]

    if not any(
        first_chunk.startswith(signature)
        for signature in valid_signatures
    ):
        raise UploadValidationError("File content does not match its extension.")

    return ValidatedUpload(
        original_filename=filename,
        extension=extension,
        size_bytes=size,
        sha256=digest.hexdigest(),
    )
