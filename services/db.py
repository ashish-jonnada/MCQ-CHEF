import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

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

            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS question_answers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL,
                answer_option TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'unknown',
                verification_status TEXT NOT NULL DEFAULT 'needs_verification',
                confidence REAL NOT NULL DEFAULT 0.0,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_question_answers_qid ON question_answers(question_id);

            CREATE TABLE IF NOT EXISTS question_explanations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL,
                source TEXT NOT NULL DEFAULT 'pdf',
                language TEXT NOT NULL DEFAULT 'en',
                explanation_text TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'ready',
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(question_id, source, language),
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_question_explanations_qid ON question_explanations(question_id);

            CREATE TABLE IF NOT EXISTS ai_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pdf_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                total_questions INTEGER NOT NULL DEFAULT 0,
                processed_questions INTEGER NOT NULL DEFAULT 0,
                retry_count INTEGER NOT NULL DEFAULT 0,
                model_name TEXT NOT NULL DEFAULT '',
                last_error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (pdf_id) REFERENCES pdfs(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_ai_jobs_pdf_status ON ai_jobs(pdf_id, status);

            CREATE TABLE IF NOT EXISTS ai_question_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL,
                pdf_id INTEGER NOT NULL,
                priority INTEGER NOT NULL DEFAULT 10,
                status TEXT NOT NULL DEFAULT 'pending',
                model_name TEXT NOT NULL DEFAULT '',
                last_error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE,
                FOREIGN KEY (pdf_id) REFERENCES pdfs(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_ai_qqueue_sched ON ai_question_queue(status, priority DESC, id ASC);
            CREATE INDEX IF NOT EXISTS idx_ai_qqueue_qid ON ai_question_queue(question_id, status);
            """
        )

        # Additive columns on quiz_session_answers for exam result snapshots
        existing_cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(quiz_session_answers)").fetchall()
        }
        for col_name, col_def in (
            ("expected_answer", "TEXT NOT NULL DEFAULT ''"),
            ("answer_source", "TEXT NOT NULL DEFAULT ''"),
            ("reliability_status", "TEXT NOT NULL DEFAULT ''"),
        ):
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE quiz_session_answers ADD COLUMN {col_name} {col_def}")

        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
            (1, "v1.1_answer_explanation_ai_snapshots", datetime.now(timezone.utc).isoformat()),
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


VALID_ANSWER_SOURCES = ("pdf_inline", "pdf_key", "manual", "ai_local")


def resolve_question_answer(conn: sqlite3.Connection, question_id: int) -> dict:
    """
    Deterministic answer resolver.
    Priority:
      1. Validated manual answer
      2. Validated PDF answer (pdf_inline / pdf_key)
      3. AI-generated provisional answer (ai_local)
      4. No usable answer -> unverified
    """
    rows = conn.execute(
        "SELECT * FROM question_answers WHERE question_id = ? ORDER BY id ASC",
        (question_id,),
    ).fetchall()

    manual_valid = [
        r for r in rows
        if r["source"] == "manual" and r["verification_status"] == "verified" and r["answer_option"] in ("A", "B", "C", "D")
    ]
    if manual_valid:
        chosen = manual_valid[-1]
        return {"answer_option": chosen["answer_option"], "source": "manual", "verification_status": "verified", "confidence": chosen["confidence"]}

    pdf_valid = [
        r for r in rows
        if r["source"] in ("pdf_inline", "pdf_key") and r["verification_status"] == "verified" and r["answer_option"] in ("A", "B", "C", "D")
    ]
    if pdf_valid:
        chosen = pdf_valid[-1]
        return {"answer_option": chosen["answer_option"], "source": chosen["source"], "verification_status": "verified", "confidence": chosen["confidence"]}

    ai_candidates = [
        r for r in rows
        if r["source"] == "ai_local" and r["answer_option"] in ("A", "B", "C", "D")
    ]
    if ai_candidates:
        chosen = max(ai_candidates, key=lambda r: (r["confidence"], r["id"]))
        return {"answer_option": chosen["answer_option"], "source": "ai_local", "verification_status": "needs_verification", "confidence": chosen["confidence"]}

    return {"answer_option": "", "source": "unknown", "verification_status": "needs_verification", "confidence": 0.0}


def record_answer_candidate(
    conn: sqlite3.Connection,
    question_id: int,
    answer_option: str,
    source: str,
    verification_status: str = "needs_verification",
    confidence: float = 1.0,
    metadata: dict | None = None,
) -> dict:
    """Store or update an answer candidate without duplicating or overwriting trusted answers."""
    if source not in VALID_ANSWER_SOURCES:
        raise ValueError(f"Unsupported answer source: {source}")
    opt = (answer_option or "").strip().upper()
    if opt not in ("A", "B", "C", "D", ""):
        opt = ""
    now_iso = datetime.now(timezone.utc).isoformat()
    meta_json = json.dumps(metadata or {})

    existing = conn.execute(
        "SELECT id FROM question_answers WHERE question_id = ? AND source = ? AND answer_option = ?",
        (question_id, source, opt),
    ).fetchone()
    if existing:
        conn.execute(
            """
            UPDATE question_answers
            SET verification_status = ?, confidence = ?, metadata_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (verification_status, float(confidence), meta_json, now_iso, existing["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO question_answers (
                question_id, answer_option, source, verification_status, confidence, metadata_json, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (question_id, opt, source, verification_status, float(confidence), meta_json, now_iso, now_iso),
        )

    resolved = resolve_question_answer(conn, question_id)
    q_row = conn.execute("SELECT verification_reason FROM questions WHERE id = ?", (question_id,)).fetchone()
    curr_reason = (q_row["verification_reason"] or "").strip() if q_row else ""

    if resolved["source"] in ("manual", "pdf_inline", "pdf_key"):
        parts = [
            p.strip() for p in curr_reason.split(";")
            if p.strip() and p.strip() not in ("Missing correct answer", "AI-provisional answer (needs verification)")
        ]
        new_reason = "; ".join(parts)
        new_status = "needs_verification" if new_reason else "verified"
        conn.execute(
            "UPDATE questions SET correct_answer = ?, verification_status = ?, verification_reason = ? WHERE id = ?",
            (resolved["answer_option"], new_status, new_reason, question_id),
        )
    elif resolved["source"] == "ai_local":
        new_reason = "AI-provisional answer (needs verification)" if curr_reason in ("", "Missing correct answer") else curr_reason
        conn.execute(
            "UPDATE questions SET correct_answer = ?, verification_status = 'needs_verification', verification_reason = ? WHERE id = ?",
            (resolved["answer_option"], new_reason, question_id),
        )
    return resolved


def get_ai_eligible_questions(conn: sqlite3.Connection, pdf_id: int | None = None) -> list[dict]:
    """Return questions missing a validated manual or PDF answer (ready for future Session 6 AI worker)."""
    where = "WHERE q.pdf_id = ?" if pdf_id else ""
    params = (pdf_id,) if pdf_id else ()
    rows = conn.execute(
        f"SELECT q.* FROM questions q {where} ORDER BY q.id ASC",
        params,
    ).fetchall()
    eligible = []
    for r in rows:
        resolved = resolve_question_answer(conn, r["id"])
        if resolved["source"] not in ("manual", "pdf_inline", "pdf_key"):
            eligible.append(dict(r))
    return eligible


VALID_EXPLANATION_SOURCES = ("pdf", "ai_local")
VALID_EXPLANATION_STATUSES = ("pending", "ready", "failed")


def record_question_explanation(
    conn: sqlite3.Connection,
    question_id: int,
    explanation_text: str,
    source: str = "pdf",
    language: str = "en",
    status: str = "ready",
    metadata: dict | None = None,
) -> bool:
    """Store or update an explanation per (question_id, source, language) without duplicating or overwriting PDF with AI."""
    if source not in VALID_EXPLANATION_SOURCES:
        raise ValueError(f"Unsupported explanation source: {source}")
    if status not in VALID_EXPLANATION_STATUSES:
        raise ValueError(f"Unsupported explanation status: {status}")

    text = (explanation_text or "").strip()
    lang = (language or "en").strip().lower() or "en"
    if status == "ready" and not text:
        return False

    now_iso = datetime.now(timezone.utc).isoformat()
    meta_json = json.dumps(metadata or {})
    conn.execute(
        """
        INSERT INTO question_explanations (
            question_id, source, language, explanation_text, status, metadata_json, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(question_id, source, language) DO UPDATE SET
            explanation_text = excluded.explanation_text,
            status = excluded.status,
            metadata_json = excluded.metadata_json,
            updated_at = excluded.updated_at
        """,
        (question_id, source, lang, text, status, meta_json, now_iso, now_iso),
    )
    return True


def get_questions_missing_explanations(conn: sqlite3.Connection, pdf_id: int | None = None) -> list[dict]:
    """Return questions that do not yet have any ready non-empty explanation."""
    where = "AND q.pdf_id = ?" if pdf_id else ""
    params = (pdf_id,) if pdf_id else ()
    rows = conn.execute(
        f"""
        SELECT q.*
        FROM questions q
        WHERE NOT EXISTS (
            SELECT 1 FROM question_explanations qe
            WHERE qe.question_id = q.id AND qe.status = 'ready' AND qe.explanation_text != ''
        )
        {where}
        ORDER BY q.id ASC
        """,
        params,
    ).fetchall()
    return [dict(r) for r in rows]


def classify_question_readiness(conn: sqlite3.Connection, q_row: dict | sqlite3.Row) -> str:
    """
    Classify a question into one of four Phase 9 readiness categories:
    'verified', 'ai_generated', 'processing', or 'no_answer'.
    AI-generated answers are never classified as 'verified'.
    """
    ans = (q_row["correct_answer"] or "").strip().upper()
    v_status = (q_row["verification_status"] or "").strip()
    a_source = (q_row["answer_source"] if "answer_source" in q_row.keys() else "") or ""

    if ans in ("A", "B", "C", "D"):
        if a_source == "ai_local" or v_status != "verified":
            return "ai_generated"
        return "verified"

    qid = q_row["id"]
    pdf_id = q_row["pdf_id"]
    active_q = conn.execute(
        "SELECT 1 FROM ai_question_queue WHERE question_id = ? AND status IN ('pending', 'running', 'paused') LIMIT 1",
        (qid,),
    ).fetchone()
    if active_q is not None:
        return "processing"

    active_job = conn.execute(
        "SELECT 1 FROM ai_jobs WHERE pdf_id = ? AND status IN ('pending', 'running', 'paused') LIMIT 1",
        (pdf_id,),
    ).fetchone()
    if active_job is not None:
        return "processing"

    return "no_answer"


def get_pdf_answer_summary(
    conn: sqlite3.Connection,
    pdf_id: int,
    section_name: str | None = None,
    question_count: int | None = None,
) -> dict:
    """
    Compute source PDF answer availability and current AI readiness counts for a PDF/section
    without exposing any answer letters or explanations.
    """
    where = "WHERE pdf_id = ?"
    params: list = [pdf_id]
    if section_name and section_name.lower() != "all":
        where += " AND section_name = ?"
        params.append(section_name)
    limit_sql = f" LIMIT {int(question_count)}" if question_count and question_count > 0 else ""

    rows = conn.execute(
        f"""
        SELECT q.*,
               (SELECT qa.source FROM question_answers qa
                WHERE qa.question_id = q.id
                ORDER BY CASE qa.source
                    WHEN 'manual' THEN 1
                    WHEN 'pdf_key' THEN 2
                    WHEN 'pdf_inline' THEN 3
                    WHEN 'ai_local' THEN 4
                    ELSE 5 END, qa.id DESC LIMIT 1) AS answer_source
        FROM questions q
        {where}
        ORDER BY q.id ASC
        {limit_sql}
        """,
        params,
    ).fetchall()

    total = len(rows)
    source_avail = 0
    readiness = {"verified": 0, "ai_generated": 0, "processing": 0, "no_answer": 0}
    for r in rows:
        q_dict = dict(r)
        ans = (q_dict.get("correct_answer") or "").strip().upper()
        src = (q_dict.get("answer_source") or "").strip()
        if ans in ("A", "B", "C", "D") and src != "ai_local":
            source_avail += 1
        cat = classify_question_readiness(conn, q_dict)
        readiness[cat] = readiness.get(cat, 0) + 1

    return {
        "total_questions": total,
        "source_answers_available": source_avail,
        "missing_in_pdf": total - source_avail,
        "verified": readiness["verified"],
        "ai_generated": readiness["ai_generated"],
        "processing": readiness["processing"],
        "no_answer": readiness["no_answer"],
    }
