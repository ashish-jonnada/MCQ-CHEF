# MCQ-CHEF — Project Context

## Overview
**MCQ-CHEF** is a personal, local-first PDF-based MCQ practice and examination platform built with Python/Flask, SQLite, PyMuPDF, and Vanilla HTML/CSS/JS (PWA-enabled).

## Tech Stack
- **Backend**: Python 3.14 (`.venv`), Flask 3.1.3, SQLite (`data/database.db`), PyMuPDF 2.1 (PDF text extraction + PDF results export). Optional Tesseract OCR CLI fallback for scanned PDFs.
- **Frontend**: Vanilla HTML (`templates/index.html`), CSS (`static/css/style.css`), Vanilla JS (`app.js`, `quiz.js`, `tools.js`, `analytics.js`, `pwa.js`).
- **PWA**: `static/manifest.webmanifest`, `static/sw.js` (`mcq-chef-shell-v2`), `static/icons/icon-192.png`, `static/icons/icon-512.png`.

## Directory Structure
- `app.py` — Flask routes and API endpoints, bound to `0.0.0.0:5000` (with optional `certs/server.crt` & `certs/server.key` SSL context).
- `services/db.py` — SQLite connection helper, schema initialization, and PDF stats synchronization.
- `services/pdf_parser.py` — PyMuPDF single/two-column layout block ordering and optional Tesseract OCR fallback.
- `services/question_parser.py` — Dynamic MCQ, option A–D, section heading, and answer-key extraction.
- `services/admin.py` — Analytics aggregation, PyMuPDF results export, and SQLite backup/restore.
- `uploads/` — Original uploaded PDFs (UUID-prefixed filenames).
- `data/database.db` — SQLite database (`pdfs`, `questions`, `quiz_sessions`, `quiz_session_answers`, `question_bookmarks`).
- `data/backups/` — Private SQLite backup snapshots.
- `certs/` — Local Root CA (`mcq-chef-ca.crt`, `ca.key`) and SAN server TLS cert (`server.crt`, `server.key`).

## Core Restrictions
- Never generate synthetic MCQs or alter extracted correct answers.
- Never cache `/api/*` routes in the Service Worker or expose pre-submission Exam Mode `correct_answer` values.
- Never commit `data/`, `uploads/`, `certs/`, or `.venv/` to Git.
- Token-efficiency: read memory files at session start instead of re-auditing the whole codebase; modify only files in scope for the active session.
