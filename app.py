import hashlib
import json
import os
import random
import uuid
from datetime import datetime, timedelta, timezone

from flask import Flask, Response, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename

from services.admin import (
    compute_analytics,
    create_db_backup,
    generate_results_pdf_bytes,
    list_db_backups,
    restore_db_backup,
)
from services.ai_worker import enqueue_ai_job, enqueue_question_ai, start_worker
from services.db import (
    classify_question_readiness,
    get_db,
    get_pdf_answer_summary,
    get_pdf_sections,
    init_db,
    record_answer_candidate,
    record_question_explanation,
    resolve_question_answer,
    sync_pdf_stats,
)
from services.pdf_parser import extract_pdf_pages
from services.question_parser import extract_questions_from_pages

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE_BYTES * 5

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
init_db()


@app.after_request
def add_no_cache_headers(response):
    if request.path.startswith("/api/") or (
        response.content_type
        and any(t in response.content_type for t in ("text/html", "javascript", "text/css"))
    ):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


def _is_valid_pdf_bytes(file_stream) -> bool:
    header = file_stream.read(5)
    file_stream.seek(0)
    return header == b"%PDF-"


def _sha256_file(file_stream) -> str:
    hasher = hashlib.sha256()
    while chunk := file_stream.read(65536):
        hasher.update(chunk)
    file_stream.seek(0)
    return hasher.hexdigest()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/manifest.webmanifest")
def webmanifest():
    return send_from_directory(
        os.path.join(BASE_DIR, "static"),
        "manifest.webmanifest",
        mimetype="application/manifest+json",
    )


@app.route("/sw.js")
def service_worker():
    resp = send_from_directory(
        os.path.join(BASE_DIR, "static"),
        "sw.js",
        mimetype="application/javascript",
    )
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.route("/ca.crt")
def download_ca_cert():
    """Serve ONLY the public local CA certificate so Android Chrome can trust local HTTPS."""
    certs_dir = os.path.join(BASE_DIR, "certs")
    if not os.path.isfile(os.path.join(certs_dir, "mcq-chef-ca.crt")):
        return jsonify({"error": "Local CA certificate not found."}), 404
    return send_from_directory(
        certs_dir,
        "mcq-chef-ca.crt",
        mimetype="application/x-x509-ca-cert",
        as_attachment=True,
        download_name="mcq-chef-ca.crt",
    )


@app.route("/api/pdfs", methods=["GET"])
def list_pdfs():
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, original_filename, stored_filename, file_size, page_count,
                   status, status_message, question_count, needs_review_count, uploaded_at
            FROM pdfs
            ORDER BY id DESC
            """
        ).fetchall()
        sec_rows = conn.execute(
            """
            SELECT pdf_id, COUNT(DISTINCT section_name) AS section_count
            FROM questions
            GROUP BY pdf_id
            """
        ).fetchall()
        section_counts = {r["pdf_id"]: r["section_count"] for r in sec_rows}

        sess_rows = conn.execute(
            """
            SELECT pdf_id, COUNT(*) AS active_sessions
            FROM quiz_sessions
            WHERE status = 'in_progress'
            GROUP BY pdf_id
            """
        ).fetchall()
        active_session_counts = {r["pdf_id"]: r["active_sessions"] for r in sess_rows}

        pdfs = []
        for r in rows:
            item = dict(r)
            item["section_count"] = section_counts.get(item["id"], 0)
            item["active_session_count"] = active_session_counts.get(item["id"], 0)
            pdfs.append(item)

    total_pdfs = len(pdfs)
    total_questions = sum(p["question_count"] for p in pdfs)
    needs_review_total = sum(p["needs_review_count"] for p in pdfs)
    verified_questions = max(0, total_questions - needs_review_total)

    return jsonify(
        {
            "pdfs": pdfs,
            "stats": {
                "total_pdfs": total_pdfs,
                "total_questions": total_questions,
                "verified_questions": verified_questions,
                "needs_review_total": needs_review_total,
            },
        }
    )


@app.route("/api/pdfs/upload", methods=["POST"])
def upload_pdfs():
    files = request.files.getlist("files")
    if not files or all(not f.filename for f in files):
        return jsonify({"error": "No PDF files provided."}), 400

    results = []
    for file in files:
        orig_name = file.filename or ""
        safe_name = secure_filename(orig_name)
        if not safe_name or not safe_name.lower().endswith(".pdf"):
            try:
                enqueue_ai_job(pdf_id)
            except Exception:
                pass

            results.append(
                {
                    "filename": orig_name or "unknown",
                    "outcome": "error",
                    "message": "Only PDF files (.pdf) are accepted.",
                }
            )
            continue

        if not _is_valid_pdf_bytes(file.stream):
            try:
                enqueue_ai_job(pdf_id)
            except Exception:
                pass

            results.append(
                {
                    "filename": orig_name,
                    "outcome": "error",
                    "message": "Invalid PDF file signature.",
                }
            )
            continue

        file.stream.seek(0, os.SEEK_END)
        file_size = file.stream.tell()
        file.stream.seek(0)

        if file_size == 0:
            try:
                enqueue_ai_job(pdf_id)
            except Exception:
                pass

            results.append(
                {
                    "filename": orig_name,
                    "outcome": "error",
                    "message": "File is empty.",
                }
            )
            continue

        if file_size > MAX_FILE_SIZE_BYTES:
            try:
                enqueue_ai_job(pdf_id)
            except Exception:
                pass

            results.append(
                {
                    "filename": orig_name,
                    "outcome": "error",
                    "message": "File exceeds the 50 MB size limit.",
                }
            )
            continue

        file_hash = _sha256_file(file.stream)

        with get_db() as conn:
            existing = conn.execute(
                "SELECT id, original_filename FROM pdfs WHERE file_hash = ?",
                (file_hash,),
            ).fetchone()
            if existing:
                results.append(
                    {
                        "filename": orig_name,
                        "outcome": "duplicate",
                        "message": f"Already uploaded as '{existing['original_filename']}'.",
                        "pdf_id": existing["id"],
                    }
                )
                continue

        stored_name = f"{uuid.uuid4().hex[:12]}_{safe_name}"
        stored_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_name)
        file.save(stored_path)

        try:
            extraction = extract_pdf_pages(stored_path)
            page_count = extraction["page_count"]

            if extraction["ocr_required"]:
                questions = []
                status = "ocr_required"
                status_message = (
                    "Scanned PDF detected. Tesseract OCR is not installed on this system, "
                    "so text could not be extracted."
                )
            else:
                questions = extract_questions_from_pages(extraction["pages"])
                needs_review_count = sum(
                    1 for q in questions if q["verification_status"] == "needs_verification"
                )
                if len(questions) == 0:
                    status = "needs_review"
                    status_message = "No structured MCQs were detected in this PDF."
                elif needs_review_count > 0:
                    status = "needs_review"
                    status_message = f"{needs_review_count} question(s) flagged for verification."
                else:
                    status = "processed"
                    status_message = f"Extracted {len(questions)} verified question(s)."

            needs_review_count = sum(
                1 for q in questions if q["verification_status"] == "needs_verification"
            )
            uploaded_at = datetime.now(timezone.utc).isoformat()

            with get_db() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO pdfs (
                        original_filename, stored_filename, file_hash, file_size,
                        page_count, status, status_message, question_count,
                        needs_review_count, uploaded_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        orig_name,
                        stored_name,
                        file_hash,
                        file_size,
                        page_count,
                        status,
                        status_message,
                        len(questions),
                        needs_review_count,
                        uploaded_at,
                    ),
                )
                pdf_id = cursor.lastrowid

                if questions:
                    for q in questions:
                        cur = conn.execute(
                            """
                            INSERT INTO questions (
                                pdf_id, question_number, section_name, question_text,
                                option_a, option_b, option_c, option_d,
                                correct_answer, source_page, verification_status, verification_reason
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                pdf_id,
                                q["question_number"],
                                q["section_name"],
                                q["question_text"],
                                q["option_a"],
                                q["option_b"],
                                q["option_c"],
                                q["option_d"],
                                q["correct_answer"],
                                q["source_page"],
                                q["verification_status"],
                                q["verification_reason"],
                            ),
                        )
                        if q.get("answer_source") and q["correct_answer"]:
                            record_answer_candidate(
                                conn,
                                cur.lastrowid,
                                q["correct_answer"],
                                q["answer_source"],
                                q["verification_status"],
                                confidence=1.0,
                            )
                        if q.get("explanation"):
                            record_question_explanation(
                                conn,
                                cur.lastrowid,
                                q["explanation"],
                                source="pdf",
                                language="en",
                                status="ready",
                            )

            try:
                enqueue_ai_job(pdf_id)
            except Exception:
                pass

            results.append(
                {
                    "filename": orig_name,
                    "outcome": "success",
                    "status": status,
                    "message": status_message,
                    "pdf_id": pdf_id,
                    "question_count": len(questions),
                    "needs_review_count": needs_review_count,
                }
            )
        except Exception as exc:
            if os.path.exists(stored_path):
                os.remove(stored_path)
            try:
                enqueue_ai_job(pdf_id)
            except Exception:
                pass

            results.append(
                {
                    "filename": orig_name,
                    "outcome": "error",
                    "message": f"Failed to process PDF: {str(exc)}",
                }
            )

    return jsonify({"results": results}), 200


@app.route("/api/pdfs/<int:pdf_id>/questions", methods=["GET"])
def get_pdf_questions(pdf_id: int):
    with get_db() as conn:
        pdf_row = conn.execute(
            """
            SELECT id, original_filename, stored_filename, file_size, page_count,
                   status, status_message, question_count, needs_review_count, uploaded_at
            FROM pdfs WHERE id = ?
            """,
            (pdf_id,),
        ).fetchone()
        if not pdf_row:
            return jsonify({"error": "PDF not found."}), 404

        q_rows = conn.execute(
            """
            SELECT id, pdf_id, question_number, section_name, question_text,
                   option_a, option_b, option_c, option_d,
                   correct_answer, source_page, verification_status, verification_reason
            FROM questions
            WHERE pdf_id = ?
            ORDER BY id ASC
            """,
            (pdf_id,),
        ).fetchall()

    questions = [dict(r) for r in q_rows]
    sections_map: dict[str, int] = {}
    for q in questions:
        sec = q["section_name"] or "General"
        sections_map[sec] = sections_map.get(sec, 0) + 1

    sections = [{"name": name, "count": count} for name, count in sections_map.items()]
    return jsonify(
        {
            "pdf": dict(pdf_row),
            "sections": sections,
            "questions": questions,
        }
    )


@app.route("/api/pdfs/<int:pdf_id>/file", methods=["GET"])
def download_pdf(pdf_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT original_filename, stored_filename FROM pdfs WHERE id = ?",
            (pdf_id,),
        ).fetchone()
        if not row:
            return jsonify({"error": "PDF not found."}), 404

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        row["stored_filename"],
        as_attachment=False,
        download_name=row["original_filename"],
    )


@app.route("/api/pdfs/<int:pdf_id>", methods=["DELETE"])
def delete_pdf(pdf_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT stored_filename, original_filename FROM pdfs WHERE id = ?",
            (pdf_id,),
        ).fetchone()
        if not row:
            return jsonify({"error": "PDF not found."}), 404

        stored_path = os.path.join(app.config["UPLOAD_FOLDER"], row["stored_filename"])
        conn.execute("DELETE FROM pdfs WHERE id = ?", (pdf_id,))

    if os.path.exists(stored_path):
        os.remove(stored_path)

    return jsonify(
        {
            "deleted": True,
            "pdf_id": pdf_id,
            "filename": row["original_filename"],
        }
    )


@app.route("/api/questions/<int:question_id>", methods=["PUT"])
def update_question(question_id: int):
    data = request.get_json(silent=True) or {}
    question_text = (data.get("question_text") or "").strip()
    option_a = (data.get("option_a") or "").strip()
    option_b = (data.get("option_b") or "").strip()
    option_c = (data.get("option_c") or "").strip()
    option_d = (data.get("option_d") or "").strip()
    correct_answer = (data.get("correct_answer") or "").strip().upper()
    section_name = (data.get("section_name") or "").strip()

    if not question_text:
        return jsonify({"error": "Question text is required."}), 400
    if not all([option_a, option_b, option_c, option_d]):
        return jsonify({"error": "All four options (A, B, C, D) are required."}), 400
    if correct_answer not in ("A", "B", "C", "D"):
        return jsonify({"error": "Correct answer must be A, B, C, or D."}), 400
    if not section_name:
        return jsonify({"error": "Section name is required."}), 400

    with get_db() as conn:
        existing = conn.execute(
            "SELECT * FROM questions WHERE id = ?",
            (question_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Question not found."}), 404

        conn.execute(
            """
            UPDATE questions
            SET question_text = ?, option_a = ?, option_b = ?, option_c = ?, option_d = ?,
                correct_answer = ?, section_name = ?
            WHERE id = ?
            """,
            (
                question_text,
                option_a,
                option_b,
                option_c,
                option_d,
                correct_answer,
                section_name,
                question_id,
            ),
        )
        if correct_answer in ("A", "B", "C", "D"):
            record_answer_candidate(
                conn,
                question_id,
                correct_answer,
                "manual",
                "verified",
                confidence=1.0,
            )
        pdf_stats = sync_pdf_stats(conn, existing["pdf_id"])
        updated_q = dict(
            conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
        )
        sections = get_pdf_sections(conn, existing["pdf_id"])

    return jsonify({"question": updated_q, "pdf": pdf_stats, "sections": sections})


@app.route("/api/questions/<int:question_id>/verification", methods=["PATCH"])
def update_question_verification(question_id: int):
    data = request.get_json(silent=True) or {}
    status = (data.get("verification_status") or "").strip()
    if status not in ("verified", "needs_verification"):
        return jsonify({"error": "Invalid verification status."}), 400

    reason = "" if status == "verified" else (data.get("verification_reason") or "Marked for manual verification").strip()

    with get_db() as conn:
        existing = conn.execute(
            "SELECT pdf_id, correct_answer, option_a, option_b, option_c, option_d, verification_reason FROM questions WHERE id = ?",
            (question_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Question not found."}), 404

        if status == "verified":
            ans = (existing["correct_answer"] or "").strip().upper()
            if ans not in ("A", "B", "C", "D") or not (existing[f"option_{ans.lower()}"] or "").strip():
                return jsonify({"error": "Cannot verify a question without a valid answer option."}), 400

            resolved = resolve_question_answer(conn, question_id)
            if resolved["source"] not in ("manual", "pdf_inline", "pdf_key"):
                record_answer_candidate(
                    conn,
                    question_id,
                    ans,
                    "manual",
                    "verified",
                    confidence=1.0,
                )
            else:
                curr_reason = (existing["verification_reason"] or "").strip()
                parts = [
                    p.strip() for p in curr_reason.split(";")
                    if p.strip() and p.strip() not in ("Missing correct answer", "AI-provisional answer (needs verification)")
                ]
                conn.execute(
                    "UPDATE questions SET verification_status = 'verified', verification_reason = ? WHERE id = ?",
                    ("; ".join(parts), question_id),
                )
        else:
            conn.execute(
                "UPDATE questions SET verification_status = 'needs_verification', verification_reason = ? WHERE id = ?",
                (reason, question_id),
            )

        pdf_stats = sync_pdf_stats(conn, existing["pdf_id"])
        updated_q = dict(
            conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
        )

    return jsonify({"question": updated_q, "pdf": pdf_stats})


@app.route("/api/questions/<int:question_id>", methods=["DELETE"])
def delete_question(question_id: int):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT pdf_id FROM questions WHERE id = ?",
            (question_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Question not found."}), 404

        pdf_id = existing["pdf_id"]
        conn.execute("DELETE FROM questions WHERE id = ?", (question_id,))
        pdf_stats = sync_pdf_stats(conn, pdf_id)
        sections = get_pdf_sections(conn, pdf_id)

    return jsonify(
        {
            "deleted": True,
            "question_id": question_id,
            "pdf": pdf_stats,
            "sections": sections,
        }
    )


@app.route("/api/pdfs/<int:pdf_id>/sections", methods=["PUT"])
def rename_section(pdf_id: int):
    data = request.get_json(silent=True) or {}
    old_name = (data.get("old_name") or "").strip()
    new_name = (data.get("new_name") or "").strip()

    if not old_name or not new_name:
        return jsonify({"error": "Both current and new section names are required."}), 400

    with get_db() as conn:
        pdf_row = conn.execute("SELECT id FROM pdfs WHERE id = ?", (pdf_id,)).fetchone()
        if not pdf_row:
            return jsonify({"error": "PDF not found."}), 404

        cursor = conn.execute(
            "UPDATE questions SET section_name = ? WHERE pdf_id = ? AND section_name = ?",
            (new_name, pdf_id, old_name),
        )
        sections = get_pdf_sections(conn, pdf_id)

    return jsonify({"updated": cursor.rowcount, "sections": sections})


def _compute_remaining_seconds(session_row) -> int:
    if session_row["mode"] != "exam" or not session_row["expires_at"]:
        return 0
    expires_dt = datetime.fromisoformat(session_row["expires_at"])
    now_dt = datetime.now(timezone.utc)
    return max(0, int((expires_dt - now_dt).total_seconds()))


def _load_session_questions_and_answers(conn, session_row, reveal_answers: bool | None = None) -> tuple[list[dict], dict]:
    q_ids = json.loads(session_row["question_ids_json"] or "[]")
    if not q_ids:
        return [], {}

    if reveal_answers is None:
        reveal_answers = not (session_row["mode"] == "exam" and session_row["status"] == "in_progress")

    placeholders = ",".join("?" for _ in q_ids)
    q_rows = conn.execute(
        f"""
        SELECT q.*, CASE WHEN b.id IS NOT NULL THEN 1 ELSE 0 END AS is_bookmarked
        FROM questions q
        LEFT JOIN question_bookmarks b ON b.question_id = q.id
        WHERE q.pdf_id = ? AND q.id IN ({placeholders})
        """,
        [session_row["pdf_id"], *q_ids],
    ).fetchall()
    q_by_id = {}
    for r in q_rows:
        item = dict(r)
        item["is_bookmarked"] = bool(item["is_bookmarked"])
        if not reveal_answers:
            item["correct_answer"] = ""
            item.pop("explanation", None)
        q_by_id[item["id"]] = item
    ordered_questions = [q_by_id[qid] for qid in q_ids if qid in q_by_id]

    ans_rows = conn.execute(
        """
        SELECT question_id, selected_option, is_flagged, answered_at,
               expected_answer, answer_source, reliability_status
        FROM quiz_session_answers
        WHERE session_id = ?
        """,
        (session_row["id"],),
    ).fetchall()
    answers = {
        str(r["question_id"]): {
            "selected_option": r["selected_option"],
            "is_flagged": bool(r["is_flagged"]),
            "answered_at": r["answered_at"],
            "expected_answer": r["expected_answer"] or "",
            "answer_source": r["answer_source"] or "",
            "reliability_status": r["reliability_status"] or "",
        }
        for r in ans_rows
    }

    if reveal_answers:
        exp_rows = conn.execute(
            f"""
            SELECT question_id, source, explanation_text
            FROM question_explanations
            WHERE question_id IN ({placeholders}) AND status = 'ready' AND explanation_text != ''
            """,
            q_ids,
        ).fetchall()
        exp_map = {}
        for er in exp_rows:
            exp_map.setdefault(er["question_id"], {})[er["source"]] = er["explanation_text"]

        is_closed_exam = session_row["mode"] == "exam" and session_row["status"] in ("completed", "expired")
        for item in ordered_questions:
            qid = item["id"]
            ans_meta = answers.get(str(qid))
            if is_closed_exam and ans_meta and ans_meta["reliability_status"]:
                item["correct_answer"] = ans_meta["expected_answer"]
                item["answer_source"] = ans_meta["answer_source"]
                item["reliability_status"] = ans_meta["reliability_status"]
            else:
                _, src, rel = _resolve_effective_answer(conn, item)
                item["answer_source"] = src
                item["reliability_status"] = rel
            exps = exp_map.get(qid, {})
            item["explanation"] = exps.get("pdf") or exps.get("ai_local") or ""
            item["explanation_source"] = "pdf" if exps.get("pdf") else ("ai_local" if exps.get("ai_local") else "")
            if session_row["mode"] == "learn":
                item["readiness"] = classify_question_readiness(conn, item)

    return ordered_questions, answers


def _resolve_effective_answer(conn, q: dict) -> tuple[str, str, str]:
    """Return (expected_answer, answer_source, reliability_status) for a question."""
    resolved = resolve_question_answer(conn, q["id"])
    src = resolved["source"]
    ans = resolved["answer_option"]
    if src in ("manual", "pdf_inline", "pdf_key") and ans in ("A", "B", "C", "D"):
        return ans, src, "confirmed"
    if src == "ai_local" and ans in ("A", "B", "C", "D"):
        return ans, "ai_local", "ai_provisional"
    if q.get("correct_answer") in ("A", "B", "C", "D") and q.get("verification_status") == "verified":
        return q["correct_answer"], "pdf_legacy", "confirmed"
    return "", "unknown", "unverified"


def _compute_session_dual_scores(conn, session_row, questions: list[dict], answers: dict) -> dict:
    """Compute confirmed and overall provisional dual scores using snapshots when present."""
    confirmed_total = 0
    confirmed_correct = 0
    ai_total = 0
    ai_correct = 0
    unverified_total = 0
    wrong = 0
    unanswered = 0
    is_closed = session_row["status"] in ("completed", "expired")

    for q in questions:
        ans_entry = answers.get(str(q["id"]))
        chosen = ans_entry["selected_option"] if ans_entry else ""
        if is_closed and ans_entry and ans_entry.get("reliability_status"):
            expected = ans_entry["expected_answer"]
            rel = ans_entry["reliability_status"]
        else:
            expected, _, rel = _resolve_effective_answer(conn, q)

        if rel == "confirmed":
            confirmed_total += 1
            if not chosen:
                unanswered += 1
            elif chosen == expected:
                confirmed_correct += 1
            else:
                wrong += 1
        elif rel == "ai_provisional":
            ai_total += 1
            if not chosen:
                unanswered += 1
            elif chosen == expected:
                ai_correct += 1
            else:
                wrong += 1
        else:
            unverified_total += 1
            if not chosen:
                unanswered += 1

    prov_total = confirmed_total + ai_total
    prov_correct = confirmed_correct + ai_correct
    confirmed_score = round((confirmed_correct / confirmed_total) * 100, 1) if confirmed_total > 0 else None
    overall_provisional_score = round((prov_correct / prov_total) * 100, 1) if prov_total > 0 else None

    return {
        "confirmed_correct": confirmed_correct,
        "confirmed_total": confirmed_total,
        "confirmed_score": confirmed_score,
        "provisional_correct": prov_correct,
        "provisional_total": prov_total,
        "overall_provisional_score": overall_provisional_score,
        "ai_provisional_count": ai_total,
        "unverified_count": unverified_total,
        "correct": prov_correct,
        "wrong": wrong,
        "unanswered": unanswered,
    }


def _finalize_session_in_db(conn, session_id: int, final_status: str = "completed") -> dict:
    session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
    if session_row["status"] in ("completed", "expired"):
        return dict(session_row)

    questions, answers = _load_session_questions_and_answers(conn, session_row, reveal_answers=True)
    now_iso = datetime.now(timezone.utc).isoformat()

    # Persist immutable answer snapshots on exam/session finalization
    for q in questions:
        expected, src, rel = _resolve_effective_answer(conn, q)
        ans_entry = answers.get(str(q["id"]))
        chosen = ans_entry["selected_option"] if ans_entry else ""
        is_flagged = 1 if (ans_entry and ans_entry["is_flagged"]) else 0
        answered_at = ans_entry["answered_at"] if ans_entry else ""
        conn.execute(
            """
            INSERT INTO quiz_session_answers (
                session_id, question_id, selected_option, is_flagged, answered_at,
                expected_answer, answer_source, reliability_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, question_id) DO UPDATE SET
                expected_answer = excluded.expected_answer,
                answer_source = excluded.answer_source,
                reliability_status = excluded.reliability_status
            """,
            (session_id, q["id"], chosen, is_flagged, answered_at, expected, src, rel),
        )
        if str(q["id"]) in answers:
            answers[str(q["id"])]["expected_answer"] = expected
            answers[str(q["id"])]["answer_source"] = src
            answers[str(q["id"])]["reliability_status"] = rel
        else:
            answers[str(q["id"])] = {
                "selected_option": "",
                "is_flagged": False,
                "answered_at": "",
                "expected_answer": expected,
                "answer_source": src,
                "reliability_status": rel,
            }

    scores = _compute_session_dual_scores(conn, {"status": final_status}, questions, answers)
    legacy_pct = (
        scores["confirmed_score"]
        if scores["confirmed_score"] is not None
        else (scores["overall_provisional_score"] if scores["overall_provisional_score"] is not None else 0.0)
    )
    conn.execute(
        """
        UPDATE quiz_sessions
        SET status = ?, completed_at = ?, updated_at = ?, last_activity_at = ?,
            score_correct = ?, score_wrong = ?, score_unanswered = ?, score_percentage = ?
        WHERE id = ?
        """,
        (
            final_status,
            now_iso,
            now_iso,
            now_iso,
            scores["correct"],
            scores["wrong"],
            scores["unanswered"],
            legacy_pct,
            session_id,
        ),
    )
    return dict(conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone())


def _serialize_session(conn, session_row) -> dict:
    item = dict(session_row)
    if item["status"] == "in_progress" and item["mode"] == "exam" and _compute_remaining_seconds(session_row) == 0:
        item = _finalize_session_in_db(conn, item["id"], "expired")

    item["remaining_seconds"] = _compute_remaining_seconds(item) if item["status"] == "in_progress" else 0
    if item["completed_at"] and item["started_at"]:
        elapsed = max(
            0,
            int((datetime.fromisoformat(item["completed_at"]) - datetime.fromisoformat(item["started_at"])).total_seconds()),
        )
        if item["mode"] == "exam" and item["timer_minutes"] > 0:
            elapsed = min(item["timer_minutes"] * 60, elapsed)
    elif item["mode"] == "exam" and item["timer_minutes"] > 0:
        elapsed = max(0, item["timer_minutes"] * 60 - item["remaining_seconds"])
    else:
        elapsed = 0
    item["time_taken_seconds"] = elapsed
    ans_stats = conn.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN selected_option != '' THEN 1 ELSE 0 END), 0) AS answered_count,
            COALESCE(SUM(CASE WHEN is_flagged = 1 THEN 1 ELSE 0 END), 0) AS flagged_count
        FROM quiz_session_answers
        WHERE session_id = ?
        """,
        (item["id"],),
    ).fetchone()
    item["answered_count"] = ans_stats["answered_count"] or 0
    item["flagged_count"] = ans_stats["flagged_count"] or 0
    item["unanswered_count"] = max(0, item["total_questions"] - item["answered_count"])
    if item["status"] in ("completed", "expired"):
        questions, answers = _load_session_questions_and_answers(conn, item, reveal_answers=True)
        item["scoring"] = _compute_session_dual_scores(conn, item, questions, answers)
    else:
        item["scoring"] = None
    return item


@app.route("/api/quiz-sessions", methods=["POST"])
def create_quiz_session():
    data = request.get_json(silent=True) or {}
    pdf_id = data.get("pdf_id")
    mode = (data.get("mode") or "learn").strip().lower()
    section = (data.get("section") or "ALL").strip()
    count = data.get("count", "ALL")
    shuffle = bool(data.get("shuffle", False))
    timer_minutes = int(data.get("timer_minutes") or 0)
    custom_q_ids = data.get("question_ids")

    if mode not in ("learn", "exam"):
        return jsonify({"error": "Invalid quiz mode."}), 400
    if mode == "exam" and timer_minutes not in (30, 45, 60, 90):
        timer_minutes = 60
    if mode == "learn":
        timer_minutes = 0

    with get_db() as conn:
        pdf_row = conn.execute("SELECT id, original_filename FROM pdfs WHERE id = ?", (pdf_id,)).fetchone()
        if not pdf_row:
            return jsonify({"error": "PDF not found."}), 404

        if isinstance(custom_q_ids, list) and custom_q_ids:
            placeholders = ",".join("?" for _ in custom_q_ids)
            q_rows = conn.execute(
                f"SELECT id FROM questions WHERE pdf_id = ? AND id IN ({placeholders}) ORDER BY id ASC",
                [pdf_id, *custom_q_ids],
            ).fetchall()
            q_ids = [r["id"] for r in q_rows]
        else:
            if section == "ALL":
                q_rows = conn.execute(
                    "SELECT id FROM questions WHERE pdf_id = ? ORDER BY id ASC",
                    (pdf_id,),
                ).fetchall()
            else:
                q_rows = conn.execute(
                    "SELECT id FROM questions WHERE pdf_id = ? AND section_name = ? ORDER BY id ASC",
                    (pdf_id, section),
                ).fetchall()
            q_ids = [r["id"] for r in q_rows]

        if not q_ids:
            return jsonify({"error": "No questions available for the selected criteria."}), 400

        if shuffle:
            random.shuffle(q_ids)

        if count != "ALL":
            try:
                limit = int(count)
                if 0 < limit < len(q_ids):
                    q_ids = q_ids[:limit]
            except (TypeError, ValueError):
                pass

        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        expires_iso = (now_dt + timedelta(minutes=timer_minutes)).isoformat() if mode == "exam" else ""

        cur = conn.execute(
            """
            INSERT INTO quiz_sessions (
                pdf_id, mode, selected_sections, question_ids_json, total_questions,
                current_question_index, timer_minutes, started_at, last_activity_at,
                expires_at, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?, 'in_progress', ?, ?)
            """,
            (
                pdf_id,
                mode,
                section,
                json.dumps(q_ids),
                len(q_ids),
                timer_minutes,
                now_iso,
                now_iso,
                expires_iso,
                now_iso,
                now_iso,
            ),
        )
        session_id = cur.lastrowid
        session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        questions, answers = _load_session_questions_and_answers(conn, session_row)
        session_data = _serialize_session(conn, session_row)
        session_data["pdf_filename"] = pdf_row["original_filename"]

    return jsonify({"session": session_data, "questions": questions, "answers": answers})

@app.route("/api/pdfs/<int:pdf_id>/quiz-sessions", methods=["GET"])
def list_pdf_quiz_sessions(pdf_id: int):
    with get_db() as conn:
        pdf_row = conn.execute("SELECT id, original_filename FROM pdfs WHERE id = ?", (pdf_id,)).fetchone()
        if not pdf_row:
            return jsonify({"error": "PDF not found."}), 404

        rows = conn.execute(
            "SELECT * FROM quiz_sessions WHERE pdf_id = ? ORDER BY id DESC",
            (pdf_id,),
        ).fetchall()
        in_progress = []
        completed = []
        for r in rows:
            s = _serialize_session(conn, r)
            s["pdf_filename"] = pdf_row["original_filename"]
            if s["status"] == "in_progress":
                in_progress.append(s)
            else:
                completed.append(s)

    return jsonify({"in_progress": in_progress, "completed": completed})


@app.route("/api/quiz-sessions/<int:session_id>", methods=["GET"])
def get_quiz_session(session_id: int):
    with get_db() as conn:
        session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session_row:
            return jsonify({"error": "Quiz session not found."}), 404

        pdf_row = conn.execute(
            "SELECT original_filename FROM pdfs WHERE id = ?",
            (session_row["pdf_id"],),
        ).fetchone()
        session_data = _serialize_session(conn, session_row)
        session_data["pdf_filename"] = pdf_row["original_filename"] if pdf_row else ""
        refreshed_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        questions, answers = _load_session_questions_and_answers(conn, refreshed_row)

    return jsonify({"session": session_data, "questions": questions, "answers": answers})


@app.route("/api/quiz-sessions/<int:session_id>/readiness", methods=["GET"])
def get_quiz_session_readiness(session_id: int):
    with get_db() as conn:
        session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session_row:
            return jsonify({"error": "Quiz session not found."}), 404
        if session_row["mode"] == "exam":
            return jsonify({"error": "Readiness polling is not available in Exam Mode."}), 403

        questions, _ = _load_session_questions_and_answers(conn, session_row, reveal_answers=True)
        counts = {"verified": 0, "ai_generated": 0, "processing": 0, "no_answer": 0, "total": len(questions)}
        items = []
        for q in questions:
            r = q.get("readiness") or classify_question_readiness(conn, q)
            counts[r] = counts.get(r, 0) + 1
            items.append(
                {
                    "id": q["id"],
                    "readiness": r,
                    "correct_answer": q.get("correct_answer", ""),
                    "answer_source": q.get("answer_source", ""),
                    "verification_status": q.get("verification_status", ""),
                    "explanation": q.get("explanation", ""),
                    "explanation_source": q.get("explanation_source", ""),
                }
            )
    return jsonify({"session_id": session_id, "counts": counts, "questions": items})


@app.route("/api/quiz-sessions/<int:session_id>/ai-buffer", methods=["POST"])
def buffer_quiz_session_ai(session_id: int):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON payload."}), 400

    active_id = data.get("active_question_id")
    if isinstance(active_id, bool) or not isinstance(active_id, int):
        return jsonify({"error": "Valid active_question_id is required."}), 400

    raw_upcoming = data.get("upcoming_question_ids", [])
    if not isinstance(raw_upcoming, list):
        return jsonify({"error": "upcoming_question_ids must be a list."}), 400

    with get_db() as conn:
        session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session_row:
            return jsonify({"error": "Quiz session not found."}), 404
        if session_row["mode"] == "exam":
            return jsonify({"error": "AI buffering is not available in Exam Mode."}), 403
        if session_row["mode"] != "learn":
            return jsonify({"error": "Unsupported quiz session mode."}), 400

        try:
            session_qids = set(json.loads(session_row["question_ids_json"] or "[]"))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid session question list."}), 400

    if active_id not in session_qids:
        return jsonify({"error": "active_question_id does not belong to this session."}), 400

    upcoming_ids: list[int] = []
    seen = {active_id}
    for uid in raw_upcoming:
        if isinstance(uid, bool) or not isinstance(uid, int) or uid not in session_qids:
            return jsonify({"error": "upcoming_question_ids contains invalid question ID."}), 400
        if uid not in seen:
            seen.add(uid)
            upcoming_ids.append(uid)
            if len(upcoming_ids) >= 2:
                break

    active_res = enqueue_question_ai(active_id, priority=100)
    upcoming_res = [enqueue_question_ai(uid, priority=50) for uid in upcoming_ids]
    return jsonify({
        "session_id": session_id,
        "active": active_res,
        "upcoming": upcoming_res,
    })


@app.route("/api/pdfs/<int:pdf_id>/quiz-summary", methods=["GET"])
def get_pdf_quiz_summary(pdf_id: int):
    section = (request.args.get("section") or "all").strip()
    raw_count = request.args.get("count")
    try:
        count = int(raw_count) if raw_count and raw_count != "all" else None
    except ValueError:
        count = None
    with get_db() as conn:
        pdf_row = conn.execute("SELECT id FROM pdfs WHERE id = ?", (pdf_id,)).fetchone()
        if not pdf_row:
            return jsonify({"error": "PDF not found."}), 404
        summary = get_pdf_answer_summary(conn, pdf_id, section_name=section, question_count=count)
    return jsonify({"pdf_id": pdf_id, **summary})


@app.route("/api/quiz-sessions/<int:session_id>/answer", methods=["PUT"])
def save_quiz_session_answer(session_id: int):
    data = request.get_json(silent=True) or {}
    question_id = data.get("question_id")
    selected_option = data.get("selected_option")
    is_flagged = data.get("is_flagged")
    current_idx = data.get("current_question_index")

    if not isinstance(question_id, int):
        return jsonify({"error": "Valid question_id is required."}), 400
    if selected_option is not None:
        selected_option = str(selected_option).strip().upper()
        if selected_option not in ("A", "B", "C", "D", ""):
            return jsonify({"error": "Invalid selected_option."}), 400

    with get_db() as conn:
        session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session_row:
            return jsonify({"error": "Quiz session not found."}), 404

        serialized = _serialize_session(conn, session_row)
        if serialized["status"] != "in_progress":
            return jsonify({"error": "Session is already completed or expired.", "session": serialized}), 409

        q_ids = json.loads(session_row["question_ids_json"] or "[]")
        if question_id not in q_ids:
            return jsonify({"error": "Question does not belong to this session."}), 400

        q_check = conn.execute(
            "SELECT id FROM questions WHERE id = ? AND pdf_id = ?",
            (question_id, session_row["pdf_id"]),
        ).fetchone()
        if not q_check:
            return jsonify({"error": "Question does not belong to this PDF."}), 400

        existing_ans = conn.execute(
            "SELECT selected_option, is_flagged, answered_at FROM quiz_session_answers WHERE session_id = ? AND question_id = ?",
            (session_id, question_id),
        ).fetchone()

        now_iso = datetime.now(timezone.utc).isoformat()
        new_opt = existing_ans["selected_option"] if existing_ans else ""
        new_flag = existing_ans["is_flagged"] if existing_ans else 0
        new_answered_at = existing_ans["answered_at"] if existing_ans else ""

        if selected_option is not None:
            if selected_option == "":
                # Allow clearing response in Exam Mode (preserves review flag)
                if session_row["mode"] == "exam":
                    new_opt = ""
                    new_answered_at = ""
            elif session_row["mode"] == "learn" and new_opt:
                # In Learn Mode, lock answer once selected
                pass
            else:
                new_opt = selected_option
                new_answered_at = now_iso

        if is_flagged is not None:
            new_flag = 1 if is_flagged else 0

        conn.execute(
            """
            INSERT INTO quiz_session_answers (session_id, question_id, selected_option, is_flagged, answered_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(session_id, question_id) DO UPDATE SET
                selected_option = excluded.selected_option,
                is_flagged = excluded.is_flagged,
                answered_at = excluded.answered_at
            """,
            (session_id, question_id, new_opt, new_flag, new_answered_at),
        )

        idx_to_save = session_row["current_question_index"]
        if isinstance(current_idx, int) and 0 <= current_idx < session_row["total_questions"]:
            idx_to_save = current_idx

        conn.execute(
            "UPDATE quiz_sessions SET current_question_index = ?, last_activity_at = ?, updated_at = ? WHERE id = ?",
            (idx_to_save, now_iso, now_iso, session_id),
        )
        updated_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        updated_session = _serialize_session(conn, updated_row)

    return jsonify(
        {
            "saved": True,
            "session": updated_session,
            "answer": {
                "question_id": question_id,
                "selected_option": new_opt,
                "is_flagged": bool(new_flag),
                "answered_at": new_answered_at,
            },
        }
    )


@app.route("/api/quiz-sessions/<int:session_id>/position", methods=["PATCH"])
def update_quiz_session_position(session_id: int):
    data = request.get_json(silent=True) or {}
    current_idx = data.get("current_question_index")
    if not isinstance(current_idx, int):
        return jsonify({"error": "current_question_index must be an integer."}), 400

    with get_db() as conn:
        session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session_row:
            return jsonify({"error": "Quiz session not found."}), 404
        if current_idx < 0 or current_idx >= session_row["total_questions"]:
            return jsonify({"error": "current_question_index out of bounds."}), 400

        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "UPDATE quiz_sessions SET current_question_index = ?, last_activity_at = ?, updated_at = ? WHERE id = ?",
            (current_idx, now_iso, now_iso, session_id),
        )
    return jsonify({"saved": True, "current_question_index": current_idx})


@app.route("/api/quiz-sessions/<int:session_id>/complete", methods=["POST"])
def complete_quiz_session(session_id: int):
    with get_db() as conn:
        session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session_row:
            return jsonify({"error": "Quiz session not found."}), 404

        final_row = _finalize_session_in_db(conn, session_id, "completed")
        pdf_row = conn.execute(
            "SELECT original_filename FROM pdfs WHERE id = ?",
            (final_row["pdf_id"],),
        ).fetchone()
        questions, answers = _load_session_questions_and_answers(conn, final_row)
        session_data = _serialize_session(conn, final_row)
        session_data["pdf_filename"] = pdf_row["original_filename"] if pdf_row else ""

    return jsonify({"session": session_data, "questions": questions, "answers": answers})


@app.route("/api/bookmarks", methods=["GET"])
def list_bookmarks():
    pdf_id = request.args.get("pdf_id", type=int)
    params = []
    where_sql = ""
    if pdf_id:
        where_sql = "WHERE q.pdf_id = ?"
        params.append(pdf_id)

    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT q.*, p.original_filename AS pdf_filename, b.created_at AS bookmarked_at
            FROM question_bookmarks b
            JOIN questions q ON q.id = b.question_id
            JOIN pdfs p ON p.id = q.pdf_id
            {where_sql}
            ORDER BY b.id DESC
            """,
            params,
        ).fetchall()
        bookmarks = []
        for r in rows:
            item = dict(r)
            item["is_bookmarked"] = True
            bookmarks.append(item)
    return jsonify({"bookmarks": bookmarks})


@app.route("/api/bookmarks/<int:question_id>", methods=["POST"])
def add_bookmark(question_id: int):
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        q_row = conn.execute("SELECT id FROM questions WHERE id = ?", (question_id,)).fetchone()
        if not q_row:
            return jsonify({"error": "Question not found."}), 404
        conn.execute(
            "INSERT OR IGNORE INTO question_bookmarks (question_id, created_at) VALUES (?, ?)",
            (question_id, now_iso),
        )
    return jsonify({"bookmarked": True, "question_id": question_id}), 201


@app.route("/api/bookmarks/<int:question_id>", methods=["DELETE"])
def remove_bookmark(question_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM question_bookmarks WHERE question_id = ?", (question_id,))
    return jsonify({"bookmarked": False, "question_id": question_id})


@app.route("/api/wrong-answers", methods=["GET"])
def list_wrong_answers():
    pdf_id = request.args.get("pdf_id", type=int)
    params = []
    pdf_filter_sql = ""
    if pdf_id:
        pdf_filter_sql = "AND q.pdf_id = ?"
        params.append(pdf_id)

    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT
                qs.id AS session_id,
                qs.status AS session_status,
                q.id AS question_id,
                q.pdf_id,
                p.original_filename AS pdf_filename,
                q.question_number,
                q.section_name,
                q.question_text,
                q.option_a,
                q.option_b,
                q.option_c,
                q.option_d,
                q.correct_answer,
                qsa.selected_option,
                qsa.answered_at,
                CASE WHEN b.id IS NOT NULL THEN 1 ELSE 0 END AS is_bookmarked
            FROM quiz_session_answers qsa
            JOIN quiz_sessions qs ON qs.id = qsa.session_id
            JOIN questions q ON q.id = qsa.question_id
            JOIN pdfs p ON p.id = q.pdf_id
            LEFT JOIN question_bookmarks b ON b.question_id = q.id
            WHERE qs.mode = 'learn'
              AND qsa.selected_option != ''
              AND q.correct_answer != ''
              AND qsa.selected_option != q.correct_answer
              {pdf_filter_sql}
            ORDER BY qsa.answered_at DESC, qsa.id DESC
            """,
            params,
        ).fetchall()

        seen_pairs = set()
        items = []
        for r in rows:
            pair = (r["session_id"], r["question_id"])
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            item = dict(r)
            item["is_bookmarked"] = bool(item["is_bookmarked"])
            items.append(item)

    return jsonify({"wrong_answers": items})


@app.route("/api/questions/search", methods=["GET"])
def search_questions():
    q_text = (request.args.get("q") or "").strip().lower()
    filter_type = (request.args.get("filter") or "all").strip().lower()
    pdf_id = request.args.get("pdf_id", type=int)
    section = (request.args.get("section") or "").strip()

    where_clauses = ["1=1"]
    params = []

    if pdf_id:
        where_clauses.append("q.pdf_id = ?")
        params.append(pdf_id)
    if section and section != "ALL":
        where_clauses.append("q.section_name = ?")
        params.append(section)
    if q_text:
        like_val = f"%{q_text}%"
        where_clauses.append(
            """(
                LOWER(q.question_text) LIKE ?
                OR LOWER(q.option_a) LIKE ?
                OR LOWER(q.option_b) LIKE ?
                OR LOWER(q.option_c) LIKE ?
                OR LOWER(q.option_d) LIKE ?
                OR LOWER(q.section_name) LIKE ?
                OR LOWER(p.original_filename) LIKE ?
            )"""
        )
        params.extend([like_val] * 7)

    if filter_type == "bookmarked":
        where_clauses.append("b.id IS NOT NULL")
    elif filter_type == "verified":
        where_clauses.append("q.verification_status = 'verified'")
    elif filter_type == "needs_verification":
        where_clauses.append("q.verification_status = 'needs_verification'")
    elif filter_type == "wrong":
        where_clauses.append(
            """EXISTS (
                SELECT 1
                FROM quiz_session_answers qsa
                JOIN quiz_sessions qs ON qs.id = qsa.session_id
                WHERE qsa.question_id = q.id
                  AND qs.mode = 'learn'
                  AND qsa.selected_option != ''
                  AND q.correct_answer != ''
                  AND qsa.selected_option != q.correct_answer
            )"""
        )

    where_sql = " AND ".join(where_clauses)
    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT
                q.*,
                p.original_filename AS pdf_filename,
                CASE WHEN b.id IS NOT NULL THEN 1 ELSE 0 END AS is_bookmarked
            FROM questions q
            JOIN pdfs p ON p.id = q.pdf_id
            LEFT JOIN question_bookmarks b ON b.question_id = q.id
            WHERE {where_sql}
            ORDER BY q.pdf_id DESC, q.id ASC
            LIMIT 250
            """,
            params,
        ).fetchall()
        results = []
        for r in rows:
            item = dict(r)
            item["is_bookmarked"] = bool(item["is_bookmarked"])
            try:
                enqueue_ai_job(pdf_id)
            except Exception:
                pass

            results.append(item)

    return jsonify({"questions": results, "count": len(results)})


@app.route("/api/exam-history", methods=["GET"])
def list_exam_history():
    pdf_id = request.args.get("pdf_id", type=int)
    params = []
    pdf_filter_sql = ""
    if pdf_id:
        pdf_filter_sql = "AND qs.pdf_id = ?"
        params.append(pdf_id)

    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT qs.*, p.original_filename AS pdf_filename
            FROM quiz_sessions qs
            JOIN pdfs p ON p.id = qs.pdf_id
            WHERE qs.mode = 'exam'
              AND qs.status IN ('completed', 'expired')
              {pdf_filter_sql}
            ORDER BY qs.id DESC
            """,
            params,
        ).fetchall()
        history = []
        for r in rows:
            item = _serialize_session(conn, r)
            item["pdf_filename"] = r["pdf_filename"]
            history.append(item)
    return jsonify({"history": history})


@app.route("/api/analytics", methods=["GET"])
def get_analytics():
    pdf_id = request.args.get("pdf_id", type=int)
    with get_db() as conn:
        data = compute_analytics(conn, pdf_id=pdf_id)
    return jsonify(data)


@app.route("/api/quiz-sessions/<int:session_id>/export-pdf", methods=["GET"])
def export_session_pdf(session_id: int):
    with get_db() as conn:
        session_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        if not session_row:
            return jsonify({"error": "Quiz session not found."}), 404

        session_data = _serialize_session(conn, session_row)
        if session_data["status"] == "in_progress":
            return jsonify({"error": "Cannot export results for an unfinished session."}), 403

        pdf_row = conn.execute(
            "SELECT original_filename FROM pdfs WHERE id = ?",
            (session_data["pdf_id"],),
        ).fetchone()
        session_data["pdf_filename"] = pdf_row["original_filename"] if pdf_row else "Question Bank"
        refreshed_row = conn.execute("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)).fetchone()
        questions, answers = _load_session_questions_and_answers(conn, refreshed_row, reveal_answers=True)

    pdf_bytes = generate_results_pdf_bytes(session_data, questions, answers)
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="mcq-chef-results-{session_id}.pdf"'
        },
    )


@app.route("/api/admin/backups", methods=["GET"])
def get_backups():
    return jsonify({"backups": list_db_backups()})


@app.route("/api/admin/backups", methods=["POST"])
def create_backup():
    try:
        info = create_db_backup()
        return jsonify({"backup": info}), 201
    except Exception as exc:
        return jsonify({"error": f"Backup failed: {str(exc)}"}), 500


@app.route("/api/admin/backups/restore", methods=["POST"])
def restore_backup():
    data = request.get_json(silent=True) or {}
    filename = (data.get("filename") or "").strip()
    try:
        result = restore_db_backup(filename)
        return jsonify({"restored": True, **result})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": f"Restore failed: {str(exc)}"}), 500


@app.route("/api/questions/<int:question_id>/ai-prioritize", methods=["POST"])
def prioritize_question_ai(question_id):
    data = request.get_json(silent=True) or {}
    try:
        priority = int(data.get("priority", 100))
    except (TypeError, ValueError):
        priority = 100
    priority = max(1, min(1000, priority))
    result = enqueue_question_ai(question_id, priority=priority)
    if result.get("reason") == "not_found":
        return jsonify({"error": "Question not found"}), 404
    return jsonify(result)


if __name__ == "__main__":
    start_worker(app)
    cert_path = os.path.join(BASE_DIR, "certs", "server.crt")
    key_path = os.path.join(BASE_DIR, "certs", "server.key")
    ssl_ctx = None
    if os.environ.get("MCQ_CHEF_HTTP_ONLY") != "1" and os.path.isfile(cert_path) and os.path.isfile(key_path):
        ssl_ctx = (cert_path, key_path)
    app.run(host="0.0.0.0", port=5000, debug=False, ssl_context=ssl_ctx)
