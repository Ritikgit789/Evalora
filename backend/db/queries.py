import json
from typing import Any, Dict, List, Optional
from backend.db.connection import get_db_connection


def get_cached_questions(pdf_checksum: str) -> Optional[List[Dict[str, Any]]]:
    """Fetch cached questions by PDF SHA-256 checksum and increment hit_count."""
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT questions_json FROM question_paper_cache WHERE pdf_checksum = ?",
            (pdf_checksum,)
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE question_paper_cache SET hit_count = hit_count + 1 WHERE pdf_checksum = ?",
            (pdf_checksum,)
        )
        return json.loads(row[0])


def save_cached_questions(pdf_checksum: str, questions: List[Dict[str, Any]]) -> None:
    """Insert or update cached questions for a PDF SHA-256 checksum."""
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO question_paper_cache (pdf_checksum, questions_json)
            VALUES (?, ?)
            ON CONFLICT(pdf_checksum) DO UPDATE SET questions_json = excluded.questions_json
            """,
            (pdf_checksum, json.dumps(questions, ensure_ascii=False))
        )
