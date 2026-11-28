# MCQ-CHEF

**MCQ-CHEF** is an offline-capable, local-first Multiple-Choice Question (MCQ) study, practice, and examination platform (PWA-enabled) built with Flask, SQLite, PyMuPDF, and local Ollama AI.

---

## What's New in v1.1.0

- **Local AI Engine (Ollama)**: Offline background AI worker generating provisional answers and concise 1–2 sentence explanations for unkeyed or unverified questions.
  - **Production Default**: `gemma3:4b` (`temperature: 0.2`, `num_predict: 160`, `num_ctx: 1024`).
  - **Alternative Model**: `qwen3.5:9b` (`think: false`).
  - **Hardware Resource Guards**: Automatic pause/resume protection ensuring sufficient available RAM (`>= 1536 MiB`), swap headroom (`>= 256 MiB`), and VRAM (`>= 512 MiB`).
  - **Strict Hierarchy & Safety**: AI answers (`ai_local`) are flagged as `needs_verification` and NEVER overwrite trusted PDF or manual answers.
- **Fair Dual Scoring**:
  - **Confirmed Score**: Evaluates only human-verified or PDF-verified questions.
  - **Overall Provisional Score**: Combined score incorporating AI provisional answers: `(confirmed_correct + ai_correct) / (confirmed_total + ai_total) * 100`.
  - Questions without any verified or provisional answer are strictly excluded from score denominators rather than unfairly counted as wrong.
- **Immutable Exam Snapshots**: Submitting an exam records permanent answer, source, and reliability snapshots in `quiz_session_answers`, isolating past exam grades from later question edits or background AI processing.
- **Multi-Format PDF Extraction**:
  - Pluggable answer-line parsing strategies supporting inline answers (`Answer: B — ...`), hyphen/period separators, and standalone answer keys.
  - Clean separation of inline explanations (`Explanation:`, `Solution:`, `Rationale:`, `Reason:`).
  - Blank-answer placeholder handling (`________`, `?`, `N/A`, `TBD`, `None`) preventing option contamination.
  - Recurring page header/footer furniture filtering across multi-page PDFs.
- **UI & Accessibility Polish**:
  - **5-State Question Navigator**: Clearly distinguishable answered, current (focused outline ring), flagged, answered+flagged, and unanswered states across both Light and Dark modes.
  - **Last Question Submit Exam**: `Next →` transitions to `Submit Exam` on the final exam question, opening the submission confirmation dialog without auto-submitting.
  - **Visual Comfort Theme**: Warm neutral Light Mode palette (`--bg-page: #f3f1ea`, `--bg-card: #faf9f5`, `--border: #dddcd3`, `--text-main: #263247`) paired with obsidian Dark Mode.

---

## Core Features

- **PDF Upload & Management**: Upload single-column, two-column, or section-based MCQ PDFs with SHA-256 duplicate detection and optional Tesseract OCR fallback.
- **Question Management**: View, inline-edit, categorize, and 1-click verify questions and AI answer candidates.
- **Learn Mode**: Immediate feedback with correct/incorrect indicators, correct answer display, and explanation badges (`[PDF]` / `[AI]`).
- **Exam Mode**: Timed examination environment with pre-submission answer concealment, 5-state navigator, Clear Response, submission summary, and PDF results export.
- **PDF-wise Learning Tools**: Wrong Answer Notebook (with targeted retry), Bookmarked Questions, Search & Filter, and Exam History.
- **PDF-wise & Global Analytics**: Section performance breakdowns, Weak Areas (`< 70%` accuracy), attempt histories, and overall score tracking.
- **Database Backup & Restore**: Built-in SQLite backup creation and verified atomic restore.

---

## Technology Stack

- **Backend**: Python 3.14, Flask 3.1+, SQLite (`PRAGMA foreign_keys = ON`), PyMuPDF 2.1+
- **Local AI**: Local Ollama runtime (`http://127.0.0.1:11434`, zero cloud dependencies)
- **Frontend**: Vanilla HTML5, CSS3, JavaScript (ES6+), Web App Manifest + Service Worker shell cache (`mcq-chef-shell-v13`)

---

## Installation & Setup

### 1. Prerequisites
- Python 3.11+ (Python 3.14 tested)
- (Optional, for AI features) [Ollama](https://ollama.com/) running locally

### 2. Environment Setup
```bash
git clone https://github.com/ashish-jonnada/MCQ-CHEF.git
cd MCQ-CHEF

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Local Ollama Model Setup (Optional for AI generation)
If you wish to enable local AI explanation and answer generation:
```bash
ollama pull gemma3:4b
```
To use the alternative model:
```bash
ollama pull qwen3.5:9b
export MCQ_CHEF_OLLAMA_MODEL="qwen3.5:9b"
```

---

## Running Locally

```bash
source .venv/bin/activate
python app.py
```
Open `http://127.0.0.1:5000` in your web browser.

---

## Data Privacy & Institutional Network Policy

- **100% Local-First**: All uploaded PDFs (`uploads/`), databases (`data/database.db`), backups (`data/backups/`), and local certificates (`certs/`) stay exclusively on your local machine and are excluded from Git.
- **Zero Cloud Leakage**: No telemetry, analytics trackers, or external paid LLM APIs are used.
- **Network Safety**: MCQ-CHEF operates strictly on localhost and local device interfaces. It never bypasses, evades, or modifies campus, hostel, or institutional Wi-Fi policies, firewalls, or proxies.

---

## Known Limitations

- **AI Explanation Accuracy**: Local LLM explanations may occasionally contain minor arithmetic or reasoning errors (e.g., Q4 parameter count calculation). All AI-generated outputs are clearly labeled with an `[AI]` badge and marked as `needs_verification` for manual review.
- **Mobile LAN / PWA QA**: PWA operation over mobile LAN/hotspot is deferred (Session 7.6) and pending physical device testing on local hotspots.

---

## Planned Future Milestones (v1.2+)

- **Phase 8 — Intelligent AI Processing Architecture (P0)**: Question-level scheduling, on-demand priority queue, fair background scheduling, and progressive AI processing.
- **Phase 9 — Adaptive Readiness & Learn Mode (P0)**: Adaptive readiness buffer, pending answer interaction, original question order preservation, and readiness filters.
- **Phase 10 — Learning Experience & Reliability (P1)**: Processing status & recovery UX, learning progress tracker, explanation feedback, and weak-question revision.
- **Phase 11**: Authentication and Multi-user profiles.
- **Phase 12**: Advanced Analytics and Personalized Revision.
