import os
import sqlite3

DB_PATH = os.environ.get("CACHE_DB_PATH", os.path.join("cache", "veda_cache.db"))


def get_db_connection() -> sqlite3.Connection:
    """Return a SQLite connection with WAL mode enabled."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    """Initialize required database tables."""
    with get_db_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS question_paper_cache (
                pdf_checksum TEXT PRIMARY KEY,
                questions_json TEXT NOT NULL,
                hit_count INTEGER DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
