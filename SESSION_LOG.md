# MCQ-CHEF — Session Log

## Pre-Memory Development (Completed)
- **Sessions 1–6**: Built Flask + SQLite + PyMuPDF foundation, Question Management, SQLite Session Management & Auto-save/Resume, Learn Mode & Learning Tools, Exam Mode & Security, Responsive Mobile UI & PWA (`mcq-chef-shell-v2`), Analytics, PDF Export, and SQLite Backup/Restore.
- **Local HTTPS Setup**: Generated `MCQ-CHEF Local CA` and SAN certificate (`10.172.184.82`, `127.0.0.1`, `localhost`) in `certs/`; verified locally via `openssl s_client`, `curl`, and headless Chrome. (Android LAN `ERR_CONNECTION_RESET` diagnosed as either `ufw`/Wi-Fi firewall or Werkzeug synchronous `wrap_socket` on `accept()`.)

## Session 0 — Project Memory & Ponytail Setup (2026-11-26)
- **Completed**:
  - Inspected project root and verified no prior `AGENTS.md` or memory files existed.
  - Retrieved official Ponytail `AGENTS.md` from `https://github.com/DietrichGebert/ponytail` and integrated it with MCQ-CHEF guardrails into `AGENTS.md`.
  - Created `PROJECT_CONTEXT.md`, `ROADMAP.md`, `DECISIONS.md`, `SESSION_LOG.md`, and `CURRENT_STATE.md`.
- **Files Created**: `AGENTS.md`, `PROJECT_CONTEXT.md`, `ROADMAP.md`, `DECISIONS.md`, `SESSION_LOG.md`, `CURRENT_STATE.md`.
- **Application Code Changes**: None.
- **Next Task**: Session 1 — PDF-wise Learning Tools (after user approval).

## Session 1 — PDF-wise Learning Tools (2026-11-26)
- **Completed**:
  - Added optional `?pdf_id=` filtering to `GET /api/bookmarks` and `GET /api/exam-history` (reusing existing `?pdf_id=` support on `GET /api/wrong-answers` and `GET /api/questions/search`).
  - Implemented 3-step Tool-first → PDF-wise → Questions navigation in `templates/index.html` and `static/js/tools.js`:
    - `showToolsHome()` renders the 4 Learning Tools cards (`#toolsHomeView`).
    - `openToolPdfList(tool)` renders `#toolsPdfSelectView` with only PDFs relevant to the selected tool and per-PDF counts via `groupByPdf()`.
    - `openToolPdfContent(tool, pdf)` opens `#toolsWorkspaceView` scoped to that tool and PDF, with `← Back to PDFs` / `← Back to Tools` navigation and independent `toolsState.pdfByTool` context.
  - Removed the obsolete PDF-first landing page and global PDF dropdown; bumped Service Worker shell cache to `mcq-chef-shell-v5` (`tools.js?v=7`).
- **Modified Files**: `app.py`, `templates/index.html`, `static/js/tools.js`, `static/sw.js`, `CURRENT_STATE.md`, `SESSION_LOG.md`, `ROADMAP.md`.
- **Database Changes**: None.
- **Tests Executed**: Headless Chrome CDP + live Flask against PDF `14` (`Visual_Computing_MCQs_Questions_Answers.pdf`), PDF `15` (`TOC_MCQ_Practice.pdf`), and PDF `16` (`PDA_and_CFL_50_MCQ_Practice.pdf`): PASS 1–7 verified 4-card Tools Home, Wrong Answer Notebook PDF filtering (14 & 15 only, excludes 16), `Back to PDFs` and `Back to Tools` navigation, Bookmarked Questions PDF filtering (14 & 15 only, excludes 16), Search & Filter across all 3 PDFs (scoped to 55 questions on PDF 16), Exam History per-PDF filtering, independent `toolsState.pdfByTool` context (`{'w': 14, 'b': 15, 's': 16, 'e': 14}`), and `0` JS runtime errors.
- **Next Task**: Session 2 — PDF-wise Analytics (awaiting user approval).

## Session 2 — PDF-wise Analytics (2026-11-26)
- **Completed**:
  - Scoped `compute_analytics(conn, pdf_id=None)` in `services/admin.py` so `overview` (`total_pdfs`, `total_questions`, `bookmarks_count`, `questions_attempted`, `correct`, `wrong`, `accuracy`), `learn`, `exam`, `sections`, `weak_areas`, and `recent_activity` isolate strictly by `pdf_id` when specified.
  - Restructured `#analyticsView` in `templates/index.html` and `static/js/analytics.js` into Analytics Home (`#analyticsHomeView` with `.pdf-card` grid, `View Global Analytics` button, and Backup & Restore) and Analytics Workspace (`#analyticsWorkspaceView` with all 10 required metrics, Attempt History, and `← Back to PDFs` / `Analytics Home` navigation).
  - Bumped `analytics.js?v=2` and `static/sw.js` (`mcq-chef-shell-v6`).
- **Modified Files**: `services/admin.py`, `templates/index.html`, `static/js/analytics.js`, `static/sw.js`, `CURRENT_STATE.md`, `SESSION_LOG.md`, `ROADMAP.md`.
- **Database Changes**: None.
- **Tests Executed**: Verified `GET /api/analytics` (Global: 3 PDFs, 314 Qs, 5 attempted, 1 correct, 4 wrong, 20.0% accuracy, 2 learn attempts, 1 completed exam) and `GET /api/analytics?pdf_id=14|15|16` via live Flask + `app.test_client()` confirming zero cross-PDF leakage (`152 + 107 + 55 = 314`, `3 + 0 + 2 = 5` attempted, `1 + 0 + 0 = 1` correct, `2 + 0 + 2 = 4` wrong), plus verified all 20 DOM IDs in `static/js/analytics.js` exist in `templates/index.html`.
- **Remaining Issues**: Browser subagent could not attach to Chrome (`DevToolsActivePort` missing); manual Chrome click-through recommended.
- **Next Task**: Session 3 — Dashboard Integration (awaiting user approval).

## Focused UI Polish — Dashboard PDF Delete Icon (2026-11-26)
- **Completed**:
  - Replaced the Dashboard PDF card `"Delete"` text button in `static/js/app.js` with a compact trash/bin SVG icon (`aria-label="Delete PDF"`, `title="Delete PDF"`), preserving `openDeleteModal("pdf", ...)` confirmation/cancellation and all existing actions (`Start Quiz`, `Manage Questions`, `View PDF`).
  - Confirmed opened PDF views (`#previewView`) have no PDF Delete button.
  - Bumped `app.js?v=13` in `templates/index.html` and `mcq-chef-shell-v7` in `static/sw.js`.
- **Modified Files**: `static/js/app.js`, `templates/index.html`, `static/sw.js`, `CURRENT_STATE.md`, `SESSION_LOG.md`.
- **Tests Executed**: `app.test_client()` verified `GET /` (`app.js?v=13`), `GET /static/js/app.js?v=13` (SVG icon + `openDeleteModal` + PDF action buttons), and `GET /sw.js` (`mcq-chef-shell-v7`).

## Session 4, Phase 4.1 — Core Regression Testing (2026-11-26)
- **Executed**: Ran 13-item core regression suite against an isolated temporary copy of `data/database.db` via `app.test_client()` (real DB untouched, temp dir cleaned up).
- **PASS**: Items 1–9, 12, 13 (PDF upload & extraction, Dashboard & PDF management, Question view/edit/verify, Learn Mode & autosave/resume, Wrong Answer Notebook & retry, Bookmarks & Practice Bookmarked, Search & filters, Exam Mode/timer/complete with pre-submit answer hidden, Exam Results/History & PDF export, Dashboard PDF delete icon & `DELETE /api/pdfs`, PWA assets `mcq-chef-shell-v7`).
- **PARTIAL / NOT TESTED**: Items 10–11 (`tools.js?v=7` and `/api/analytics?pdf_id` returned 200; live browser click-through not run).
- **FAIL**: None.
- **Next Task**: Session 4, Phase 4.2 (awaiting user approval).

## Session 4, Phase 4.2 — PDF-wise Integration Testing (2026-11-26)
- **Executed**: Ran PDF-wise integration tests against existing PDFs (`14`, `15`, `16`) in `data/database.db` (read-only, zero DB or code modifications).
- **PASS**:
  - **Test 1 (Learning Tools)**: Verified `?pdf_id=` isolation across `/api/wrong-answers` (`14: 2, 15: 0, 16: 0`), `/api/bookmarks` (`0` each), `/api/exam-history` (`16: 2, 14: 0, 15: 0`), `/api/questions/search` (`14: 152, 15: 107, 16: 55`), and `tools.js?v=7` (`showToolsHome`, `openToolPdfList`, `openToolPdfContent`, `toolsState.pdfByTool`).
  - **Test 2 & 3 (Analytics & Cross-PDF Isolation)**: Verified zero cross-PDF leakage in `sections`, `weak_areas`, and `recent_activity`; confirmed per-PDF totals reconcile with Global (`total_questions=314`, `questions_attempted=19`, `correct=1`, `wrong=18`, `learn_attempts=3`, `completed_exams=2`).
  - **Test 4 (Navigation Wiring)**: Verified `#learningToolsBtn`, `#analyticsBtn`, `showAnalyticsHome`, and `openAnalyticsWorkspace` in `/` and `analytics.js?v=2`.
- **NOT TESTED**: Live browser click-through of Learning Tools / Analytics / Back navigation (Chrome `DevToolsActivePort` not active).
- **FAIL**: None.
- **Next Task**: Session 4, Phase 4.4 (awaiting user approval).

## Session 4, Phase 4.4 — GitHub Private Repository Preparation (2026-11-26)
- **Executed**: Checked Git status/branch/remote, `.gitignore`, `README.md`, and `requirements.txt` (no files modified or staged).
- **Findings**:
  - **Git**: Not initialized (`not a git repository`); no branches or remotes configured.
  - **`.gitignore`**: Missing (must be created before `git init`/`git add` to exclude `data/`, `uploads/`, `certs/`, `.venv/`, `__pycache__/`, `*.db`, `*.pdf`, `*.key`, `*.crt`, `.env`).
  - **`README.md`**: Missing (optional/recommended for release readiness).
  - **`requirements.txt`**: Present (`Flask>=3.0.0`, `PyMuPDF>=1.24.0`).
- **Next Task**: Awaiting approval to create `.gitignore`, `README.md`, initialize private Git repo, and proceed to Phase 4.5.

## Session 4, Phase 4.4 Local Fixes — Git Init, .gitignore & README (2026-11-26)
- **Created**: `.gitignore` and `README.md`.
- **Executed**: Ran `git init` (local repo initialized, no files staged/committed, no remote configured).
- **Verified**: `git check-ignore -v` confirmed `data/database.db`, `uploads/`, `certs/`, `.venv/`, `__pycache__/`, and `.env` are excluded; `git status --short` confirmed only safe source/docs files are untracked and 0 files are staged.
- **Next Task**: Session 4, Phase 4.5 (awaiting user approval).

## Session 4, Phase 4.5 — Private GitHub Repository Setup (2026-11-26)
- **Completed**:
  - Verified `gh auth status` (`ashish-jonnada`).
  - Created private GitHub repository `https://github.com/ashish-jonnada/MCQ-CHEF` and verified `isPrivate: true`, `visibility: "PRIVATE"`.
  - Configured `origin` remote (`https://github.com/ashish-jonnada/MCQ-CHEF.git`) on branch `main`.
  - Verified `git status --short` shows zero staged or committed changes and all sensitive directories remain ignored.
- **Next Task**: Awaiting user approval to stage, commit, tag `v1.0.0`, and push to `origin/main`.

## Session 4, Phase 4.5 — Staging & Security Check (2026-11-26)
- **Executed**: Scanned all 26 candidate files for secrets/tokens/keys, staged only the 26 explicit safe files, and verified `git diff --cached --stat` and `git status --short`.
- **Next Task**: Awaiting user approval to commit, tag `v1.0.0`, and push to `origin/main`.

## Session 4, Phase 4.5 — Initial Commit & Develop Branch (2026-11-26)
- **Completed**:
  - Committed all 26 staged files on `main` with `chore(release): prepare MCQ-CHEF v1.0.0` (`944a39c8e212923b247eb9120ae2299d225f5ac7`).
  - Created and switched to `develop` branch pointing to `944a39c`.
- **Next Task**: Awaiting user approval before pushing `main`/`develop` or creating/pushing the `v1.0.0` tag.

## Session 4, Phase 4.3 — Database Integrity & Backup Verification (2026-11-26)
- **Executed**: Ran SQLite integrity, foreign-key, schema, backup creation, and isolated temporary restore verification (original DB untouched, temp dir cleaned up).
- **PASS**:
  - `PRAGMA integrity_check` (`ok`) and `PRAGMA foreign_key_check` (`ok`) on `data/database.db`.
  - Verified all 5 required tables (`pdfs`, `questions`, `quiz_sessions`, `quiz_session_answers`, `question_bookmarks`).
  - Created backup `mcq_chef_backup_20261126_170412.db` (`131072` bytes) via `services.admin.create_db_backup()`.
  - Restored backup into an isolated temp DB; verified `PRAGMA integrity_check` (`ok`), `PRAGMA foreign_key_check` (`ok`), and exact row-count match across all 5 tables (`pdfs: 3`, `questions: 314`, `quiz_sessions: 5`, `quiz_session_answers: 19`, `question_bookmarks: 0`).
- **NOT TESTED**: `POST /api/admin/backups/restore` UI button flow in a live browser.
- **FAIL**: None.
- **Next Task**: Session 4, Phase 4.4 (awaiting user approval).

## v1.1 Planning & Technical Validation (2026-11-27)
- **Completed**:
  - Validated SQLite schema, `_finalize_session_in_db()` scoring, hardware (`14 GiB` RAM, `RTX 3050 4 GiB` VRAM), sequential single-model Ollama feasibility, background queue design, and retry separation.
  - Integrated v1.1 Sessions 0–7 roadmap into `ROADMAP.md` and finalized architectural decisions into `DECISIONS.md`.
- **Next Task**: v1.1 Session 1 — Live QA and Regression Verification.

## v1.1 Session 1 — Live QA & Regression Verification (2026-11-27)
- **Executed**: Ran Phases 1.1–1.6 against an isolated temporary copy of `data/database.db` and temporary backup directory via `app.test_client()` (original DB and backups untouched).
- **PASS**:
  - **Phases 1.1 & 1.5 (Dashboard, PDF Management & Delete Isolation)**: `/` (200), `/api/pdfs` (2 PDFs), disposable PDF upload/questions/file/delete (`DELETE /api/pdfs/<id>` 200) without affecting existing PDFs; `app.js?v=13` delete modal & trash icon verified.
  - **Phase 1.2 (Learning Tools)**: `tools.js?v=7` (`showToolsHome`, `openToolPdfList`, `openToolPdfContent`, `toolsState`) and `?pdf_id=` filtering across `/api/wrong-answers`, `/api/bookmarks`, `/api/questions/search`, and `/api/exam-history`.
  - **Phase 1.3 (Analytics)**: `analytics.js?v=2` (`showAnalyticsHome`, `openAnalyticsWorkspace`), global & per-PDF `/api/analytics` reconciliation.
  - **Phase 1.4 (Backup & Restore)**: `GET /api/admin/backups`, `POST /api/admin/backups`, `POST /api/admin/backups/restore` on isolated temp DB, `PRAGMA integrity_check` (`ok`), `PRAGMA foreign_key_check` (`ok`).
  - **Phase 1.6 (PWA Assets & Certs)**: `/manifest.webmanifest` (200), `/sw.js` (200), `certs/server.crt` & `certs/server.key` present.
- **NOT TESTED**: Live desktop Chrome DOM click-through (no active `DevToolsActivePort`) and live Android PWA / LAN HTTPS device testing (no connected Android device).
- **FAIL**: None. No code fixes required.
- **Next Task**: v1.1 Session 2 — Database Migrations & Exam Snapshots (awaiting user approval).

## v1.1 Session 2 — Database Foundation & Migrations (2026-11-27)
- **Completed**:
  - Created pre-migration backup `data/backups/mcq_chef_backup_20261127_073513.db` (`131072` bytes, `integrity: ok`).
  - Added `schema_migrations` (version `1`), `question_answers`, `question_explanations`, `ai_jobs`, and `quiz_session_answers` snapshot columns (`expected_answer`, `answer_source`, `reliability_status`) in `services/db.py` (`init_db()`).
  - Validated idempotency, `PRAGMA integrity_check` (`ok`), `PRAGMA foreign_key_check` (`[]`), backward-compatible `app.test_client()` endpoints, and backup rollback on an isolated DB copy (`pdfs: 2`, `questions: 259`, `quiz_sessions: 3`, `quiz_session_answers: 3`, `question_bookmarks: 0`). Original `data/database.db` untouched.
- **Next Task**: v1.1 Session 3 — Fair Scoring & Answer Management (awaiting user approval).

## v1.1 Session 3 — Answer Management System (2026-11-27)
- **Completed**:
  - **Phase 3.1 & 3.3 (`services/db.py`)**: Added `resolve_question_answer()`, `record_answer_candidate()`, and `get_ai_eligible_questions()` with priority `manual` > `pdf_inline`/`pdf_key` > `ai_local` > `unknown`, deduplicated candidate storage, and `questions.correct_answer` sync.
  - **Phase 3.2 (`services/question_parser.py`)**: Enhanced `ANSWER_KEY_HEADER_RE` and `ANSWER_KEY_PAIR_RE`, added section-wise answer-key mapping (`section_answer_keys`), conflict/ambiguity detection (`Conflicting answer key entries`), and `answer_source` provenance.
  - **Phase 3.4 (`app.py`)**: Wired `record_answer_candidate()` into `upload_pdfs()` and `update_question()`.
- **Tests Executed**: 12-item test suite + existing PDF regression (`14`, `15`, `17`) passed on an isolated temp DB copy; original `data/database.db` untouched.
- **Next Task**: v1.1 Session 4 — Quiz Explanations & Feedback UI (awaiting user approval).

## v1.1 Session 3 Fix — Tabular Answer-Key Detection Regression (2026-11-27)
- **Root Cause**: `Multilayer Perceptron (MLP) MCQ Assessment.pdf` stores its two-column `Question` / `Correct Answer` table across Pages 3 and 4, which PyMuPDF extracts one cell per line (`1\nB`, `2\nC`, ..., `15\nB`). `ANSWER_KEY_PAIR_RE` only matched same-line pairs.
- **Fix (`services/question_parser.py`)**: Added `pending_key_num` state inside `in_answer_key` to pair standalone question numbers on one line with option letters `(A–D)` on the following line across page breaks, preserving section-wise mapping and conflict detection.
- **Verified**: All 15 MLP mappings (`1:B, 2:C, 3:B, 4:C, 5:C, 6:B, 7:B, 8:C, 9:A, 10:C, 11:B, 12:B, 13:B, 14:C, 15:B`) extracted with `answer_source="pdf_key"` and `verification_status="verified"`; duplicate prevention and existing PDFs regression passed.

## v1.1 Session 3 Fix — PDF Footer Leakage into Options (2026-11-27)
- **Root Cause**: `extract_questions_from_pages()` appended trailing page-footer lines (`Multilayer Perceptron (MLP) — MCQ Assessment` and `Page 1 of 4`) as continuation text to the last option (`Q4` option D became `293 Multilayer Perceptron (MLP) — MCQ Assessment Page 1 of 4`).
- **Fix (`services/question_parser.py`)**: Added `PAGE_NUM_LINE_RE` (`Page X of Y`) and `_detect_recurring_furniture(pages)` (lines `6 <= len <= 100` repeating verbatim across >= 2 pages, excluding questions/options/sections/answers) to filter recurring page furniture.
- **Verified**: `Q4` option D = `'293'`, all 15 MLP questions & answer-key mappings (`1:B ... 15:B`) exact, and existing PDFs regression passed on isolated temp DB.

## v1.1 Session 4 — Exam Integrity & Dual Scoring (2026-11-27)
- **Completed**:
  - **Phase 4.1 (`app.py`)**: `_finalize_session_in_db()` persists immutable `expected_answer`, `answer_source`, and `reliability_status` snapshots in `quiz_session_answers` (including unanswered questions); `_load_session_questions_and_answers()` reads closed-exam snapshots so later edits/AI changes never alter historical exam results.
  - **Phase 4.2 (`app.py`)**: `_compute_session_dual_scores()` computes Confirmed Score (`confirmed_correct / confirmed_total * 100`) and Overall Provisional Score (`(confirmed_correct + ai_correct) / (confirmed_total + ai_total) * 100`), excluding `unverified` from both denominators and returning `None` (`N/A` in UI) when denominator is 0.
  - **Phase 4.3 (`templates/index.html`, `static/js/quiz.js`, `static/js/tools.js`, `static/sw.js`)**: Updated Exam Results & History UI with Confirmed Score, Overall (incl. AI) Score, AI-Provisional/Unverified counts, reliability badges, and post-submit existing explanations; bumped `quiz.js?v=10`, `tools.js?v=8`, `mcq-chef-shell-v8`.
  - **Phase 4.4 (`services/admin.py`)**: Excluded unverified questions from `wrong` counts and added `confirmed_accuracy` & `provisional_accuracy` to `exam` analytics.
- **Tests Executed**: All 15 test cases passed on an isolated temp DB copy (original `data/database.db` untouched).
- **Next Task**: v1.1 Session 5 — PDF Extraction Improvements (awaiting user approval after live manual testing).

## v1.1 Session 4 UI Polish — Compact Results & Application Dark Mode (2026-11-27)
- **Completed**:
  - **Part A (Compact Exam Results UI in `templates/index.html`, `static/js/quiz.js`, `static/css/style.css`)**: Replaced the multi-pill results header with one `.results-score-hero` card (percentage, `correct / scored` fraction, progress bar, and conditional secondary note `#resultSecondaryScore` shown only when provisional differs or AI/unverified items exist), 3 compact metric pills (`Correct`, `Wrong`, `Unanswered`), and subtle `Time Taken` metadata.
  - **Part B (Application-wide Dark Mode)**: Added anti-flash `<head>` theme script (`dark` default via `localStorage['mcq-chef-theme']`), accessible `#themeToggleBtn` in `#topbarActions`, `applyTheme()` in `static/js/app.js`, and `[data-theme="dark"]` charcoal/obsidian (`#111318` / `#1a1d24`) theme rules in `static/css/style.css`.
  - Bumped `style.css?v=13`, `app.js?v=14`, `quiz.js?v=11`, and `mcq-chef-shell-v9` in `static/sw.js`.
- **Verified**: `app.test_client()` confirmed all updated HTML IDs, anti-flash script, CSS `[data-theme="dark"]` rules, JS handlers, and Service Worker cache version (`UI_AND_THEME_ASSETS_PASS`). Live browser visual inspection & toggle click-through `NOT TESTED`.

## v1.1 Session 4 Fix — Dark Mode Contrast & Option Surfaces (2026-11-27)
- **Root Cause**:
  1. Dashboard `.stat-value` and `.upload-zone-copy strong` used `color: var(--navy-900)` (`#111c36`), and `.upload-zone` had `#cbd5e1` dashed border.
  2. Exam Setup `.form-field label`, `.mode-option`, `.mode-option strong`, `.mode-option span`, `.toggle-check`, and plain `<select>` elements inside `.modal-form` were not covered by `[data-theme="dark"]` rules.
  3. Exam Screen `.quiz-progress-meta` used `color: var(--navy-900)`, `.progress-track` used `#e2e8f0`, `.option-item` used `background: #fafbfc` / `#f1f5f9` (we had previously styled `.option-btn` instead of `.option-item`), and `.option-item--selected` used `background: #eff6ff; color: var(--navy-900)`.
- **Fix (`static/css/style.css`, `templates/index.html`, `static/sw.js`)**: Added complete `[data-theme="dark"]` rules for all affected selectors, bumped `style.css?v=14`, and bumped `mcq-chef-shell-v10`.
- **Verified**: `app.test_client()` confirmed all selectors and `mcq-chef-shell-v10`; live browser visual inspection `NOT TESTED` (`DevToolsActivePort` not active).

## v1.1 Session 4 Polish — Radio Focus Oval & Icon-Only Theme Toggle (2026-11-27)
- **Radio Fix (`static/css/style.css`)**: Excluded `[type="radio"]` and `[type="checkbox"]` from `.form-field input` (`width: 100%; padding: 10px 12px;`) and `:focus` outline, and added explicit `18px x 18px` sizing + `:focus-visible` ring on `.mode-option input[type="radio"]`.
- **Icon-Only Theme Toggle (`templates/index.html`, `static/js/app.js`)**: Replaced visible `"Light Mode"` / `"Dark Mode"` text with `#themeToggleIcon` SVG (Sun in Dark Mode, Moon in Light Mode) and dynamic `aria-label` / `title` (`Switch to Light Mode` / `Switch to Dark Mode`).
- **Cache Versions**: Bumped `style.css?v=15`, `app.js?v=15`, and `mcq-chef-shell-v11` in `static/sw.js`.
- **Verified**: `app.test_client()` confirmed all updated HTML/CSS/JS/SW assets (`POLISH_ASSETS_PASS`); live browser visual check `NOT TESTED`.
