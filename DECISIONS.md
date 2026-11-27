# MCQ-CHEF — Architectural & Security Decisions

1. **SQLite as Single Source of Truth**: All PDFs, questions, bookmarks, quiz sessions, and answers are stored in `data/database.db` with `PRAGMA foreign_keys = ON`. `sessionStorage` / URL `#session=<id>` holds only the active session ID pointer for refresh recovery.
2. **No Synthetic Question Generation**: `question_parser.py` extracts only existing questions/options/answers and flags incomplete items as `needs_verification` without guessing.
3. **Chapter Titles Excluded from Section Headings**: `SECTION_RE` excludes `Chapter` so chapter titles do not split initial `General` questions.
4. **Learn vs. Exam Isolation**: Learn Mode locks answers after immediate feedback and feeds the Wrong Answer Notebook. Exam Mode strips `correct_answer` from pre-submission API payloads, enforces server-side `expires_at`, allows Clear Response, and never mixes into Learn Mode history or Wrong Answer Notebook.
5. **Service Worker Security Boundary**: `static/sw.js` caches only static app shell assets (`mcq-chef-shell-v2`) and never caches `/api/*` routes.
6. **Private Key & Backup Isolation**: `certs/` (`ca.key`, `server.key`) and `data/backups/` live outside `static/` and are never served publicly; only the public `certs/mcq-chef-ca.crt` is downloadable via `/ca.crt`.
7. **Ponytail Development Rules**: Integrated in `AGENTS.md` to enforce minimal, non-duplicative diffs while preserving validation, security, and data safety.
8. **v1.1 Backward-Compatible Migrations**: All v1.1 schema additions (`answer_source`, `pdf_explanation`, `ai_explanation`, exam snapshot columns) use additive `ALTER TABLE` / `CREATE TABLE IF NOT EXISTS` guarded by `PRAGMA table_info` after a pre-migration backup.
9. **v1.1 Answer Coexistence & Explanations**: Manual and PDF-verified answers are never overwritten by AI; `pdf_explanation` and `ai_explanation` are stored independently.
10. **v1.1 Exam Snapshots & Fair Scoring**: `quiz_session_answers` snapshots expected answer, source, and reliability at submission time; unkeyed/uncertain questions use fair scoring rather than silently counting as wrong.
11. **v1.1 Local AI & Retry Policy**: Only **one** quantized local Ollama model runs sequentially at a time (`127.0.0.1:11434`, no paid/cloud APIs). Low-confidence answers get 1 retry with the same model before marking `needs_verification`; runtime/HTTP failures do not consume the low-confidence retry.
