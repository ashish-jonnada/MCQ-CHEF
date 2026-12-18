import re
from typing import Callable, Optional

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

# Answer with inline explanation: "Answer: B — Explanation text", "Correct Answer: C - text", "Answer: B. text"
INLINE_ANSWER_EXP_RE = re.compile(
    r"^(?:Correct\s+Answer|Correct\s+Option|Answer|Ans|Key)\s*[:.\-]?\s*\(?([A-Da-d])\)?\s*(?:—|–|-|\.)\s+(.+)$",
    re.IGNORECASE,
)

# Separate answer label: "Answer: B", "Correct Answer: C", "Correct option: D", "Ans: (A)"
ANSWER_RE = re.compile(
    r"^(?:Correct\s+Answer|Correct\s+Option|Answer|Ans|Key)\s*[:.\-]?\s*\(?([A-Da-d])\)?(?:\s*[:.\-–—\)]\s*.*)?$",
    re.IGNORECASE,
)

# Q-prefixed inline answer: "Q1: B"
Q_PREFIXED_ANSWER_RE = re.compile(
    r"^Q(?:uestion)?\.?\s*\d{1,4}\s*[:.\-]\s*\(?([A-Da-d])\)?\s*$",
    re.IGNORECASE,
)

# Blank answer placeholder with optional inline explanation: "Answer: ________ — Explanation: ..."
BLANK_ANSWER_PLACEHOLDER_RE = re.compile(
    r"^(?:Correct\s+Answer|Correct\s+Option|Answer|Ans|Key)\s*[:.\-]?\s*"
    r"(?:_{2,}|—+|–+|-+|\?+|N/?A|TBD|None)"
    r"(?:\s*(?:—|–|-|:|\.)\s*(?:(?:Explanation|Solution|Rationale|Reason)\s*[:.\-–—]\s*)?(.+))?$",
    re.IGNORECASE,
)

# Explanation heading: "Explanation:", "Solution:", "Rationale:", "Reason:"
EXPLANATION_RE = re.compile(
    r"^(?:Explanation|Solution|Rationale|Reason)\s*[:.\-–—]\s*(.*)$",
    re.IGNORECASE,
)

# Answer key header: "Answer Key", "Answers", "Solutions", "Correct Answers", "Key"
ANSWER_KEY_HEADER_RE = re.compile(
    r"^(?:Answer\s*Keys?|Correct\s+Answers?|Answers|Solutions|Key)\b(?:\s*[:\-–—].*)?$",
    re.IGNORECASE,
)

# Reference / Bibliography boundary
REFERENCE_HEADER_RE = re.compile(
    r"^(?:References?|Bibliography)\b(?:\s*[:\-–—].*)?$",
    re.IGNORECASE,
)

# Answer key entries: "1. A", "Q1: B", "26) (C)", "1 - D", "1 A"
ANSWER_KEY_PAIR_RE = re.compile(
    r"(?:Q(?:uestion)?\.?\s*)?(\d{1,4})(?:\s*[.):\-]\s*|\s+)\(?([A-Da-d])\)?(?=\s|$|[,;])",
    re.IGNORECASE,
)

# Page-number footer/header lines: "Page 1 of 4", "Page 3"
PAGE_NUM_LINE_RE = re.compile(r"^Page\s+\d+(?:\s+of\s+\d+)?$", re.IGNORECASE)

# Option marker anywhere in a line (handles single or multiple options per line)
INLINE_OPTION_RE = re.compile(
    r"(?:^|\s)\(?([A-Da-d])\s*[).]\s+"
)


# --- Pluggable Parsing Strategy Registries ---

def _strategy_inline_answer_with_exp(line: str) -> Optional[dict]:
    m = INLINE_ANSWER_EXP_RE.match(line)
    if not m:
        return None
    return {
        "answer": m.group(1).upper(),
        "explanation": m.group(2).strip(),
        "source": "pdf_inline",
        "strategy": "inline_answer_with_explanation",
    }


def _strategy_separate_answer_label(line: str) -> Optional[dict]:
    m = ANSWER_RE.match(line)
    if not m:
        return None
    return {
        "answer": m.group(1).upper(),
        "explanation": "",
        "source": "pdf_inline",
        "strategy": "separate_answer_label",
    }


def _strategy_q_prefixed_answer(line: str) -> Optional[dict]:
    m = Q_PREFIXED_ANSWER_RE.match(line)
    if not m:
        return None
    return {
        "answer": m.group(1).upper(),
        "explanation": "",
        "source": "pdf_inline",
        "strategy": "q_prefixed_answer_label",
    }


def _strategy_blank_answer_placeholder(line: str) -> Optional[dict]:
    m = BLANK_ANSWER_PLACEHOLDER_RE.match(line)
    if not m:
        return None
    return {
        "answer": "",
        "explanation": (m.group(1) or "").strip(),
        "source": "",
        "strategy": "blank_answer_placeholder",
    }


ANSWER_LINE_STRATEGIES: list[Callable[[str], Optional[dict]]] = [
    _strategy_inline_answer_with_exp,
    _strategy_separate_answer_label,
    _strategy_q_prefixed_answer,
    _strategy_blank_answer_placeholder,
]


def parse_answer_line(line: str) -> Optional[dict]:
    """Run registered answer-line strategies in priority order."""
    for strategy in ANSWER_LINE_STRATEGIES:
        res = strategy(line)
        if res is not None:
            return res
    return None


def _detect_recurring_furniture(pages: list[dict]) -> set[str]:
    """Identify short non-question/non-option lines that repeat verbatim across >= 2 pages."""
    if len(pages) < 2:
        return set()
    page_line_counts: dict[str, int] = {}
    for p in pages:
        seen = {ln.strip() for ln in p["text"].splitlines() if ln.strip()}
        for ln in seen:
            if (
                6 <= len(ln) <= 100
                and not QUESTION_RE.match(ln)
                and not INLINE_OPTION_RE.match(ln)
                and not SECTION_RE.match(ln)
                and not ANSWER_RE.match(ln)
                and not INLINE_ANSWER_EXP_RE.match(ln)
            ):
                page_line_counts[ln] = page_line_counts.get(ln, 0) + 1
    return {ln for ln, cnt in page_line_counts.items() if cnt >= 2}


def _split_inline_options(line: str) -> list[tuple[str, str]]:
    """Split a line containing one or more options like 'A) Red  B) Green'."""
    matches = list(INLINE_OPTION_RE.finditer(line))
    if not matches or matches[0].start() != 0:
        return []

    results = []
    for i, m in enumerate(matches):
        letter = m.group(1).upper()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(line)
        results.append((letter, line[start:end].strip()))
    return results


def _finalize_question(q: dict) -> dict:
    """Validate extracted question, options, answer, and explanation without fabricating missing data."""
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
    if q.get("ambiguous_answer"):
        reasons.append("Conflicting answer key entries")
        ans = ""
    elif ans not in ("A", "B", "C", "D"):
        reasons.append("Missing correct answer")
        ans = ""
    elif not q["options"].get(ans, "").strip():
        reasons.append(f"Answer option {ans} is missing")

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
        "answer_source": q.get("answer_source", "") if ans else "",
        "explanation": q.get("explanation", "").strip(),
        "source_page": q["source_page"],
        "verification_status": status,
        "verification_reason": "; ".join(reasons),
    }


def extract_questions_from_pages(pages: list[dict]) -> list[dict]:
    """
    Multi-strategy MCQ, answer, and explanation extractor.
    Preserves original wording, options, answers, explanations, section headings, and page numbers.
    """
    raw_questions: list[dict] = []
    recurring_furniture = _detect_recurring_furniture(pages)
    answer_key: dict[str, str] = {}
    section_answer_keys: dict[tuple[str, str], str] = {}
    ambiguous_keys: set[str] = set()
    ambiguous_section_keys: set[tuple[str, str]] = set()
    key_section = "General"

    current_section = "General"
    current_q: Optional[dict] = None
    current_opt: Optional[str] = None
    in_explanation = False
    in_answer_key = False
    pending_q_num: Optional[str] = None
    pending_q_page: int = 1
    pending_key_num: Optional[str] = None

    def flush_current():
        nonlocal current_q, current_opt, in_explanation
        if current_q is not None:
            raw_questions.append(current_q)
            current_q = None
            current_opt = None
            in_explanation = False

    def record_key_pair(qn: str, al: str):
        sk = (key_section, qn)
        if sk in section_answer_keys and section_answer_keys[sk] != al:
            ambiguous_section_keys.add(sk)
        else:
            section_answer_keys[sk] = al
        if qn in answer_key and answer_key[qn] != al:
            ambiguous_keys.add(qn)
        else:
            answer_key[qn] = al

    for page in pages:
        page_num = page["page_number"]
        for raw_line in page["text"].splitlines():
            line = raw_line.strip()
            if not line or line in recurring_furniture or PAGE_NUM_LINE_RE.match(line):
                continue

            if REFERENCE_HEADER_RE.match(line):
                flush_current()
                pending_q_num = None
                continue

            if ANSWER_KEY_HEADER_RE.match(line) and parse_answer_line(line) is None:
                flush_current()
                in_answer_key = True
                pending_q_num = None
                pending_key_num = None
                continue

            if in_answer_key:
                if SECTION_RE.match(line):
                    key_section = line
                    pending_key_num = None
                    continue
                pairs = ANSWER_KEY_PAIR_RE.findall(line)
                if pairs:
                    pending_key_num = None
                    for q_num, ans_letter in pairs:
                        record_key_pair(str(q_num), ans_letter.upper())
                    continue
                m_knum = re.match(r"^(?:Q\.?\s*)?(\d{1,4})$", line, re.IGNORECASE)
                if m_knum:
                    pending_key_num = m_knum.group(1)
                    continue
                m_kopt = re.match(r"^\(?([A-Da-d])\)?$", line)
                if m_kopt and pending_key_num is not None:
                    record_key_pair(str(pending_key_num), m_kopt.group(1).upper())
                    pending_key_num = None
                    continue
                pending_key_num = None
                continue

            if SECTION_RE.match(line):
                flush_current()
                pending_q_num = None
                current_section = line
                continue

            m_num_only = QUESTION_NUM_ONLY_RE.match(line)
            if m_num_only:
                flush_current()
                pending_q_num = m_num_only.group(1)
                pending_q_page = page_num
                continue

            if pending_q_num is not None:
                current_q = {
                    "question_number": pending_q_num,
                    "section_name": current_section,
                    "question_text": line,
                    "options": {},
                    "correct_answer": "",
                    "explanation": "",
                    "source_page": pending_q_page,
                }
                current_opt = None
                in_explanation = False
                pending_q_num = None
                continue

            # Answer line strategies (including inline answer + explanation & blank placeholders)
            if current_q is not None:
                ans_hit = parse_answer_line(line)
                if ans_hit is not None:
                    if ans_hit["answer"]:
                        if current_q["correct_answer"] and current_q["correct_answer"] != ans_hit["answer"]:
                            current_q["ambiguous_answer"] = True
                        else:
                            current_q["correct_answer"] = ans_hit["answer"]
                            current_q["answer_source"] = ans_hit["source"]
                    current_opt = None
                    if ans_hit["explanation"]:
                        prev_exp = current_q.get("explanation", "")
                        current_q["explanation"] = f"{prev_exp} {ans_hit['explanation']}".strip() if prev_exp else ans_hit["explanation"]
                        in_explanation = True
                    else:
                        in_explanation = False
                    continue

            # Separate Explanation / Solution / Rationale / Reason heading
            m_exp = EXPLANATION_RE.match(line)
            if m_exp and current_q is not None:
                in_explanation = True
                current_opt = None
                exp_body = m_exp.group(1).strip()
                if exp_body:
                    prev_exp = current_q.get("explanation", "")
                    current_q["explanation"] = f"{prev_exp} {exp_body}".strip() if prev_exp else exp_body
                continue

            # Options (only when not inside explanation)
            if current_q is not None and not in_explanation:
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
                    "explanation": "",
                    "source_page": page_num,
                }
                current_opt = None
                in_explanation = False
                continue

            # Continuation line for explanation, current option, or question text
            if current_q is not None:
                if in_explanation:
                    prev_exp = current_q.get("explanation", "")
                    current_q["explanation"] = f"{prev_exp} {line}".strip() if prev_exp else line
                elif current_opt is not None:
                    prev = current_q["options"].get(current_opt, "")
                    current_q["options"][current_opt] = f"{prev} {line}".strip()
                elif not current_q["options"]:
                    current_q["question_text"] = f"{current_q['question_text']} {line}".strip()

    flush_current()

    # Apply extracted answer-key mappings for questions missing an inline answer
    for q in raw_questions:
        if q["correct_answer"]:
            continue
        qn = str(q["question_number"])
        sec = q["section_name"].strip() or "General"
        sk = (sec, qn)
        if sk in ambiguous_section_keys or (sk not in section_answer_keys and qn in ambiguous_keys):
            q["ambiguous_answer"] = True
        elif sk in section_answer_keys:
            q["correct_answer"] = section_answer_keys[sk]
            q["answer_source"] = "pdf_key"
        elif qn in answer_key:
            q["correct_answer"] = answer_key[qn]
            q["answer_source"] = "pdf_key"

    return [_finalize_question(q) for q in raw_questions]
