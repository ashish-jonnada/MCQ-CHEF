# MCQ-CHEF — Roadmap

## Completed Foundation (Pre-Memory Sessions 1–6)
- **Foundation & Extraction**: Responsive Navy/Gold dashboard, multi-PDF upload with SHA-256 duplicate detection, single/two-column PyMuPDF extraction, verification flags, and SQLite storage.
- **Question Management**: Inline edit modal, verification status toggle, section rename/creation, and confirmed question deletion.
- **Quiz Persistence & Modes**: SQLite `quiz_sessions` & `quiz_session_answers`, auto-save with retry, Resume Quiz, one-question-at-a-time Learn Mode, and server-timed Exam Mode with 5-state navigator, Clear Response, and Exam History.
- **Learning Tools & Analytics**: Wrong Answer Notebook, Retry Wrong Answers, permanent Bookmarks, Search & Filter, Analytics & Weak Areas, PDF Results Export, and SQLite Backup/Restore.
- **Mobile & PWA**: Responsive breakpoints (`360px`–`1920px`), collapsible navigators, `manifest.webmanifest`, `sw.js` (`mcq-chef-shell-v2`), and local CA HTTPS setup.

## V1.0 Release Track (Current)
- **Session 0**: Project Memory & Ponytail Setup (Completed).
- **Session 1**: PDF-wise Learning Tools (Completed).
- **Session 2**: PDF-wise Analytics (Completed).
- **Session 3**: Dashboard Integration (Next — direct PDF-card links to PDF-scoped Learning Tools and Analytics).
- **Session 4**: V1.0 Testing & Private GitHub Release (Phase 4.1 Regression, Phase 4.2 PDF-wise Integration, Phase 4.3 DB Integrity & Backup, Phase 4.4 GitHub Prep, Phase 4.5 Tag `v1.0.0`).

## Future Milestones
- **V1.1**: Usability polish, Android LAN HTTPS verification, and extraction edge-case refinements.
- **V2.0**: Multi-user/auth support if ever deployed beyond personal LAN, advanced study scheduling, and richer analytics.
