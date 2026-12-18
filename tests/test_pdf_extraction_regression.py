import os
import unittest

from services.pdf_parser import extract_pdf_pages
from services.question_parser import extract_questions_from_pages


class TestPDFExtractionRegression(unittest.TestCase):
    def test_inline_answer_with_option_text_does_not_truncate_questions(self):
        pages = [
            {
                "page_number": 1,
                "text": "\n".join(
                    [
                        "Deep Learning: MCQ Question Bank",
                        "1. First question?",
                        "A) Opt A1",
                        "B) Opt B1",
                        "C) Opt C1",
                        "D) Opt D1",
                        "Correct Answer: C) Opt C1",
                        "Explanation: Because C1 is right.",
                        "2. Second question without answer?",
                        "A) Opt A2",
                        "B) Opt B2",
                        "C) Opt C2",
                        "D) Opt D2",
                        "3. Third question?",
                        "A) Opt A3",
                        "B) Opt B3",
                        "C) Opt C3",
                        "D) Opt D3",
                        "Correct Answer: B) Opt B3",
                    ]
                ),
            }
        ]
        qs = extract_questions_from_pages(pages)
        self.assertEqual([q["question_number"] for q in qs], ["1", "2", "3"])
        self.assertEqual(qs[0]["correct_answer"], "C")
        self.assertIn("Because C1 is right.", qs[0]["explanation"])
        self.assertEqual(qs[1]["correct_answer"], "")
        self.assertEqual(qs[1]["verification_status"], "needs_verification")
        self.assertEqual(qs[2]["correct_answer"], "B")

    def test_deep_learning_20_mcq_pdf_if_present(self):
        pdf_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "uploads",
            "0771904f660d_Deep_Learning_MCQ_Question_Bank.pdf",
        )
        if not os.path.isfile(pdf_path):
            self.skipTest("Local uploaded PDF not present")
        pages = extract_pdf_pages(pdf_path)["pages"]
        qs = extract_questions_from_pages(pages)
        self.assertEqual(len(qs), 20)
        self.assertEqual([q["question_number"] for q in qs], [str(i) for i in range(1, 21)])
        for q in qs:
            for k in ("option_a", "option_b", "option_c", "option_d"):
                self.assertTrue(q[k].strip(), f"Q{q['question_number']} missing {k}")
        self.assertEqual(sum(1 for q in qs if q["correct_answer"]), 10)
        self.assertEqual(sum(1 for q in qs if not q["correct_answer"]), 10)
        self.assertEqual(sum(1 for q in qs if q["explanation"]), 10)
