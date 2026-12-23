import atexit
import json
import os
import queue
import re
import threading
from datetime import datetime, timezone
from typing import Callable, Optional

from services.db import (
    get_ai_eligible_questions,
    get_db,
    get_questions_missing_explanations,
    record_answer_candidate,
    record_question_explanation,
)
from services.ollama_runtime import check_resource_guard, generate_single, get_configured_model

_WAKEUP_QUEUE: queue.Queue = queue.Queue()
_WORKER_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()
_WORKER_THREAD: Optional[threading.Thread] = None

PAUSE_BACKOFF_SECONDS = 5.0
CONFIDENCE_THRESHOLD = 0.70
MAX_CONSECUTIVE_PRIORITY = 3
_CONSECUTIVE_PRIORITY_COUNT = 0


def _question_needs_ai(conn, question_id: int) -> tuple[bool, bool, dict | None]:
    """Return (needs_answer, needs_explanation, question_dict) for a single question."""
    row = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
    if not row:
        return False, False, None
    q_obj = dict(row)
    ans_elig_ids = {q["id"] for q in get_ai_eligible_questions(conn, pdf_id=q_obj["pdf_id"])}
    has_ai_ans = conn.execute(
        """
        SELECT 1 FROM question_answers
        WHERE question_id = ? AND source = 'ai_local' AND answer_option IN ('A', 'B', 'C', 'D')
        LIMIT 1
        """,
        (question_id,),
    ).fetchone()
    needs_ans = (question_id in ans_elig_ids) and (has_ai_ans is None)
    exp_elig_ids = {q["id"] for q in get_questions_missing_explanations(conn, pdf_id=q_obj["pdf_id"])}
    needs_exp = question_id in exp_elig_ids
    return needs_ans, needs_exp, q_obj


def enqueue_question_ai(question_id: int, priority: int = 100, model_name: str | None = None) -> dict:
    """
    Schedule question-level AI work without duplicating active tasks or repeating completed work.
    If an active task already exists, upgrades its priority if higher.
    """
    pinned_model = get_configured_model(model_name)
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        needs_ans, needs_exp, q_obj = _question_needs_ai(conn, question_id)
        if q_obj is None:
            return {"queued": False, "reason": "not_found"}
        if not needs_ans and not needs_exp:
            return {"queued": False, "reason": "already_complete"}

        existing = conn.execute(
            """
            SELECT * FROM ai_question_queue
            WHERE question_id = ? AND status IN ('pending', 'running', 'paused')
            ORDER BY id DESC LIMIT 1
            """,
            (question_id,),
        ).fetchone()
        if existing:
            task = dict(existing)
            if priority > task["priority"]:
                conn.execute(
                    "UPDATE ai_question_queue SET priority = ?, updated_at = ? WHERE id = ?",
                    (priority, now_iso, task["id"]),
                )
                task["priority"] = priority
            _WAKEUP_QUEUE.put(task["id"])
            return {"queued": True, "deduplicated": True, **task}

        cur = conn.execute(
            """
            INSERT INTO ai_question_queue (
                question_id, pdf_id, priority, status, model_name, last_error, created_at, updated_at, completed_at
            )
            VALUES (?, ?, ?, 'pending', ?, '', ?, ?, '')
            """,
            (question_id, q_obj["pdf_id"], priority, pinned_model, now_iso, now_iso),
        )
        task = dict(conn.execute("SELECT * FROM ai_question_queue WHERE id = ?", (cur.lastrowid,)).fetchone())
    _WAKEUP_QUEUE.put(task["id"])
    return {"queued": True, "deduplicated": False, **task}


def enqueue_ai_job(pdf_id: int, model_name: str | None = None) -> dict:
    """
    Create a persistent ai_jobs row if no active (pending/running/paused) job exists for pdf_id.
    Returns the existing or newly created job dict.
    """
    pinned_model = get_configured_model(model_name)
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        existing = conn.execute(
            """
            SELECT * FROM ai_jobs
            WHERE pdf_id = ? AND status IN ('pending', 'running', 'paused')
            ORDER BY id DESC LIMIT 1
            """,
            (pdf_id,),
        ).fetchone()
        if existing:
            return dict(existing)

        ans_elig = {q["id"] for q in get_ai_eligible_questions(conn, pdf_id=pdf_id)}
        exp_elig = {q["id"] for q in get_questions_missing_explanations(conn, pdf_id=pdf_id)}
        total = len(ans_elig | exp_elig)

        cur = conn.execute(
            """
            INSERT INTO ai_jobs (
                pdf_id, status, total_questions, processed_questions, retry_count,
                model_name, last_error, created_at, updated_at, completed_at
            )
            VALUES (?, 'pending', ?, 0, 0, ?, '', ?, ?, '')
            """,
            (pdf_id, total, pinned_model, now_iso, now_iso),
        )
        job = dict(conn.execute("SELECT * FROM ai_jobs WHERE id = ?", (cur.lastrowid,)).fetchone())
    _WAKEUP_QUEUE.put(job["id"])
    return job


def recover_interrupted_jobs() -> int:
    """Reset interrupted 'running' jobs and question tasks to 'pending' on startup and notify the worker."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cur_jobs = conn.execute(
            "UPDATE ai_jobs SET status = 'pending', updated_at = ? WHERE status = 'running'",
            (now_iso,),
        )
        cur_q = conn.execute(
            "UPDATE ai_question_queue SET status = 'pending', updated_at = ? WHERE status = 'running'",
            (now_iso,),
        )
        recovered = cur_jobs.rowcount + cur_q.rowcount
        pending_ids = [
            r["id"]
            for r in conn.execute("SELECT id FROM ai_jobs WHERE status IN ('pending', 'paused') ORDER BY id ASC").fetchall()
        ]
        pending_q_ids = [
            r["id"]
            for r in conn.execute(
                "SELECT id FROM ai_question_queue WHERE status IN ('pending', 'paused') ORDER BY priority DESC, id ASC"
            ).fetchall()
        ]
    for jid in pending_q_ids + pending_ids:
        _WAKEUP_QUEUE.put(jid)
    return recovered


def _claim_next_job(include_paused: bool = False) -> Optional[dict]:
    """Atomically claim the next pending (or eligible paused) job without double-claiming."""
    statuses = "('pending', 'paused')" if include_paused else "('pending')"
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        row = conn.execute(
            f"SELECT id FROM ai_jobs WHERE status IN {statuses} ORDER BY id ASC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        cur = conn.execute(
            f"""
            UPDATE ai_jobs
            SET status = 'running', updated_at = ?
            WHERE id = ? AND status IN {statuses}
            """,
            (now_iso, row["id"]),
        )
        if cur.rowcount == 0:
            return None
        return dict(conn.execute("SELECT * FROM ai_jobs WHERE id = ?", (row["id"],)).fetchone())


def _parse_ai_json(raw_text: str) -> dict | None:
    """Extract and parse a JSON object from raw model output (handling markdown fences and prose)."""
    text = (raw_text or "").strip()
    if not text:
        return None
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.MULTILINE).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        m = re.search(r"\{[^{}]*\}", text, flags=re.DOTALL)
        if not m:
            return None
        try:
            parsed = json.loads(m.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def _validate_answer_option(raw_ans, q_obj: dict) -> str:
    """Return A-D only if raw_ans is an exact valid label with non-empty option text."""
    if not isinstance(raw_ans, str):
        return ""
    letter = raw_ans.strip().upper()
    if letter not in ("A", "B", "C", "D"):
        return ""
    if not (q_obj.get(f"option_{letter.lower()}") or "").strip():
        return ""
    return letter


def _validate_confidence(raw_conf) -> float:
    try:
        val = float(raw_conf)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, val))


def _build_question_prompt(q_obj: dict, need_answer: bool, need_explanation: bool) -> str:
    opts = "\n".join(
        f"{ltr}) {q_obj.get(f'option_{ltr.lower()}', '').strip()}"
        for ltr in ("A", "B", "C", "D")
        if (q_obj.get(f"option_{ltr.lower()}") or "").strip()
    )
    if need_answer:
        return (
            "Solve this multiple-choice question. Respond with ONLY a JSON object:\n"
            '{"answer":"<A|B|C|D>","confidence":<0.0-1.0>,"explanation":"<concise 1-2 sentence explanation>"}\n\n'
            f"Question: {q_obj.get('question_text', '').strip()}\n{opts}"
        )
    return (
        "Provide a concise 1-2 sentence explanation for this multiple-choice question. "
        'Respond with ONLY a JSON object: {"explanation":"<concise explanation>"}\n\n'
        f"Question: {q_obj.get('question_text', '').strip()}\n{opts}"
    )


def generate_for_question(
    job: dict,
    q_obj: dict,
    needs_answer: bool = True,
    needs_explanation: bool = True,
) -> dict:
    """Generate provisional ai_local answer (with 1 low-confidence retry) and/or explanation independently."""
    model = job["model_name"]
    qid = q_obj["id"]
    exp_saved = False

    if needs_answer:
        prompt = _build_question_prompt(q_obj, need_answer=True, need_explanation=needs_explanation)
        res = generate_single(model, prompt)
        if not res.get("ok"):
            return res

        parsed = _parse_ai_json(res.get("response", {}).get("response", ""))
        ans = _validate_answer_option(parsed.get("answer") if parsed else None, q_obj)
        conf = _validate_confidence(parsed.get("confidence") if parsed else 0.0)
        exp_text = (parsed.get("explanation") or "").strip() if parsed and isinstance(parsed.get("explanation"), str) else ""

        # Exactly one same-model retry if low confidence or invalid/ambiguous answer
        if not ans or conf < CONFIDENCE_THRESHOLD:
            retry_res = generate_single(model, prompt)
            if not retry_res.get("ok"):
                return retry_res
            retry_parsed = _parse_ai_json(retry_res.get("response", {}).get("response", ""))
            retry_ans = _validate_answer_option(retry_parsed.get("answer") if retry_parsed else None, q_obj)
            retry_conf = _validate_confidence(retry_parsed.get("confidence") if retry_parsed else 0.0)
            retry_exp = (retry_parsed.get("explanation") or "").strip() if retry_parsed and isinstance(retry_parsed.get("explanation"), str) else ""
            if retry_ans and (not ans or retry_conf >= conf):
                ans, conf = retry_ans, retry_conf
            if retry_exp:
                exp_text = retry_exp

        if ans:
            with get_db() as conn:
                record_answer_candidate(
                    conn,
                    qid,
                    ans,
                    "ai_local",
                    "needs_verification",
                    confidence=conf,
                    metadata={"model": model},
                )
        if needs_explanation and exp_text:
            with get_db() as conn:
                exp_saved = record_question_explanation(
                    conn,
                    qid,
                    exp_text,
                    source="ai_local",
                    language="en",
                    status="ready",
                    metadata={"model": model},
                )

    if needs_explanation and not exp_saved:
        exp_prompt = _build_question_prompt(q_obj, need_answer=False, need_explanation=True)
        exp_res = generate_single(model, exp_prompt)
        if not exp_res.get("ok"):
            return exp_res
        raw_exp = exp_res.get("response", {}).get("response", "")
        parsed_exp = _parse_ai_json(raw_exp)
        exp_text = (parsed_exp.get("explanation") or "").strip() if parsed_exp and isinstance(parsed_exp.get("explanation"), str) else raw_exp.strip()
        if exp_text:
            with get_db() as conn:
                record_question_explanation(
                    conn,
                    qid,
                    exp_text,
                    source="ai_local",
                    language="en",
                    status="ready",
                    metadata={"model": model},
                )

    return {"ok": True}


def process_single_job(
    job: dict,
    item_handler: Optional[Callable[[dict, dict], dict]] = None,
) -> dict:
    """
    Execute one claimed job sequentially, one question at a time, with immediate per-question commits.
    Resource guard failures pause the job without consuming confidence retries.
    """
    job_id = job["id"]
    pdf_id = job["pdf_id"]

    with get_db() as conn:
        raw_ans = get_ai_eligible_questions(conn, pdf_id=pdf_id)
        answered_ai = {
            r["question_id"]
            for r in conn.execute(
                """
                SELECT DISTINCT qa.question_id
                FROM question_answers qa
                JOIN questions q ON q.id = qa.question_id
                WHERE q.pdf_id = ? AND qa.source = 'ai_local' AND qa.answer_option IN ('A', 'B', 'C', 'D')
                """,
                (pdf_id,),
            ).fetchall()
        }
        ans_map = {q["id"]: q for q in raw_ans if q["id"] not in answered_ai}
        exp_map = {q["id"]: q for q in get_questions_missing_explanations(conn, pdf_id=pdf_id)}
        all_qids = sorted(set(ans_map.keys()) | set(exp_map.keys()))

    processed = job.get("processed_questions", 0)

    for qid in all_qids:
        if _STOP_EVENT.is_set():
            now_iso = datetime.now(timezone.utc).isoformat()
            with get_db() as conn:
                conn.execute(
                    "UPDATE ai_jobs SET status = 'pending', updated_at = ? WHERE id = ?",
                    (now_iso, job_id),
                )
                return dict(conn.execute("SELECT * FROM ai_jobs WHERE id = ?", (job_id,)).fetchone())

        guard = check_resource_guard()
        if not guard["ok"]:
            now_iso = datetime.now(timezone.utc).isoformat()
            with get_db() as conn:
                conn.execute(
                    "UPDATE ai_jobs SET status = 'paused', last_error = ?, updated_at = ? WHERE id = ?",
                    (guard["reason"], now_iso, job_id),
                )
                return dict(conn.execute("SELECT * FROM ai_jobs WHERE id = ?", (job_id,)).fetchone())

        q_obj = ans_map.get(qid) or exp_map.get(qid)
        try:
            if item_handler is not None:
                outcome = item_handler(job, q_obj)
            else:
                with get_db() as conn:
                    still_ans, still_exp, fresh_q = _question_needs_ai(conn, qid)
                if not still_ans and not still_exp:
                    outcome = {"ok": True, "skipped": True}
                else:
                    outcome = generate_for_question(
                        job,
                        fresh_q or q_obj,
                        needs_answer=still_ans,
                        needs_explanation=still_exp,
                    )
            if outcome and outcome.get("resource_paused"):
                now_iso = datetime.now(timezone.utc).isoformat()
                with get_db() as conn:
                    conn.execute(
                        "UPDATE ai_jobs SET status = 'paused', last_error = ?, updated_at = ? WHERE id = ?",
                        (outcome.get("error", "Resource pressure"), now_iso, job_id),
                    )
                    return dict(conn.execute("SELECT * FROM ai_jobs WHERE id = ?", (job_id,)).fetchone())
            if outcome and not outcome.get("ok", True):
                # Runtime failure: increment runtime retry_count without consuming confidence retries
                now_iso = datetime.now(timezone.utc).isoformat()
                with get_db() as conn:
                    conn.execute(
                        "UPDATE ai_jobs SET status = 'paused', retry_count = retry_count + 1, last_error = ?, updated_at = ? WHERE id = ?",
                        (outcome.get("error", "Runtime error"), now_iso, job_id),
                    )
                    return dict(conn.execute("SELECT * FROM ai_jobs WHERE id = ?", (job_id,)).fetchone())
        except Exception as exc:
            now_iso = datetime.now(timezone.utc).isoformat()
            with get_db() as conn:
                conn.execute(
                    "UPDATE ai_jobs SET status = 'paused', retry_count = retry_count + 1, last_error = ?, updated_at = ? WHERE id = ?",
                    (str(exc), now_iso, job_id),
                )
                return dict(conn.execute("SELECT * FROM ai_jobs WHERE id = ?", (job_id,)).fetchone())

        processed += 1
        now_iso = datetime.now(timezone.utc).isoformat()
        with get_db() as conn:
            conn.execute(
                "UPDATE ai_jobs SET processed_questions = ?, updated_at = ? WHERE id = ?",
                (processed, now_iso, job_id),
            )

    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute(
            "UPDATE ai_jobs SET status = 'completed', processed_questions = ?, completed_at = ?, updated_at = ? WHERE id = ?",
            (processed, now_iso, now_iso, job_id),
        )
        return dict(conn.execute("SELECT * FROM ai_jobs WHERE id = ?", (job_id,)).fetchone())


def _claim_next_question_task(include_paused: bool = False) -> Optional[dict]:
    """Atomically claim the highest-priority pending (or paused) question task."""
    statuses = "('pending', 'paused')" if include_paused else "('pending')"
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        row = conn.execute(
            f"SELECT id FROM ai_question_queue WHERE status IN {statuses} ORDER BY priority DESC, id ASC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        cur = conn.execute(
            f"UPDATE ai_question_queue SET status = 'running', updated_at = ? WHERE id = ? AND status IN {statuses}",
            (now_iso, row["id"]),
        )
        if cur.rowcount == 0:
            return None
        return dict(conn.execute("SELECT * FROM ai_question_queue WHERE id = ?", (row["id"],)).fetchone())


def process_single_question_task(
    task: dict,
    item_handler: Optional[Callable[[dict, dict], dict]] = None,
) -> dict:
    """Process one question-level AI task with resource guards and idempotency."""
    task_id = task["id"]
    question_id = task["question_id"]

    with get_db() as conn:
        needs_ans, needs_exp, q_obj = _question_needs_ai(conn, question_id)

    if q_obj is None or (not needs_ans and not needs_exp):
        now_iso = datetime.now(timezone.utc).isoformat()
        with get_db() as conn:
            conn.execute(
                "UPDATE ai_question_queue SET status = 'completed', completed_at = ?, updated_at = ? WHERE id = ?",
                (now_iso, now_iso, task_id),
            )
            return dict(conn.execute("SELECT * FROM ai_question_queue WHERE id = ?", (task_id,)).fetchone())

    if _STOP_EVENT.is_set():
        now_iso = datetime.now(timezone.utc).isoformat()
        with get_db() as conn:
            conn.execute(
                "UPDATE ai_question_queue SET status = 'pending', updated_at = ? WHERE id = ?",
                (now_iso, task_id),
            )
            return dict(conn.execute("SELECT * FROM ai_question_queue WHERE id = ?", (task_id,)).fetchone())

    guard = check_resource_guard()
    if not guard["ok"]:
        now_iso = datetime.now(timezone.utc).isoformat()
        with get_db() as conn:
            conn.execute(
                "UPDATE ai_question_queue SET status = 'paused', last_error = ?, updated_at = ? WHERE id = ?",
                (guard["reason"], now_iso, task_id),
            )
            return dict(conn.execute("SELECT * FROM ai_question_queue WHERE id = ?", (task_id,)).fetchone())

    try:
        if item_handler is not None:
            outcome = item_handler(task, q_obj)
        else:
            outcome = generate_for_question(
                task,
                q_obj,
                needs_answer=needs_ans,
                needs_explanation=needs_exp,
            )
        if outcome and (outcome.get("resource_paused") or not outcome.get("ok", True)):
            now_iso = datetime.now(timezone.utc).isoformat()
            with get_db() as conn:
                conn.execute(
                    "UPDATE ai_question_queue SET status = 'paused', last_error = ?, updated_at = ? WHERE id = ?",
                    (outcome.get("error", "Paused"), now_iso, task_id),
                )
                return dict(conn.execute("SELECT * FROM ai_question_queue WHERE id = ?", (task_id,)).fetchone())
    except Exception as exc:
        now_iso = datetime.now(timezone.utc).isoformat()
        with get_db() as conn:
            conn.execute(
                "UPDATE ai_question_queue SET status = 'paused', last_error = ?, updated_at = ? WHERE id = ?",
                (str(exc), now_iso, task_id),
            )
            return dict(conn.execute("SELECT * FROM ai_question_queue WHERE id = ?", (task_id,)).fetchone())

    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute(
            "UPDATE ai_question_queue SET status = 'completed', completed_at = ?, updated_at = ? WHERE id = ?",
            (now_iso, now_iso, task_id),
        )
        return dict(conn.execute("SELECT * FROM ai_question_queue WHERE id = ?", (task_id,)).fetchone())


def run_next_work_item(
    include_paused: bool = False,
    item_handler: Optional[Callable[[dict, dict], dict]] = None,
) -> Optional[str]:
    """
    Fairly schedule the next work item:
    - Prioritizes on-demand question tasks, but yields to a background ai_jobs item
      after MAX_CONSECUTIVE_PRIORITY consecutive priority tasks to prevent starvation.
    Returns 'question', 'job', or None.
    """
    global _CONSECUTIVE_PRIORITY_COUNT
    if _CONSECUTIVE_PRIORITY_COUNT >= MAX_CONSECUTIVE_PRIORITY:
        bg_job = _claim_next_job(include_paused=include_paused)
        if bg_job is not None:
            _CONSECUTIVE_PRIORITY_COUNT = 0
            process_single_job(bg_job, item_handler=item_handler)
            return "job"

    q_task = _claim_next_question_task(include_paused=include_paused)
    if q_task is not None:
        _CONSECUTIVE_PRIORITY_COUNT += 1
        process_single_question_task(q_task, item_handler=item_handler)
        return "question"

    bg_job = _claim_next_job(include_paused=include_paused)
    if bg_job is not None:
        _CONSECUTIVE_PRIORITY_COUNT = 0
        process_single_job(bg_job, item_handler=item_handler)
        return "job"

    return None


def _worker_loop():
    """Single-worker sequential background loop; failures never crash Flask."""
    while not _STOP_EVENT.is_set():
        try:
            if run_next_work_item(include_paused=False) is not None:
                continue
            try:
                _WAKEUP_QUEUE.get(timeout=PAUSE_BACKOFF_SECONDS)
            except queue.Empty:
                if not _STOP_EVENT.is_set():
                    run_next_work_item(include_paused=True)
        except Exception:
            _STOP_EVENT.wait(timeout=1.0)


def start_worker(app=None) -> bool:
    """Start the single background worker thread safely (skipping Flask reloader parent)."""
    global _WORKER_THREAD
    if app is not None and getattr(app, "debug", False) and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return False

    with _WORKER_LOCK:
        if _WORKER_THREAD is not None and _WORKER_THREAD.is_alive():
            return False
        _STOP_EVENT.clear()
        recover_interrupted_jobs()
        _WORKER_THREAD = threading.Thread(target=_worker_loop, name="mcq-chef-ai-worker", daemon=True)
        _WORKER_THREAD.start()
        return True


def stop_worker(timeout: float = 5.0) -> None:
    """Signal graceful worker shutdown and wait up to timeout seconds."""
    global _WORKER_THREAD
    _STOP_EVENT.set()
    _WAKEUP_QUEUE.put(None)
    with _WORKER_LOCK:
        if _WORKER_THREAD is not None and _WORKER_THREAD.is_alive():
            _WORKER_THREAD.join(timeout=timeout)
        _WORKER_THREAD = None


atexit.register(stop_worker)
