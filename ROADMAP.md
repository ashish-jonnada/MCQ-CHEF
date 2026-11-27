# MCQ-CHEF — Complete Project Roadmap & Journey

## 1. Project Vision & Objectives
**MCQ-CHEF** is a personal, local-first PDF-based Multiple-Choice Question (MCQ) practice and examination platform. Its goal is to turn any uploaded MCQ PDF into an organized, searchable, and verifiable question bank with realistic Learn and Exam workflows—while keeping all user PDFs, SQLite data, backups, and TLS certificates strictly on the user's local machine.

---

## 2. Architecture & Technology Stack
- **Backend**: Python 3.14 (`.venv`), Flask (`Flask>=3.0.0`), SQLite (`data/database.db` with `PRAGMA foreign_keys = ON`), PyMuPDF (`PyMuPDF>=1.24.0`) for PDF text extraction and PDF results export, plus optional Tesseract OCR CLI fallback for scanned PDFs.
- **Frontend**: Vanilla HTML (`templates/index.html`), CSS (`static/css/style.css`), and modular Vanilla JS (`app.js`, `quiz.js`, `tools.js`, `analytics.js`, `pwa.js`).
- **PWA & Local HTTPS**: `static/manifest.webmanifest`, `static/sw.js` (`mcq-chef-shell-v7`, never caching `/api/*` routes), and local Root CA + SAN TLS certificates in `certs/`.
- **Core Modules**:
  - `app.py` — Flask routes and REST API endpoints (`0.0.0.0:5000`).
  - `services/db.py` — SQLite connection helper, schema initialization, and PDF stats synchronization.
  - `services/pdf_parser.py` — Single/two-column layout block ordering and optional Tesseract OCR fallback.
  - `services/question_parser.py` — Dynamic MCQ, option A–D, section heading, and answer-key extraction (without synthetic question generation).
  - `services/admin.py` — Analytics aggregation (`compute_analytics`), PyMuPDF results export, and SQLite backup/restore.

---

## 3. Development Journey (Pre-Memory & Sessions 0–4)

### Pre-Memory Foundation (Sessions 1–6)
- **Foundation & Extraction**: Responsive Navy/Gold dashboard, multi-PDF upload with SHA-256 duplicate detection, single/two-column PyMuPDF extraction, verification flags, and SQLite storage.
- **Question Management**: Inline edit modal, verification status toggle, section rename/creation, and confirmed question deletion.
- **Quiz Persistence & Modes**: SQLite `quiz_sessions` & `quiz_session_answers`, auto-save with retry, Resume Quiz, one-question-at-a-time Learn Mode, and server-timed Exam Mode with 5-state navigator, Clear Response, and Exam History.
- **Learning Tools & Analytics**: Wrong Answer Notebook, Retry Wrong Answers, permanent Bookmarks, Search & Filter, Analytics & Weak Areas, PDF Results Export, and SQLite Backup/Restore.
- **Mobile & PWA**: Responsive breakpoints (`360px`–`1920px`), collapsible navigators, `manifest.webmanifest`, `sw.js`, and local CA HTTPS setup.

### Session 0 — Project Memory & Ponytail Setup (2026-11-26)
- Created `AGENTS.md` (integrating Ponytail minimal-code rules with MCQ-CHEF data-safety guardrails), `PROJECT_CONTEXT.md`, `ROADMAP.md`, `DECISIONS.md`, `SESSION_LOG.md`, and `CURRENT_STATE.md`.

### Session 1 — PDF-wise Learning Tools (2026-11-26, Completed)
- Added optional `?pdf_id=` filtering to `GET /api/bookmarks` and `GET /api/exam-history` in `app.py` (reusing `?pdf_id=` on `GET /api/wrong-answers` and `GET /api/questions/search`).
- Implemented **3-step Tool-first → PDF-wise → Questions** navigation in `templates/index.html` and `static/js/tools.js`:
  - `showToolsHome()`: 4 Learning Tools cards (`Wrong Answer Notebook`, `Bookmarked Questions`, `Search & Filter`, `Exam History`).
  - `openToolPdfList(tool)`: Lists only PDFs relevant to the selected tool with per-PDF counts.
  - `openToolPdfContent(tool, pdf)`: Opens PDF-scoped workspace with `← Back to PDFs` / `← Back to Tools` navigation and independent `toolsState.pdfByTool` context.

### Session 2 — PDF-wise Analytics (2026-11-26, Completed)
- Scoped `compute_analytics(conn, pdf_id=None)` in `services/admin.py` by `pdf_id` across `overview`, `learn`, `exam`, `sections`, `weak_areas`, and `recent_activity`, adding combined `questions_attempted`, `correct`, `wrong`, and `accuracy` to `overview`.
- Restructured `#analyticsView` (`templates/index.html`, `static/js/analytics.js`) into **Analytics Home** (`#analyticsHomeView` with PDF cards, `View Global Analytics` button, and Backup & Restore) and **Analytics Workspace** (`#analyticsWorkspaceView` with PDF-specific or Global metrics, Attempt History, and `← Back to PDFs` / `Analytics Home` navigation).

### Session 3 — Dashboard UI Cleanup & Integration (2026-11-26, Completed)
- Replaced the Dashboard PDF card `"Delete"` text button in `static/js/app.js` with a compact trash/bin SVG icon (`aria-label="Delete PDF"`, `title="Delete PDF"`), preserving `#deleteModal` confirmation/cancellation, existing PDF card actions (`Start Quiz`, `Manage Questions`, `View PDF`), and top navigation without adding duplicate Learning Tools or Analytics buttons.
- Bumped `app.js?v=13` in `templates/index.html` and Service Worker shell cache to `mcq-chef-shell-v7` in `static/sw.js`.
- **Verification**: Automated route and asset checks passed (`GET /`, `GET /static/js/app.js?v=13`, `GET /sw.js`); live browser click-through of delete confirmation/cancellation was `NOT TESTED`.

### Session 4 — V1.0 Testing & Private GitHub Release (2026-11-26, Completed)
- **Phase 4.1 (Core Regression)**: Passed 11 API/asset suites against an isolated temp copy of `data/database.db` (`app.test_client()`); live browser click-through for Learning Tools & Analytics marked `NOT TESTED`.
- **Phase 4.2 (PDF-wise Integration)**: Verified strict `?pdf_id=` isolation across Learning Tools APIs and exact reconciliation of per-PDF Analytics with Global totals (`314` questions, `19` attempted, `1` correct, `18` wrong, `3` learn attempts, `2` completed exams).
- **Phase 4.3 (DB Integrity & Backup)**: Verified `PRAGMA integrity_check` (`ok`), `PRAGMA foreign_key_check` (`ok`), all 5 required tables, backup creation (`mcq_chef_backup_20261126_170412.db`), and isolated restore row-count parity (`pdfs: 3`, `questions: 314`, `quiz_sessions: 5`, `quiz_session_answers: 19`, `question_bookmarks: 0`). Live browser `Restore` UI button marked `NOT TESTED`.
- **Phase 4.4 (GitHub Prep)**: Created `.gitignore` and `README.md`; initialized local Git repository and verified sensitive directories (`data/`, `uploads/`, `certs/`, `.venv/`, `__pycache__/`) are excluded.
- **Phase 4.5 (Private GitHub Release)**:
  - Created private GitHub repository: `https://github.com/ashish-jonnada/MCQ-CHEF` (`visibility: PRIVATE`, `isPrivate: true`).
  - Committed `v1.0.0` on `main`: `944a39c` (`chore(release): prepare MCQ-CHEF v1.0.0`, 26 files).
  - Created `develop` branch with doc update commit `0e03a86` (`docs: update MCQ-CHEF v1.0.0 release status`).
  - Created & pushed annotated tag `v1.0.0` → `944a39c` and published private GitHub Release `MCQ-CHEF v1.0.0`.

---

## 4. Current State (`v1.0.0`)
- **Active Release**: `v1.0.0` (Private GitHub Release on `main` at `944a39c`).
- **Active Development Branch**: `develop` (at `0e03a86` + local `ROADMAP.md` consolidation).
- **Local Database**: `data/database.db` preserved intact with 3 PDFs (`314` questions) and user session history.

---

## 5. Planned Future Milestones

### V1.1 (Approved — Sessions 0–7)
- **Session 0 — Technical Validation & Planning (Completed)**: Validated SQLite schema, exam snapshots, hardware (`14 GiB` RAM, `RTX 3050 4 GiB` VRAM), sequential single-model Ollama feasibility, and data-safety plan.
- **Session 1 — Live QA and Regression Verification (Next)**: Live browser/mobile QA for Dashboard delete modal, Learning Tools, Analytics, and Backup & Restore UI.
- **Session 2 — Database Migrations & Exam Snapshots (Completed)**: Implemented additive migrations (`schema_migrations` v1, `question_answers`, `question_explanations`, `ai_jobs`, and `quiz_session_answers` snapshot columns) in `services/db.py`; validated on isolated DB copy.
- **Session 3 — Fair Scoring & Answer Management (Completed)**: Implemented `question_answers` candidate tracking, deterministic `resolve_question_answer()` priority (`manual` > `pdf_*` > `ai_local`), full-PDF/section-wise/conflict-safe answer-key parsing, and `get_ai_eligible_questions()`.
- **Session 4 — Exam Integrity & Dual Scoring (Completed)**: Implemented immutable `quiz_session_answers` submission snapshots, Confirmed vs. Overall Provisional dual scoring, Results & Exam History UI badges/explanations, and Analytics compatibility.
- **Session 5 — PDF Extraction Improvements (Next)**: Cross-page question continuation, section heading refinements, and OCR tuning.
- **Session 6 — Local AI Background Worker (Ollama)**: Single-model sequential queue, adaptive batching, immediate per-question commits, restart recovery, and separate low-confidence vs. runtime retry logic.
- **Session 7 — V1.1 Integration Testing & Release**: Full regression, DB integrity check, and `v1.1.0` private release.

### V2.0 (Long-Term)
- Multi-user / authentication support (if ever deployed beyond personal LAN).
- Advanced study scheduling and spaced-repetition workflows.
- Richer longitudinal analytics.
