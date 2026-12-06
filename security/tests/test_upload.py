import hashlib
import io
import pytest

from security.uploads.validation import (
    UploadPolicy,
    UploadValidationError,
    validate_upload,
)


POLICY = UploadPolicy(
    max_size_bytes=1024 * 1024,
    signatures={
        ".tif": (
            b"II*\x00",
            b"MM\x00*",
            b"II+\x00",
            b"MM\x00+",
        ),
        ".png": (
            b"\x89PNG\r\n\x1a\n",
        ),
        ".jpg": (
            b"\xff\xd8\xff",
        ),
    },
)


class ShortReadStream(io.BytesIO):
    """Simulate a binary stream that returns fewer bytes than requested."""

    def read(self, size=-1):
        return super().read(2 if size < 0 else min(size, 2))


def test_valid_tiff_upload():
    content = b"II*\x00" + b"sample satellite image"

    result = validate_upload(
        "satellite.tif",
        io.BytesIO(content),
        POLICY,
    )

    assert result.extension == ".tif"
    assert result.size_bytes == len(content)
    assert result.sha256 == hashlib.sha256(content).hexdigest()


def test_valid_png_upload():
    content = b"\x89PNG\r\n\x1a\n" + b"sample image"

    result = validate_upload(
        "image.png",
        io.BytesIO(content),
        POLICY,
    )

    assert result.extension == ".png"


def test_unsupported_extension():
    with pytest.raises(UploadValidationError):
        validate_upload("malware.exe", io.BytesIO(b"executable content"), POLICY)


def test_path_traversal_rejected():
    with pytest.raises(UploadValidationError):
        validate_upload("../../secret.tif", io.BytesIO(b"II*\x00image"), POLICY)


def test_content_mismatch_rejected():
    with pytest.raises(UploadValidationError):
        validate_upload("image.tif", io.BytesIO(b"not a TIFF file"), POLICY)


def test_oversized_file_rejected():
    content = b"II*\x00" + b"A" * (1024 * 1024)
    with pytest.raises(UploadValidationError):
        validate_upload("large.tif", io.BytesIO(content), POLICY)


def test_empty_file_rejected():
    with pytest.raises(UploadValidationError):
        validate_upload("empty.tif", io.BytesIO(b""), POLICY)


def test_file_stream_is_reset():
    content = b"II*\x00" + b"satellite data"
    stream = io.BytesIO(content)
    validate_upload("image.tif", stream, POLICY)
    assert stream.tell() == 0


def test_big_tiff_signature():
    content = b"MM\x00+" + b"sample BigTIFF data"
    result = validate_upload("image.tif", io.BytesIO(content), POLICY)
    assert result.extension == ".tif"


def test_policy_rejects_invalid_size():
    with pytest.raises(ValueError):
        UploadPolicy(max_size_bytes=0, signatures={".tif": (b"II*\x00",)})


@pytest.mark.parametrize(
    "filename",
    [
        "bad\nname.tif",
        "bad\rname.tif",
        "bad\tname.tif",
        "bad\x1bname.tif",
        "bad\u202ename.tif",
        "name.tif.",
        "name.tif ",
        ".tif",
        "CON.tif",
        "NUL.jpg",
        "LPT1.tif",
        "CON .tif",
        "x" * 256 + ".tif",
    ],
)
def test_unsafe_filenames_rejected(filename):
    with pytest.raises(UploadValidationError):
        validate_upload(filename, io.BytesIO(b"II*\x00image"), POLICY)


def test_uppercase_extension_is_normalized():
    result = validate_upload(
        "Cairo satellite 01.TIF",
        io.BytesIO(b"II*\x00image"),
        POLICY,
    )
    assert result.extension == ".tif"


def test_short_read_stream_still_validates_complete_signature():
    content = b"\x89PNG\r\n\x1a\n" + b"image data"
    stream = ShortReadStream(content)

    result = validate_upload("image.png", stream, POLICY)

    assert result.extension == ".png"
    assert result.size_bytes == len(content)
    assert result.sha256 == hashlib.sha256(content).hexdigest()
    assert stream.tell() == 0


def test_upload_policy_mapping_is_immutable():
    source_signatures = {
        ".png": (b"\\x89PNG\\r\\n\\x1a\\n",),
    }
    policy = UploadPolicy(
        max_size_bytes=1024,
        signatures=source_signatures,
    )

    # Mutating the caller's original mapping must not change the policy.
    source_signatures[".png"] = (b"not-a-png",)
    assert policy.signatures[".png"] == (b"\\x89PNG\\r\\n\\x1a\\n",)

    # The policy's own mapping must reject changes as well.
    with pytest.raises(TypeError):
        policy.signatures[".jpg"] = (b"\\xff\\xd8\\xff",)
