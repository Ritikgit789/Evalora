import hashlib
import io


def generate_pdf_checksum(file_path: str) -> str:
    """Generate SHA-256 checksum for a PDF file on disk."""
    with open(file_path, "rb") as f:
        return generate_pdf_checksum_for_file(f)


def generate_pdf_checksum_for_file(file: io.BufferedReader) -> str:
    """Read and hash a binary file stream in chunks."""
    sha256_hash = hashlib.sha256()
    for byte_block in iter(lambda: file.read(4096), b""):
        sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def generate_pdf_checksum_from_bytes(pdf_bytes: bytes) -> str:
    """Generate SHA-256 checksum from raw PDF bytes."""
    with io.BytesIO(pdf_bytes) as buf:
        return generate_pdf_checksum_for_file(buf)
