import json
import os
import tempfile
import unittest
from unittest.mock import patch

import app as flask_app
import services.ai_worker as ai_worker
import services.db as db


class TestPhase8IntelligentAI(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self._tmpdir.name, "test_phase8.db")
        db.init_db()
        ai_worker._STOP_EVENT.clear()
        ai_worker._CONSECUTIVE_PRIORITY_COUNT = 0

        with db.get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO pdfs (
                    original_filename, stored_filename, file_hash, file_size,
                    page_count, status, uploaded_at
                )
                VALUES ('p8.pdf', 'p8.pdf', 'p8hash', 100, 1, 'processed', '2026-01-01T00:00:00Z')
                """
            )
            self.pdf_id = cur.lastrowid

    def tearDown(self):
        db.DB_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def _insert_q(self, num: str, ans: str = "", source: str | None = None, with_exp: bool = False) -> int:
        with db.get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO questions (
                    pdf_id, question_number, question_text,
                    option_a, option_b, option_c, option_d, correct_answer, verification_status
                )
                VALUES (?, ?, ?, 'Opt A', 'Opt B', 'Opt C', 'Opt D', ?, ?)
                """,
                (self.pdf_id, num, f"Q{num}?", ans, "verified" if ans else "needs_verification"),
            )
            qid = cur.lastrowid
            if ans and source:
                db.record_answer_candidate(conn, qid, ans, source, "verified", confidence=1.0)
            if with_exp:
                db.record_question_explanation(conn, qid, f"Exp {num}", source="pdf", status="ready")
            return qid

    def test_question_level_scheduling_dedup_and_skip_completed(self):
        q_done = self._insert_q("1", ans="A", source="manual", with_exp=True)
        q_need = self._insert_q("2")

        res_done = ai_worker.enqueue_question_ai(q_done, priority=100)
        self.assertFalse(res_done["queued"])
        self.assertEqual(res_done["reason"], "already_complete")

        res1 = ai_worker.enqueue_question_ai(q_need, priority=50)
        self.assertTrue(res1["queued"])
        self.assertFalse(res1["deduplicated"])

        res2 = ai_worker.enqueue_question_ai(q_need, priority=200)
        self.assertTrue(res2["queued"])
        self.assertTrue(res2["deduplicated"])
        self.assertEqual(res2["priority"], 200)

        with db.get_db() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM ai_question_queue WHERE question_id = ?", (q_need,)).fetchone()[0]
            self.assertEqual(cnt, 1)

    def test_on_demand_priority_and_fair_background_scheduling(self):
        q_bg = self._insert_q("1")
        ai_worker.enqueue_ai_job(self.pdf_id)

        q_p1 = self._insert_q("2")
        q_p2 = self._insert_q("3")
        q_p3 = self._insert_q("4")
        q_p4 = self._insert_q("5")
        for qid in (q_p1, q_p2, q_p3, q_p4):
            ai_worker.enqueue_question_ai(qid, priority=100)

        def fake_gen(model, prompt, options=None, timeout=60.0):
            return {
                "ok": True,
                "response": {"response": json.dumps({"answer": "A", "confidence": 0.9, "explanation": "Ok."})},
            }

        order = []
        with patch("services.ai_worker.check_resource_guard", return_value={"ok": True, "reason": ""}), \
             patch("services.ai_worker.generate_single", side_effect=fake_gen):
            for _ in range(5):
                kind = ai_worker.run_next_work_item()
                if kind:
                    order.append(kind)

        # First 3 are priority question tasks, 4th yields to background job (starvation prevention), 5th is remaining question
        self.assertEqual(order, ["question", "question", "question", "job", "question"])

    def test_recover_interrupted_question_tasks_and_api_endpoint(self):
        q1 = self._insert_q("1")
        task = ai_worker.enqueue_question_ai(q1, priority=100)
        with db.get_db() as conn:
            conn.execute("UPDATE ai_question_queue SET status = 'running' WHERE id = ?", (task["id"],))

        recovered = ai_worker.recover_interrupted_jobs()
        self.assertEqual(recovered, 1)
        with db.get_db() as conn:
            status = conn.execute("SELECT status FROM ai_question_queue WHERE id = ?", (task["id"],)).fetchone()["status"]
            self.assertEqual(status, "pending")

        client = flask_app.app.test_client()
        resp = client.post(f"/api/questions/{q1}/ai-prioritize", json={"priority": 150})
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["queued"])
        self.assertTrue(data["deduplicated"])
        self.assertEqual(data["priority"], 150)

        resp_404 = client.post("/api/questions/999999/ai-prioritize", json={})
        self.assertEqual(resp_404.status_code, 404)

    def test_learn_mode_frontend_prioritization_wiring(self):
        quiz_js_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "quiz.js")
        with open(quiz_js_path, "r", encoding="utf-8") as f:
            src = f.read()

        self.assertIn("function maybePrioritizeLearnQuestion(q)", src)
        self.assertIn("_prioritizedQuestionIds.has(q.id)", src)
        self.assertIn("/api/questions/${q.id}/ai-prioritize", src)

        practice_block = src.split("function renderPracticeQuestion()")[1].split("function renderExamQuestion()")[0]
        exam_block = src.split("function renderExamQuestion()")[1]
        self.assertIn("maybePrioritizeLearnQuestion(q);", practice_block)
        self.assertNotIn("maybePrioritizeLearnQuestion", exam_block)
