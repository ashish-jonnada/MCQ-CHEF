# MCQ-CHEF

**MCQ-CHEF** is a local-first, PDF-based Multiple-Choice Question (MCQ) practice and examination web application (PWA-enabled) built with Flask, SQLite, and PyMuPDF.

## Features
- **PDF Upload & Extraction**: Upload single-column, two-column, or section-based MCQ PDFs with SHA-256 duplicate detection and optional Tesseract OCR fallback.
- **Question Management**: View, edit, verify, and organize extracted questions by section.
- **Learn Mode**: One-question-at-a-time practice with immediate feedback, auto-save, and session resume.
- **Exam Mode**: Server-timed exams with pre-submission answer protection, 5-state question navigator, Clear Response, and PDF results export.
- **PDF-wise Learning Tools**: Tool-first → PDF-wise navigation for Wrong Answer Notebook (with retry), Bookmarked Questions, Search & Filter, and Exam History.
- **PDF-wise & Global Analytics**: Per-PDF and global performance overview, Learn/Exam summaries, Weak Areas (`< 70%` accuracy), Section-wise Performance, and Attempt History.
- **Database Backup & Restore**: Built-in SQLite backup creation and verified restore.
- **Responsive Mobile UI & PWA**: Installable web app with offline app-shell caching (`sw.js`) and local HTTPS support.

## Technology Stack
- **Backend**: Python 3.14, Flask 3.1+, SQLite (`PRAGMA foreign_keys = ON`), PyMuPDF
- **Frontend**: Vanilla HTML, CSS, JavaScript, Service Worker + Web App Manifest

## Installation
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running Locally
```bash
source .venv/bin/activate
python app.py
```
Open `http://127.0.0.1:5000` in your browser (or `https://<LAN-IP>:5000` when local certificates are configured in `certs/`).

## Data Privacy & Local-First Architecture
All uploaded PDFs (`uploads/`), SQLite databases (`data/database.db`), backups (`data/backups/`), and local TLS certificates/keys (`certs/`) remain strictly on your local machine and are excluded from version control via `.gitignore`.
