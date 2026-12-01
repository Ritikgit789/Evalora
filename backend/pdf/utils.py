import hashlib
import io
import re
import fitz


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


def extract_answer_key_by_question(pdf_path: str, start_page: int | None = None) -> dict[str, str]:
    """Extract official answer key entries keyed by question ID from the Answer Key section."""
    doc = fitz.open(pdf_path)
    if start_page is None:
        start_page = next((i for i, p in enumerate(doc) if "ANSWER KEY" in p.get_text("text").upper()), len(doc))
    if start_page >= len(doc):
        return {}

    full_text = "\n".join(doc[p].get_text("text") for p in range(start_page, len(doc)))
    ak_idx = full_text.upper().find("ANSWER KEY")
    if ak_idx != -1:
        full_text = full_text[ak_idx:]

    key_map: dict[str, str] = {}
    current_id: str | None = None
    last_num = 0
    line_re = re.compile(r'^\s*(?:ans|answer|q)?[\s\.\-:]*(\d+)([a-z]?)\s*(?:[\.\)\-:]\s*(.*)|$)', re.IGNORECASE)

    for line in full_text.splitlines():
        stripped = line.strip()
        if not stripped or "ANSWER KEY" in stripped.upper():
            continue
        m = line_re.match(stripped)
        if m:
            num = int(m.group(1))
            suffix = m.group(2).lower()
            cand_id = f"{num}{suffix}"
            # Avoid nested bullets ("1.", "2.") overwriting earlier questions or giant numbers ("1900")
            if 1 <= num <= 100 and num >= last_num and cand_id not in key_map:
                current_id = cand_id
                last_num = num
                rest = (m.group(3) or "").strip()
                key_map[current_id] = rest
                continue
        if current_id:
            key_map[current_id] = (key_map[current_id] + " " + stripped).strip()

    return key_map


def attach_rubrics(questions: list, answer_key_map: dict[str, str]) -> list:
    """Attach extracted answer_key text to each question dict."""
    for q in questions:
        qid = str(q.get("id", "")).strip().lower()
        q["answer_key"] = answer_key_map.get(qid, "")
    return questions

