import html
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone

import pymupdf

from services.db import BASE_DIR, DB_PATH

BACKUP_DIR = os.path.join(BASE_DIR, "data", "backups")
BACKUP_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+\.db$")
REQUIRED_TABLES = {"pdfs", "questions", "quiz_sessions", "quiz_session_answers", "question_bookmarks"}
DB_MAINTENANCE_LOCK = threading.Lock()


def compute_analytics(conn: sqlite3.Connection, pdf_id: int | None = None) -> dict:
    """Compute database-driven Learn, Exam, Section-wise, and Weak Area analytics."""
    pdf_params = (pdf_id,) if pdf_id else ()
    total_pdfs = conn.execute(
        f"SELECT COUNT(*) FROM pdfs{' WHERE id = ?' if pdf_id else ''}",
        pdf_params,
    ).fetchone()[0]
    total_questions = conn.execute(
        f"SELECT COUNT(*) FROM questions{' WHERE pdf_id = ?' if pdf_id else ''}",
        pdf_params,
    ).fetchone()[0]
    if pdf_id:
        bookmarks_count = conn.execute(
            "SELECT COUNT(*) FROM question_bookmarks qb JOIN questions q ON q.id = qb.question_id WHERE q.pdf_id = ?",
            (pdf_id,),
        ).fetchone()[0]
    else:
        bookmarks_count = conn.execute("SELECT COUNT(*) FROM question_bookmarks").fetchone()[0]

    # Mode-level session stats (Learn vs Exam kept strictly separate)
    def mode_stats(mode_name: str) -> dict:
        mode_params = (mode_name, pdf_id) if pdf_id else (mode_name,)
        sess_rows = conn.execute(
            f"SELECT id, status, total_questions, score_correct, score_wrong, score_unanswered, score_percentage, started_at, completed_at, timer_minutes "
            f"FROM quiz_sessions WHERE mode = ?{' AND pdf_id = ?' if pdf_id else ''} ORDER BY id ASC",
            mode_params,
        ).fetchall()
        attempts = len(sess_rows)
        completed_rows = [r for r in sess_rows if r["status"] in ("completed", "expired")]

        ans_row = conn.execute(
            f"""
            SELECT
                COUNT(DISTINCT CASE WHEN qsa.selected_option != '' THEN qsa.question_id END) AS unique_q,
                COALESCE(SUM(CASE WHEN qsa.selected_option != '' THEN 1 ELSE 0 END), 0) AS attempted,
                COALESCE(SUM(CASE WHEN qsa.selected_option != '' AND q.correct_answer != '' AND qsa.selected_option = q.correct_answer THEN 1 ELSE 0 END), 0) AS correct,
                COALESCE(SUM(CASE WHEN qsa.selected_option != '' AND q.correct_answer != '' AND qsa.selected_option != q.correct_answer THEN 1 ELSE 0 END), 0) AS wrong
            FROM quiz_session_answers qsa
            JOIN quiz_sessions qs ON qs.id = qsa.session_id
            JOIN questions q ON q.id = qsa.question_id
            WHERE qs.mode = ?{' AND qs.pdf_id = ?' if pdf_id else ''}
            """,
            mode_params,
        ).fetchone()

        attempted = ans_row["attempted"] or 0
        correct = ans_row["correct"] or 0
        wrong = ans_row["wrong"] or 0
        total_assigned = sum(r["total_questions"] for r in sess_rows)
        unanswered = max(0, total_assigned - attempted)
        accuracy = round((correct / attempted) * 100, 1) if attempted > 0 else 0.0

        result = {
            "attempts": attempts,
            "completed_attempts": len(completed_rows),
            "questions_attempted": attempted,
            "unique_questions_attempted": ans_row["unique_q"] or 0,
            "correct": correct,
            "wrong": wrong,
            "unanswered": unanswered,
            "accuracy": accuracy,
        }

        if mode_name == "exam":
            scores = [r["score_percentage"] for r in completed_rows]
            result["best_score"] = round(max(scores), 1) if scores else 0.0
            result["average_score"] = round(sum(scores) / len(scores), 1) if scores else 0.0
            result["latest_score"] = round(scores[-1], 1) if scores else 0.0
            result["score_improvement"] = round(scores[-1] - scores[0], 1) if len(scores) >= 2 else None
            # Distinguish confirmed vs provisional exam performance from snapshots
            snap_rows = conn.execute(
                f"""
                SELECT qsa.session_id, qsa.selected_option, qsa.expected_answer, qsa.reliability_status
                FROM quiz_session_answers qsa
                JOIN quiz_sessions qs ON qs.id = qsa.session_id
                WHERE qs.mode = 'exam' AND qs.status IN ('completed', 'expired'){' AND qs.pdf_id = ?' if pdf_id else ''}
                """,
                pdf_params,
            ).fetchall()
            conf_tot = sum(1 for r in snap_rows if r["reliability_status"] == "confirmed")
            conf_cor = sum(1 for r in snap_rows if r["reliability_status"] == "confirmed" and r["selected_option"] == r["expected_answer"] and r["expected_answer"] != "")
            ai_tot = sum(1 for r in snap_rows if r["reliability_status"] == "ai_provisional")
            ai_cor = sum(1 for r in snap_rows if r["reliability_status"] == "ai_provisional" and r["selected_option"] == r["expected_answer"] and r["expected_answer"] != "")
            result["confirmed_accuracy"] = round((conf_cor / conf_tot) * 100, 1) if conf_tot > 0 else None
            prov_tot = conf_tot + ai_tot
            result["provisional_accuracy"] = round(((conf_cor + ai_cor) / prov_tot) * 100, 1) if prov_tot > 0 else None
        return result

    learn_stats = mode_stats("learn")
    exam_stats = mode_stats("exam")

    # Section-wise performance (filterable by pdf_id, unanswered NOT counted as wrong)
    sec_params = []
    sec_where = ""
    if pdf_id:
        sec_where = "WHERE q.pdf_id = ?"
        sec_params.append(pdf_id)

    sec_rows = conn.execute(
        f"""
        SELECT
            q.pdf_id,
            p.original_filename AS pdf_filename,
            q.section_name,
            COUNT(DISTINCT q.id) AS total_questions,
            COUNT(CASE WHEN qsa.selected_option != '' THEN 1 END) AS attempted,
            COUNT(CASE WHEN qsa.selected_option != '' AND q.correct_answer != '' AND qsa.selected_option = q.correct_answer THEN 1 END) AS correct,
            COUNT(CASE WHEN qsa.selected_option != '' AND q.correct_answer != '' AND qsa.selected_option != q.correct_answer THEN 1 END) AS wrong
        FROM questions q
        JOIN pdfs p ON p.id = q.pdf_id
        LEFT JOIN quiz_session_answers qsa ON qsa.question_id = q.id
        {sec_where}
        GROUP BY q.pdf_id, q.section_name
        ORDER BY q.pdf_id DESC, MIN(q.id) ASC
        """,
        sec_params,
    ).fetchall()

    sections = []
    weak_areas = []
    for r in sec_rows:
        attempted = r["attempted"] or 0
        correct = r["correct"] or 0
        wrong = r["wrong"] or 0
        acc = round((correct / attempted) * 100, 1) if attempted > 0 else None
        item = {
            "pdf_id": r["pdf_id"],
            "pdf_filename": r["pdf_filename"],
            "section_name": r["section_name"] or "General",
            "total_questions": r["total_questions"],
            "attempted": attempted,
            "correct": correct,
            "wrong": wrong,
            "accuracy": acc,
        }
        sections.append(item)
        if attempted > 0 and acc is not None and acc < 70.0:
            weak_areas.append(item)

    weak_areas.sort(key=lambda x: (x["accuracy"], -x["wrong"]))

    recent_rows = conn.execute(
        f"""
        SELECT qs.id, qs.pdf_id, p.original_filename AS pdf_filename, qs.mode, qs.status,
               qs.total_questions, qs.score_correct, qs.score_percentage, qs.started_at, qs.completed_at
        FROM quiz_sessions qs
        JOIN pdfs p ON p.id = qs.pdf_id
        {'WHERE qs.pdf_id = ?' if pdf_id else ''}
        ORDER BY qs.id DESC
        LIMIT 10
        """,
        pdf_params,
    ).fetchall()

    total_attempted = learn_stats["questions_attempted"] + exam_stats["questions_attempted"]
    total_correct = learn_stats["correct"] + exam_stats["correct"]
    total_wrong = learn_stats["wrong"] + exam_stats["wrong"]
    overall_accuracy = round((total_correct / total_attempted) * 100, 1) if total_attempted > 0 else 0.0

    return {
        "overview": {
            "total_pdfs": total_pdfs,
            "total_questions": total_questions,
            "questions_attempted": total_attempted,
            "correct": total_correct,
            "wrong": total_wrong,
            "accuracy": overall_accuracy,
            "learn_attempts": learn_stats["attempts"],
            "completed_exams": exam_stats["completed_attempts"],
            "bookmarks_count": bookmarks_count,
            "wrong_answers_count": learn_stats["wrong"],
        },
        "learn": learn_stats,
        "exam": exam_stats,
        "sections": sections,
        "weak_areas": weak_areas,
        "recent_activity": [dict(r) for r in recent_rows],
    }


def generate_results_pdf_bytes(session_data: dict, questions: list[dict], answers: dict) -> bytes:
    """Generate a branded MCQ-CHEF PDF report for a completed quiz/exam session."""
    doc = pymupdf.open()
    page_w, page_h = 595, 842
    margin = 40
    y = margin

    def new_page():
        nonlocal y
        p = doc.new_page(width=page_w, height=page_h)
        y = margin
        return p

    page = new_page()
    # Brand header bar
    page.draw_rect(pymupdf.Rect(0, 0, page_w, 64), color=(0.043, 0.075, 0.141), fill=(0.043, 0.075, 0.141))
    page.insert_text((margin, 32), "MCQ-CHEF — Quiz & Examination Results", fontsize=15, color=(0.831, 0.686, 0.216))
    page.insert_text((margin, 50), f"PDF: {session_data.get('pdf_filename', 'Question Bank')}", fontsize=9.5, color=(0.9, 0.92, 0.95))

    y = 86
    mode_label = "Exam Mode" if session_data["mode"] == "exam" else "Learn Mode"
    date_str = (session_data.get("completed_at") or session_data.get("started_at") or "")[:19].replace("T", " ")
    secs = session_data.get("time_taken_seconds") or 0
    time_str = f"{secs // 60}m {secs % 60}s"

    summary = (
        f"Mode: {mode_label}   |   Status: {session_data['status'].upper()}   |   Date: {date_str} UTC\n"
        f"Score: {session_data['score_percentage']}%   |   "
        f"Total: {session_data['total_questions']}   |   "
        f"Correct: {session_data['score_correct']}   |   "
        f"Wrong: {session_data['score_wrong']}   |   "
        f"Unanswered: {session_data['score_unanswered']}   |   "
        f"Time Taken: {time_str}"
    )
    page.insert_textbox(pymupdf.Rect(margin, y, page_w - margin, y + 48), summary, fontsize=10, color=(0.06, 0.09, 0.16))
    y += 56
    page.draw_line((margin, y), (page_w - margin, y), color=(0.831, 0.686, 0.216), width=1.2)
    y += 14

    for idx, q in enumerate(questions, start=1):
        ans_entry = answers.get(str(q["id"]))
        chosen = ans_entry["selected_option"] if ans_entry else ""
        correct_ans = q.get("correct_answer") or ""
        if not chosen:
            status_txt = "Unanswered"
        elif correct_ans and chosen == correct_ans:
            status_txt = "Correct"
        else:
            status_txt = "Incorrect"

        block_text = (
            f"#{idx} (Q{q['question_number']}) [{status_txt}] {q['question_text']}\n"
            f"   A) {q['option_a']}   B) {q['option_b']}\n"
            f"   C) {q['option_c']}   D) {q['option_d']}\n"
            f"   Your Answer: {chosen or 'None'}  |  Correct Answer: {correct_ans or 'Not detected'}"
        )
        est_height = max(72, 26 + (len(block_text) // 78) * 14)
        if y + est_height > page_h - margin:
            page = new_page()

        page.insert_textbox(
            pymupdf.Rect(margin, y, page_w - margin, y + est_height),
            block_text,
            fontsize=9.2,
            color=(0.12, 0.16, 0.23),
        )
        y += est_height + 6

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def create_db_backup(prefix: str = "mcq_chef_backup") -> dict:
    """Create and integrity-verify a timestamped SQLite backup using sqlite3.Connection.backup()."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{prefix}_{ts}.db"
    backup_path = os.path.join(BACKUP_DIR, filename)

    with DB_MAINTENANCE_LOCK:
        src = sqlite3.connect(DB_PATH)
        dst = sqlite3.connect(backup_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

        check_conn = sqlite3.connect(backup_path)
        try:
            integrity = check_conn.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                os.remove(backup_path)
                raise RuntimeError(f"Backup failed integrity check: {integrity}")
        finally:
            check_conn.close()

    return {
        "filename": filename,
        "size": os.path.getsize(backup_path),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "integrity": "ok",
    }


def list_db_backups() -> list[dict]:
    """List valid backup .db files stored in data/backups/."""
    if not os.path.isdir(BACKUP_DIR):
        return []
    items = []
    for name in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if not BACKUP_NAME_RE.match(name):
            continue
        full_path = os.path.join(BACKUP_DIR, name)
        if os.path.isfile(full_path):
            stat = os.stat(full_path)
            items.append(
                {
                    "filename": name,
                    "size": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                }
            )
    return items


def restore_db_backup(filename: str) -> dict:
    """Safely validate and restore an existing backup from data/backups/."""
    if not filename or not BACKUP_NAME_RE.match(filename) or os.path.basename(filename) != filename:
        raise ValueError("Invalid backup filename.")

    backup_path = os.path.join(BACKUP_DIR, filename)
    if not os.path.isfile(backup_path):
        raise FileNotFoundError("Backup file not found.")

    # Verify backup integrity, required tables, and PDF/question references before touching live DB
    chk = sqlite3.connect(backup_path)
    try:
        integrity = chk.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise ValueError(f"Backup failed integrity check: {integrity}")
        tables = {r[0] for r in chk.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        missing = REQUIRED_TABLES - tables
        if missing:
            raise ValueError(f"Backup missing required tables: {', '.join(sorted(missing))}")
        orphans = chk.execute(
            "SELECT COUNT(*) FROM questions WHERE pdf_id NOT IN (SELECT id FROM pdfs)"
        ).fetchone()[0]
        if orphans > 0:
            raise ValueError("Backup contains orphaned question records.")
        pdf_cnt = chk.execute("SELECT COUNT(*) FROM pdfs").fetchone()[0]
        q_cnt = chk.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    finally:
        chk.close()

    # Safety backup of current live DB before restoring
    safety = create_db_backup(prefix="pre_restore")

    with DB_MAINTENANCE_LOCK:
        src = sqlite3.connect(backup_path)
        dst = sqlite3.connect(DB_PATH)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

    return {
        "restored_from": filename,
        "safety_backup": safety["filename"],
        "pdf_count": pdf_cnt,
        "question_count": q_cnt,
    }
