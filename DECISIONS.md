# MCQ-CHEF — Architectural & Security Decisions

1. **SQLite as Single Source of Truth**: All PDFs, questions, bookmarks, quiz sessions, and answers are stored in `data/database.db` with `PRAGMA foreign_keys = ON`. `sessionStorage` / URL `#session=<id>` holds only the active session ID pointer for refresh recovery.
2. **No Synthetic Question Generation**: `question_parser.py` extracts only existing questions/options/answers and flags incomplete items as `needs_verification` without guessing.
3. **Chapter Titles Excluded from Section Headings**: `SECTION_RE` excludes `Chapter` so chapter titles do not split initial `General` questions.
4. **Learn vs. Exam Isolation**: Learn Mode locks answers after immediate feedback and feeds the Wrong Answer Notebook. Exam Mode strips `correct_answer` from pre-submission API payloads, enforces server-side `expires_at`, allows Clear Response, and never mixes into Learn Mode history or Wrong Answer Notebook.
5. **Service Worker Security Boundary**: `static/sw.js` caches only static app shell assets (`mcq-chef-shell-v2`) and never caches `/api/*` routes.
6. **Private Key & Backup Isolation**: `certs/` (`ca.key`, `server.key`) and `data/backups/` live outside `static/` and are never served publicly; only the public `certs/mcq-chef-ca.crt` is downloadable via `/ca.crt`.
7. **Ponytail Development Rules**: Integrated in `AGENTS.md` to enforce minimal, non-duplicative diffs while preserving validation, security, and data safety.
