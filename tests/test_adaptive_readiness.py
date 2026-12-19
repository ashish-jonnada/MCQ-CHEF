import json
import os
import tempfile
import unittest

import app as flask_app
import services.ai_worker as ai_worker
import services.db as db


class TestPhase9Readiness(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db_path = db.DB_PATH
        db.DB_PATH = os.path.join(self._tmpdir.name, "test_phase9.db")
        db.init_db()

        with db.get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO pdfs (
                    original_filename, stored_filename, file_hash, file_size,
                    page_count, status, uploaded_at
                )
                VALUES ('p9.pdf', 'p9.pdf', 'p9hash', 100, 1, 'processed', '2026-01-01T00:00:00Z')
                """
            )
            self.pdf_id = cur.lastrowid

    def tearDown(self):
        db.DB_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def _insert_q(self, num: str, ans: str = "", source: str | None = None, v_status: str = "needs_verification") -> int:
        with db.get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO questions (
                    pdf_id, question_number, question_text,
                    option_a, option_b, option_c, option_d, correct_answer, verification_status
                )
                VALUES (?, ?, ?, 'Opt A', 'Opt B', 'Opt C', 'Opt D', ?, ?)
                """,
                (self.pdf_id, num, f"Q{num}?", ans, v_status),
            )
            qid = cur.lastrowid
            if ans and source:
                db.record_answer_candidate(conn, qid, ans, source, v_status, confidence=0.95)
            return qid

    def test_four_readiness_classifications_and_transition(self):
        q_ver = self._insert_q("1", ans="A", source="manual", v_status="verified")
        q_ai = self._insert_q("2", ans="B", source="ai_local", v_status="needs_verification")
        q_proc = self._insert_q("3")
        q_none = self._insert_q("4")

        ai_worker.enqueue_question_ai(q_proc, priority=100)

        with db.get_db() as conn:
            rows = {
                r["id"]: r
                for r in conn.execute("SELECT * FROM questions WHERE pdf_id = ? ORDER BY id ASC", (self.pdf_id,)).fetchall()
            }
            self.assertEqual(db.classify_question_readiness(conn, rows[q_ver]), "verified")
            self.assertEqual(db.classify_question_readiness(conn, rows[q_ai]), "ai_generated")
            self.assertEqual(db.classify_question_readiness(conn, rows[q_proc]), "processing")
            self.assertEqual(db.classify_question_readiness(conn, rows[q_none]), "no_answer")

            # Simulate AI completion on q_proc
            db.record_answer_candidate(conn, q_proc, "C", "ai_local", "needs_verification", confidence=0.9)
            conn.execute("UPDATE ai_question_queue SET status = 'completed' WHERE question_id = ?", (q_proc,))
            updated_row = conn.execute("SELECT * FROM questions WHERE id = ?", (q_proc,)).fetchone()
            self.assertEqual(db.classify_question_readiness(conn, updated_row), "ai_generated")

    def test_readiness_endpoint_counts_order_and_exam_isolation(self):
        q1 = self._insert_q("1", ans="A", source="pdf_inline", v_status="verified")
        q2 = self._insert_q("2", ans="B", source="ai_local", v_status="needs_verification")
        q3 = self._insert_q("3")
        qids = [q1, q2, q3]

        with db.get_db() as conn:
            learn_sid = conn.execute(
                """
                INSERT INTO quiz_sessions (pdf_id, mode, question_ids_json, total_questions, status, started_at, last_activity_at, created_at, updated_at)
                VALUES (?, 'learn', ?, 3, 'in_progress', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
                """,
                (self.pdf_id, json.dumps(qids)),
            ).lastrowid
            exam_sid = conn.execute(
                """
                INSERT INTO quiz_sessions (pdf_id, mode, question_ids_json, total_questions, status, started_at, last_activity_at, created_at, updated_at, expires_at)
                VALUES (?, 'exam', ?, 3, 'in_progress', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z', '2099-01-01T00:00:00Z')
                """,
                (self.pdf_id, json.dumps(qids)),
            ).lastrowid

        client = flask_app.app.test_client()
        resp = client.get(f"/api/quiz-sessions/{learn_sid}/readiness")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["counts"], {"verified": 1, "ai_generated": 1, "processing": 0, "no_answer": 1, "total": 3})
        self.assertEqual([item["id"] for item in data["questions"]], qids)

        exam_resp = client.get(f"/api/quiz-sessions/{exam_sid}/readiness")
        self.assertEqual(exam_resp.status_code, 403)

        # Initial session load: Learn Mode includes readiness; Exam Mode hides readiness & correct_answer
        init_learn = client.get(f"/api/quiz-sessions/{learn_sid}").get_json()
        self.assertEqual([q["readiness"] for q in init_learn["questions"]], ["verified", "ai_generated", "no_answer"])

        init_exam = client.get(f"/api/quiz-sessions/{exam_sid}").get_json()
        for q in init_exam["questions"]:
            self.assertNotIn("readiness", q)
            self.assertEqual(q["correct_answer"], "")

    def test_frontend_polling_guards_and_filters_present(self):
        quiz_js_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "quiz.js")
        with open(quiz_js_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("function pollLearnReadiness()", src)
        self.assertIn("document.hidden", src)
        self.assertIn("quizState.readinessPollInFlight", src)
        self.assertIn("stopReadinessPolling()", src)
        self.assertIn("function applyReadinessFilter(filterKey)", src)
        self.assertIn('btn.hidden = key !== "all" && (counts[key] || 0) === 0', src)
        self.assertIn('if (quizState.readinessFilter !== "all" && (counts[quizState.readinessFilter] || 0) === 0)', src)

    def test_frontend_ai_completion_notifications_wiring(self):
        quiz_js_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "quiz.js")
        with open(quiz_js_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("function notifyAiCompletions(newlyReady)", src)
        self.assertIn("questions are ready for review.", src)
        self.assertIn("is ready (Needs Review).", src)
        self.assertIn("quizState.notifiedAiQuestionIds.has(q.id)", src)
        self.assertIn("function navigateToNotifiedQuestion(questionId)", src)
        self.assertIn('quizState.mode !== "learn"', src)
        self.assertIn("quizState.toastQueue.push(message)", src)
        self.assertIn("quizState.toastVisible", src)
        self.assertIn("}, 4000);", src)
        self.assertIn('e.key !== "Escape"', src)
        self.assertIn("_prioritizedQuestionIds.has(q.id)", src)
        self.assertIn("if (q.id !== activeQId)", src)
        self.assertIn("if (ans && item.correct_answer)", src)
        self.assertIn('cls += " option-item--selected"', src)

    def test_quiz_summary_source_vs_ai_readiness_and_modal_wiring(self):
        q1 = self._insert_q("1", ans="A", source="pdf_inline", v_status="verified")
        q2 = self._insert_q("2", ans="B", source="ai_local", v_status="needs_verification")
        q3 = self._insert_q("3")
        q4 = self._insert_q("4")
        ai_worker.enqueue_question_ai(q3, priority=100)

        client = flask_app.app.test_client()
        resp = client.get(f"/api/pdfs/{self.pdf_id}/quiz-summary?section=all&count=all")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["total_questions"], 4)
        self.assertEqual(data["source_answers_available"], 1)
        self.assertEqual(data["missing_in_pdf"], 3)
        self.assertEqual(data["verified"], 1)
        self.assertEqual(data["ai_generated"], 1)
        self.assertEqual(data["processing"], 1)
        self.assertEqual(data["no_answer"], 1)
        self.assertNotIn("correct_answer", data)

        quiz_js_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "js", "quiz.js")
        with open(quiz_js_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("/quiz-summary?", src)
        self.assertIn("quizStartConfirmModal", src)
        self.assertIn("quizConfirmProceedBtn", src)
