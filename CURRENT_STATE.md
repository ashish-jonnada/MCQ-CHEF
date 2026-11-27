# MCQ-CHEF — Current State

- **Last Completed Session**: `v1.0.0` Private Release (`944a39c` on `main`) & `v1.1` Planning Approved (2026-11-27)
- **Git Branch & Status**: `develop` (`3316e65` + pending v1.1 documentation updates); `main` at `944a39c` (`v1.0.0`).
- **Application Version**: v2.0-dev (V1.0 release track)
- **Database (`data/database.db`)**:
  - Tables: `pdfs`, `questions`, `quiz_sessions`, `quiz_session_answers`, `question_bookmarks`
  - Uploaded PDFs (3):
    1. `Visual_Computing_MCQs_Questions_Answers.pdf` (id=14, 152 questions, 0 flagged, `processed`)
    2. `TOC_MCQ_Practice.pdf` (id=15, 107 questions, 14 flagged, `needs_review`)
    3. `PDA_and_CFL_50_MCQ_Practice.pdf` (id=16, 55 questions, 55 flagged, `needs_review`)
  - Quiz sessions: 2 | Bookmarks: 0 (original user records preserved)
- **What Changed in Session 1**:
  - Added optional `?pdf_id=` filtering to `GET /api/bookmarks` and `GET /api/exam-history` in `app.py` (reusing existing `?pdf_id=` support on `GET /api/wrong-answers` and `GET /api/questions/search`).
  - Implemented 3-step Tool-first → PDF-wise → Questions navigation inside Learning Tools (`templates/index.html` and `static/js/tools.js`):
    - **Tools Home (`showToolsHome()`)**: 4 Learning Tools cards (`Wrong Answer Notebook`, `Bookmarked Questions`, `Search & Filter`, `Exam History`) in `#toolsHomeView`.
    - **Tool-specific PDF Selection (`openToolPdfList(tool)`)**: `#toolsPdfSelectView` displays only PDFs relevant to the selected tool with per-PDF counts (excluding PDFs with 0 wrong answers / 0 bookmarks / 0 exams; for Search & Filter, PDFs with `question_count > 0`).
    - **PDF-specific Tool Workspace (`openToolPdfContent(tool, pdf)`)**: `#toolsWorkspaceView` displays only the selected tool's content for that PDF, with `← Back to PDFs` and `← Back to Tools` navigation and independent per-tool PDF context (`toolsState.pdfByTool = { wrong: null, bookmarks: null, search: null, exam_history: null }`).
  - Removed the obsolete PDF-first landing page and global PDF dropdown; bumped Service Worker shell cache to `mcq-chef-shell-v5` (`tools.js?v=7`).
- **What Changed in Session 2**:
  - Updated `compute_analytics(conn, pdf_id=None)` in `services/admin.py` to scope `overview`, `learn`, `exam`, `sections`, `weak_areas`, and `recent_activity` strictly by `pdf_id` when provided, and added combined `questions_attempted`, `correct`, `wrong`, and `accuracy` to `overview`.
  - Restructured `#analyticsView` in `templates/index.html` and `static/js/analytics.js` into **Analytics Home** (`#analyticsHomeView` with uploaded PDF cards, `View Global Analytics` button, and Database Backup & Restore) and **Analytics Workspace** (`#analyticsWorkspaceView` with PDF-specific or Global metrics, Learn/Exam summaries, Weak Areas, Section-wise Performance, Attempt History, and `← Back to PDFs` / `Analytics Home` navigation).
  - Bumped Service Worker shell cache to `mcq-chef-shell-v6` (`analytics.js?v=2`).
- **Focused UI Polish (2026-11-26)**:
  - Replaced the Dashboard PDF card text `"Delete"` button in `static/js/app.js` with a compact trash/bin SVG icon (`aria-label="Delete PDF"`, `title="Delete PDF"`), preserving `#deleteModal` confirmation/cancellation and all PDF card actions (`Start Quiz`, `Manage Questions`, `View PDF`); confirmed no PDF Delete button exists in opened PDF views.
  - Bumped `app.js?v=13` in `templates/index.html` and `mcq-chef-shell-v7` in `static/sw.js`.
- **Known Open Items**:
  - Live Chrome UI click-through for Session 2 needs manual verification (browser subagent lacked active Chrome remote debugging `DevToolsActivePort`).
  - Direct PDF-card links to Learning Tools / Analytics on Dashboard are planned in Session 3.
- **Exact Next Task**: **v1.1 Session 4 Live Testing / Session 5** — Radio oval fix & icon-only theme toggle (`style.css?v=15`, `app.js?v=15`, `mcq-chef-shell-v11`) applied; awaiting user's manual approval before Session 5.
