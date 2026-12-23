import json
import os
import tempfile
import unittest
from unittest.mock import patch

import app as flask_app
import services.ai_worker as ai_worker
import services.db as db


class TestPhase10AdaptiveBuffering(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self._tmpdir.name, "test_phase10.db")
        db.init_db()
        ai_worker._STOP_EVENT.clear()
        ai_worker._CONSECUTIVE_PRIORITY_COUNT = 0

        with db.get_db() as conn:
            self.pdf_id = conn.execute(
                """
                INSERT INTO pdfs (
                    original_filename, stored_filename, file_hash, file_size,
                    page_count, status, uploaded_at
                )
                VALUES ('p10.pdf', 'p10.pdf', 'p10hash', 100, 1, 'processed', '2026-01-01T00:00:00Z')
                """
            ).lastrowid

    def tearDown(self):
        db.DB_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def _insert_q(self, num: str, ans: str = "", source: str | None = None) -> int:
        with db.get_db() as conn:
            qid = conn.execute(
                """
                INSERT INTO questions (
                    pdf_id, question_number, question_text,
                    option_a, option_b, option_c, option_d, correct_answer, verification_status
                )
                VALUES (?, ?, ?, 'Opt A', 'Opt B', 'Opt C', 'Opt D', ?, ?)
                """,
                (self.pdf_id, num, f"Q{num}?", ans, "verified" if ans else "needs_verification"),
            ).lastrowid
            if ans and source:
                db.record_answer_candidate(conn, qid, ans, source, "verified", confidence=1.0)
            return qid

    def _create_session(self, mode: str, qids: list[int]) -> int:
        with db.get_db() as conn:
            return conn.execute(
                """
                INSERT INTO quiz_sessions (
                    pdf_id, mode, question_ids_json, total_questions, status,
                    started_at, last_activity_at, created_at, updated_at, expires_at
                )
                VALUES (?, ?, ?, ?, 'in_progress', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2099-01-01T00:00:00Z')
                """,
                (self.pdf_id, mode, json.dumps(qids), len(qids)),
            ).lastrowid

    def test_ai_buffer_endpoint_validation_priorities_and_no_downgrade(self):
        q1 = self._insert_q("1")
        q2 = self._insert_q("2")
        q3 = self._insert_q("3")
        q4 = self._insert_q("4")
        q_outside = self._insert_q("5")
        learn_sid = self._create_session("learn", [q1, q2, q3, q4])
        exam_sid = self._create_session("exam", [q1, q2, q3, q4])

        client = flask_app.app.test_client()

        # 404 missing session
        self.assertEqual(client.post("/api/quiz-sessions/999999/ai-buffer", json={"active_question_id": q1}).status_code, 404)
        # 403 Exam Mode
        self.assertEqual(client.post(f"/api/quiz-sessions/{exam_sid}/ai-buffer", json={"active_question_id": q1}).status_code, 403)
        # 400 malformed / non-member IDs
        self.assertEqual(client.post(f"/api/quiz-sessions/{learn_sid}/ai-buffer", data="not-json").status_code, 400)
        self.assertEqual(client.post(f"/api/quiz-sessions/{learn_sid}/ai-buffer", json={"active_question_id": q_outside}).status_code, 400)
        self.assertEqual(client.post(f"/api/quiz-sessions/{learn_sid}/ai-buffer", json={"active_question_id": q1, "upcoming_question_ids": [q_outside]}).status_code, 400)

        # Valid request: duplicates, active in upcoming, and >2 upcoming capped at 2
        resp = client.post(
            f"/api/quiz-sessions/{learn_sid}/ai-buffer",
            json={"active_question_id": q1, "upcoming_question_ids": [q1, q2, q2, q3, q4]},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["active"]["priority"], 100)
        self.assertEqual([u["question_id"] for u in data["upcoming"]], [q2, q3])
        self.assertTrue(all(u["priority"] == 50 for u in data["upcoming"]))

        # No downgrade: passing q1 (currently 100) as upcoming (50) keeps q1 at 100; q2 upgraded to 100
        resp2 = client.post(
            f"/api/quiz-sessions/{learn_sid}/ai-buffer",
            json={"active_question_id": q2, "upcoming_question_ids": [q1]},
        )
        self.assertEqual(resp2.status_code, 200)
        with db.get_db() as conn:
            p1 = conn.execute("SELECT priority FROM ai_question_queue WHERE question_id = ?", (q1,)).fetchone()["priority"]
            p2 = conn.execute("SELECT priority FROM ai_question_queue WHERE question_id = ?", (q2,)).fetchone()["priority"]
            self.assertEqual(p1, 100)
            self.assertEqual(p2, 100)

    def test_cross_queue_recheck_prevents_duplicate_generation(self):
        q1 = self._insert_q("1")
        q2 = self._insert_q("2")
        job = ai_worker.enqueue_ai_job(self.pdf_id)

        # Simulate question-level queue completing q1 before process_single_job reaches it
        with db.get_db() as conn:
            db.record_answer_candidate(conn, q1, "A", "ai_local", "needs_verification", confidence=0.9)
            db.record_question_explanation(conn, q1, "Ready.", source="ai_local", status="ready")

        calls = []

        def fake_gen(model, prompt, options=None, timeout=60.0):
            calls.append(prompt)
            return {"ok": True, "response": {"response": json.dumps({"answer": "B", "confidence": 0.9, "explanation": "Ok."})}}

        with patch("services.ai_worker.check_resource_guard", return_value={"ok": True, "reason": ""}), \
             patch("services.ai_worker.generate_single", side_effect=fake_gen):
            done = ai_worker.process_single_job(job)

        self.assertEqual(done["status"], "completed")
        self.assertEqual(len(calls), 1)
        self.assertIn("Q2?", calls[0])

    def test_frontend_buffering_debounce_and_visited_only_notifications(self):
        quiz_js_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "quiz.js")
        with open(quiz_js_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("const _bufferedQuestionIds = new Set();", src)
        self.assertIn("let _bufferSeq = 0;", src)
        self.assertIn("}, 150);", src)
        self.assertIn("_prioritizedQuestionIds.has(q.id)", src)
        self.assertIn("if (res.ok) {", src)
        self.assertIn("const _activePromotedQuestionIds = new Set();", src)
        self.assertIn("!_activePromotedQuestionIds.has(q.id)", src)
