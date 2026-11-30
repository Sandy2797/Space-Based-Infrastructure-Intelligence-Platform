import hashlib
from pathlib import Path

CHUNK_SIZE = 1024 * 1024  # 1 MB


def calculate_sha256(file_path, chunk_size=CHUNK_SIZE):
    """
    Calculate SHA-256 using streaming reads.
    Suitable for large satellite image files.
    """

    if not isinstance(chunk_size, int) or isinstance(chunk_size, bool) or chunk_size <= 0:
        raise ValueError("Chunk size must be a positive integer.")

    path = Path(file_path)

    if path.is_symlink():
        raise ValueError("Symbolic links are not accepted.")

    if not path.exists():
        raise FileNotFoundError("Evidence file does not exist.")

    if not path.is_file():
        raise ValueError("Evidence path must reference a file.")

    digest = hashlib.sha256()

    with path.open("rb") as file:
        while True:
            chunk = file.read(chunk_size)

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest()