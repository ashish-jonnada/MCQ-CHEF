import json
import os
import tempfile
import unittest
from unittest.mock import patch

import services.ai_worker as ai_worker
import services.db as db


class TestAIWorkerResume(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self._tmpdir.name, "test_ai_worker.db")
        db.init_db()
        ai_worker._STOP_EVENT.clear()

        with db.get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO pdfs (
                    original_filename, stored_filename, file_hash, file_size,
                    page_count, status, uploaded_at
                )
                VALUES ('sample.pdf', 'sample.pdf', 'hash123', 100, 1, 'processed', '2026-01-01T00:00:00Z')
                """
            )
            self.pdf_id = cur.lastrowid

    def tearDown(self):
        db.DB_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def _insert_question(self, num: str, correct_answer: str = "", source: str | None = None) -> int:
        with db.get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO questions (
                    pdf_id, question_number, question_text,
                    option_a, option_b, option_c, option_d, correct_answer, verification_status
                )
                VALUES (?, ?, ?, 'Opt A', 'Opt B', 'Opt C', 'Opt D', ?, ?)
                """,
                (
                    self.pdf_id,
                    num,
                    f"Question {num}?",
                    correct_answer,
                    "verified" if correct_answer else "needs_verification",
                ),
            )
            qid = cur.lastrowid
            if correct_answer and source:
                db.record_answer_candidate(conn, qid, correct_answer, source, "verified", confidence=1.0)
            return qid

    def test_pause_and_resume_processes_all_remaining_questions(self):
        """Scenarios 1, 2, 5, 6, 7: pause mid-job, resume, complete explanation-only & missing-answer questions."""
        q1 = self._insert_question("1")  # needs answer + explanation
        q2 = self._insert_question("2", correct_answer="B", source="pdf_inline")  # explanation-only
        q3 = self._insert_question("3")  # needs answer + explanation
        q4 = self._insert_question("4", correct_answer="C", source="manual")  # explanation-only

        job = ai_worker.enqueue_ai_job(self.pdf_id)
        self.assertEqual(job["total_questions"], 4)

        calls = []

        def fake_generate(model, prompt, options=None, timeout=60.0):
            calls.append(prompt)
            if len(calls) == 2:
                # Pause on 2nd question
                return {"ok": False, "resource_paused": True, "error": "Low RAM"}
            return {
                "ok": True,
                "response": {
                    "response": json.dumps(
                        {"answer": "A", "confidence": 0.9, "explanation": "Because A is correct."}
                    )
                },
            }

        with patch("services.ai_worker.check_resource_guard", return_value={"ok": True, "reason": ""}), \
             patch("services.ai_worker.generate_single", side_effect=fake_generate):
            paused_job = ai_worker.process_single_job(job)

        self.assertEqual(paused_job["status"], "paused")
        self.assertEqual(paused_job["processed_questions"], 1)

        # Resume the paused job
        resumed = ai_worker._claim_next_job(include_paused=True)
        self.assertIsNotNone(resumed)

        with patch("services.ai_worker.check_resource_guard", return_value={"ok": True, "reason": ""}), \
             patch("services.ai_worker.generate_single", side_effect=fake_generate):
            done_job = ai_worker.process_single_job(resumed)

        self.assertEqual(done_job["status"], "completed")
        self.assertEqual(done_job["processed_questions"], 4)
        self.assertEqual(done_job["total_questions"], 4)

        with db.get_db() as conn:
            # Trusted PDF/manual answers remain unchanged
            self.assertEqual(db.resolve_question_answer(conn, q2)["answer_option"], "B")
            self.assertEqual(db.resolve_question_answer(conn, q2)["source"], "pdf_inline")
            self.assertEqual(db.resolve_question_answer(conn, q4)["answer_option"], "C")
            self.assertEqual(db.resolve_question_answer(conn, q4)["source"], "manual")
            # Missing-answer questions got provisional ai_local answers
            self.assertEqual(db.resolve_question_answer(conn, q1)["source"], "ai_local")
            self.assertEqual(db.resolve_question_answer(conn, q3)["source"], "ai_local")
            # All 4 questions have ready explanations
            self.assertEqual(len(db.get_questions_missing_explanations(conn, pdf_id=self.pdf_id)), 0)

    def test_existing_ai_answer_and_explanation_not_regenerated_and_idempotent_recovery(self):
        """Scenarios 3, 4, 8: existing ai_local answer/explanation skipped; repeated recovery does not duplicate work."""
        q1 = self._insert_question("1")
        q2 = self._insert_question("2")

        with db.get_db() as conn:
            db.record_answer_candidate(conn, q1, "D", "ai_local", "needs_verification", confidence=0.85)
            db.record_question_explanation(conn, q1, "Existing AI explanation.", source="ai_local", status="ready")

        job = ai_worker.enqueue_ai_job(self.pdf_id)
        calls = []

        def fake_generate(model, prompt, options=None, timeout=60.0):
            calls.append(prompt)
            return {
                "ok": True,
                "response": {
                    "response": json.dumps(
                        {"answer": "A", "confidence": 0.9, "explanation": "Generated explanation."}
                    )
                },
            }

        with patch("services.ai_worker.check_resource_guard", return_value={"ok": True, "reason": ""}), \
             patch("services.ai_worker.generate_single", side_effect=fake_generate):
            done_job = ai_worker.process_single_job(job)

        self.assertEqual(done_job["status"], "completed")
        # Only q2 needed generation; q1 already had ai_local answer + explanation
        self.assertEqual(len(calls), 1)
        self.assertIn("Question 2?", calls[0])

        # Repeated recovery/re-run should not call generate_single again
        calls.clear()
        with patch("services.ai_worker.check_resource_guard", return_value={"ok": True, "reason": ""}), \
             patch("services.ai_worker.generate_single", side_effect=fake_generate):
            rerun_job = ai_worker.process_single_job(done_job)

        self.assertEqual(rerun_job["status"], "completed")
        self.assertEqual(len(calls), 0)


if __name__ == "__main__":
    unittest.main()
