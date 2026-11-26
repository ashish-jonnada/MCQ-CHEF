import re
from typing import Optional

# Section / lesson / unit / part / module / topic headings (exclude Chapter titles)
SECTION_RE = re.compile(
    r"^(?:Section|Lesson|Unit|Part|Module|Topic)\s+[A-Za-z0-9IVXivx]+(?:\s*[:.\-–—]\s*.*)?$",
    re.IGNORECASE,
)

# Question start: "Q26.", "Q.26", "Q 26)", "26.", "26)", "Question 26:"
QUESTION_RE = re.compile(
    r"^(?:Q(?:uestion)?\.?\s*)?(\d{1,4})\s*[.):\-]\s+(.+)$",
    re.IGNORECASE,
)

# Standalone question number line: "Q26." or "26."
QUESTION_NUM_ONLY_RE = re.compile(
    r"^(?:Q(?:uestion)?\.?\s*)?(\d{1,4})\s*[.):\-]\s*$",
    re.IGNORECASE,
)

# Answer line: "Answer: A", "Ans: (B)", "Correct Answer: C", "Key: D"
ANSWER_RE = re.compile(
    r"^(?:Correct\s+Answer|Answer|Ans|Key)\s*[:.\-]?\s*\(?([A-Da-d])\)?(?:\s*[-–).].*)?$",
    re.IGNORECASE,
)

# Answer key header: "Answer Key", "Answers", "Solutions"
ANSWER_KEY_HEADER_RE = re.compile(
    r"^(?:Answer\s+Key|Answers|Solutions)\s*[:\-]?$",
    re.IGNORECASE,
)

# Answer key entries: "1. A", "Q1: B", "26) C"
ANSWER_KEY_PAIR_RE = re.compile(
    r"(?:Q(?:uestion)?\.?\s*)?(\d{1,4})\s*[.):\-]\s*\(?([A-Da-d])\)?(?=\s|$|[,;])",
    re.IGNORECASE,
)

# Option marker anywhere in a line (handles single or multiple options per line)
INLINE_OPTION_RE = re.compile(
    r"(?:^|\s)\(?([A-Da-d])\s*[).]\s+"
)


def _split_inline_options(line: str) -> list[tuple[str, str]]:
    """
    Split a line that may contain one or more options, e.g.:
    'A) Red  B) Green  C) Blue  D) Yellow'
    Returns list of (letter_upper, option_text).
    """
    matches = list(INLINE_OPTION_RE.finditer(line))
    if not matches:
        return []

    # First match must be at the start of the line to avoid false positives in prose
    if matches[0].start() != 0:
        return []

    results = []
    for i, m in enumerate(matches):
        letter = m.group(1).upper()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(line)
        opt_text = line[start:end].strip()
        results.append((letter, opt_text))
    return results


def _finalize_question(q: dict) -> dict:
    """Compute verification status and clean fields without inventing missing data."""
    reasons = []
    q_text = q["question_text"].strip()
    if not q_text or len(q_text) < 3:
        reasons.append("Missing or incomplete question text")

    missing_opts = [
        letter for letter in ("A", "B", "C", "D")
        if not q["options"].get(letter, "").strip()
    ]
    if missing_opts:
        reasons.append(f"Missing option(s): {', '.join(missing_opts)}")

    ans = q["correct_answer"].strip().upper()
    if ans not in ("A", "B", "C", "D"):
        reasons.append("Missing correct answer")
        ans = ""

    status = "needs_verification" if reasons else "verified"
    return {
        "question_number": str(q["question_number"]),
        "section_name": q["section_name"].strip() or "General",
        "question_text": q_text,
        "option_a": q["options"].get("A", "").strip(),
        "option_b": q["options"].get("B", "").strip(),
        "option_c": q["options"].get("C", "").strip(),
        "option_d": q["options"].get("D", "").strip(),
        "correct_answer": ans,
        "source_page": q["source_page"],
        "verification_status": status,
        "verification_reason": "; ".join(reasons),
    }


def extract_questions_from_pages(pages: list[dict]) -> list[dict]:
    """
    Parse structured MCQs from ordered PDF page text.
    Preserves original wording, options, answers, section headings, and page numbers.
    """
    raw_questions: list[dict] = []
    answer_key: dict[str, str] = {}

    current_section = "General"
    current_q: Optional[dict] = None
    current_opt: Optional[str] = None
    in_answer_key = False
    pending_q_num: Optional[str] = None
    pending_q_page: int = 1

    def flush_current():
        nonlocal current_q, current_opt
        if current_q is not None:
            raw_questions.append(current_q)
            current_q = None
            current_opt = None

    for page in pages:
        page_num = page["page_number"]
        lines = page["text"].splitlines()

        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue

            # Check for Answer Key section header
            if ANSWER_KEY_HEADER_RE.match(line):
                flush_current()
                in_answer_key = True
                pending_q_num = None
                continue

            if in_answer_key:
                # If a new section or full question starts, exit answer key mode
                if SECTION_RE.match(line):
                    in_answer_key = False
                    current_section = line
                    continue
                pairs = ANSWER_KEY_PAIR_RE.findall(line)
                if pairs:
                    for q_num, ans_letter in pairs:
                        answer_key[str(q_num)] = ans_letter.upper()
                    continue

            # Section heading
            if SECTION_RE.match(line):
                flush_current()
                pending_q_num = None
                current_section = line
                continue

            # Standalone question number on its own line
            m_num_only = QUESTION_NUM_ONLY_RE.match(line)
            if m_num_only:
                flush_current()
                pending_q_num = m_num_only.group(1)
                pending_q_page = page_num
                continue

            # If previous line was just a question number, treat this line as question text
            if pending_q_num is not None:
                current_q = {
                    "question_number": pending_q_num,
                    "section_name": current_section,
                    "question_text": line,
                    "options": {},
                    "correct_answer": "",
                    "source_page": pending_q_page,
                }
                current_opt = None
                pending_q_num = None
                continue

            # Answer line
            m_ans = ANSWER_RE.match(line)
            if m_ans and current_q is not None:
                current_q["correct_answer"] = m_ans.group(1).upper()
                current_opt = None
                continue

            # Options (only if we are inside a question, or if option A starts)
            if current_q is not None:
                inline_opts = _split_inline_options(line)
                if inline_opts:
                    for letter, opt_text in inline_opts:
                        current_q["options"][letter] = opt_text
                        current_opt = letter
                    continue

            # New question start
            m_q = QUESTION_RE.match(line)
            if m_q:
                flush_current()
                current_q = {
                    "question_number": m_q.group(1),
                    "section_name": current_section,
                    "question_text": m_q.group(2).strip(),
                    "options": {},
                    "correct_answer": "",
                    "source_page": page_num,
                }
                current_opt = None
                continue

            # Continuation line for current option or question text
            if current_q is not None:
                if current_opt is not None:
                    prev = current_q["options"].get(current_opt, "")
                    current_q["options"][current_opt] = f"{prev} {line}".strip()
                elif not current_q["options"]:
                    current_q["question_text"] = f"{current_q['question_text']} {line}".strip()

    flush_current()

    # Apply any extracted answer key entries for questions missing an inline answer
    for q in raw_questions:
        if not q["correct_answer"] and q["question_number"] in answer_key:
            q["correct_answer"] = answer_key[q["question_number"]]

    return [_finalize_question(q) for q in raw_questions]
