import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "database.db")


@contextmanager
def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS pdfs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                file_hash TEXT NOT NULL UNIQUE,
                file_size INTEGER NOT NULL,
                page_count INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'processing',
                status_message TEXT NOT NULL DEFAULT '',
                question_count INTEGER NOT NULL DEFAULT 0,
                needs_review_count INTEGER NOT NULL DEFAULT 0,
                uploaded_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pdf_id INTEGER NOT NULL,
                question_number TEXT NOT NULL,
                section_name TEXT NOT NULL DEFAULT 'General',
                question_text TEXT NOT NULL,
                option_a TEXT NOT NULL DEFAULT '',
                option_b TEXT NOT NULL DEFAULT '',
                option_c TEXT NOT NULL DEFAULT '',
                option_d TEXT NOT NULL DEFAULT '',
                correct_answer TEXT NOT NULL DEFAULT '',
                source_page INTEGER NOT NULL DEFAULT 1,
                verification_status TEXT NOT NULL DEFAULT 'verified',
                verification_reason TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (pdf_id) REFERENCES pdfs(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_questions_pdf_id ON questions(pdf_id);

            CREATE TABLE IF NOT EXISTS quiz_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pdf_id INTEGER NOT NULL,
                mode TEXT NOT NULL,
                selected_sections TEXT NOT NULL DEFAULT 'ALL',
                question_ids_json TEXT NOT NULL,
                total_questions INTEGER NOT NULL,
                current_question_index INTEGER NOT NULL DEFAULT 0,
                timer_minutes INTEGER NOT NULL DEFAULT 0,
                started_at TEXT NOT NULL,
                last_activity_at TEXT NOT NULL,
                expires_at TEXT NOT NULL DEFAULT '',
                completed_at TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'in_progress',
                score_correct INTEGER NOT NULL DEFAULT 0,
                score_wrong INTEGER NOT NULL DEFAULT 0,
                score_unanswered INTEGER NOT NULL DEFAULT 0,
                score_percentage REAL NOT NULL DEFAULT 0.0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (pdf_id) REFERENCES pdfs(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS quiz_session_answers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                question_id INTEGER NOT NULL,
                selected_option TEXT NOT NULL DEFAULT '',
                is_flagged INTEGER NOT NULL DEFAULT 0,
                answered_at TEXT NOT NULL DEFAULT '',
                UNIQUE(session_id, question_id),
                FOREIGN KEY (session_id) REFERENCES quiz_sessions(id) ON DELETE CASCADE,
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_quiz_sessions_pdf_status ON quiz_sessions(pdf_id, status);
            CREATE INDEX IF NOT EXISTS idx_quiz_session_answers_session ON quiz_session_answers(session_id);

            CREATE TABLE IF NOT EXISTS question_bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_question_bookmarks_qid ON question_bookmarks(question_id);
            """
        )


def sync_pdf_stats(conn: sqlite3.Connection, pdf_id: int) -> dict:
    """Recalculate question and verification counts for a PDF after edits or deletions."""
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS question_count,
            COALESCE(SUM(CASE WHEN verification_status = 'needs_verification' THEN 1 ELSE 0 END), 0) AS needs_review_count
        FROM questions
        WHERE pdf_id = ?
        """,
        (pdf_id,),
    ).fetchone()
    question_count = row["question_count"] or 0
    needs_review_count = row["needs_review_count"] or 0

    pdf_row = conn.execute("SELECT status FROM pdfs WHERE id = ?", (pdf_id,)).fetchone()
    current_status = pdf_row["status"] if pdf_row else "processed"

    if current_status == "ocr_required" and question_count == 0:
        status = "ocr_required"
        status_message = (
            "Scanned PDF detected. Tesseract OCR is not installed on this system, "
            "so text could not be extracted."
        )
    elif question_count == 0:
        status = "needs_review"
        status_message = "No questions remaining in this question bank."
    elif needs_review_count > 0:
        status = "needs_review"
        status_message = f"{needs_review_count} question(s) flagged for verification."
    else:
        status = "processed"
        status_message = f"Extracted {question_count} verified question(s)."

    conn.execute(
        """
        UPDATE pdfs
        SET question_count = ?, needs_review_count = ?, status = ?, status_message = ?
        WHERE id = ?
        """,
        (question_count, needs_review_count, status, status_message, pdf_id),
    )
    return {
        "question_count": question_count,
        "needs_review_count": needs_review_count,
        "status": status,
        "status_message": status_message,
    }


def get_pdf_sections(conn: sqlite3.Connection, pdf_id: int) -> list[dict]:
    """Return ordered section list with question counts for a PDF."""
    rows = conn.execute(
        "SELECT section_name FROM questions WHERE pdf_id = ? ORDER BY id ASC",
        (pdf_id,),
    ).fetchall()
    counts: dict[str, int] = {}
    for r in rows:
        sec = r["section_name"] or "General"
        counts[sec] = counts.get(sec, 0) + 1
    return [{"name": name, "count": count} for name, count in counts.items()]
