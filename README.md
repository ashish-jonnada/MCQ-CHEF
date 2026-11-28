<p align="center">

  <img src="assets/MCQ-CHEF-BANNER.png" alt="MCQ-CHEF Banner" width="100%">

</p>

<p align="center">
  <strong>A privacy-focused, local-first MCQ learning and examination platform.</strong>
  <br>
  Turn your study PDFs into an organized learning experience.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-v1.1.0-16A34A?style=for-the-badge" alt="Version">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black" alt="JavaScript">
</p>

---

---

## 📖 About MCQ-CHEF

**MCQ-CHEF** is a local-first PDF-based MCQ learning and examination platform built to make studying, practicing, and evaluating knowledge easier.

Students often have their study materials scattered across multiple PDFs, making it difficult to organize questions, practice consistently, and evaluate their preparation.

MCQ-CHEF addresses this problem by bringing PDF-based question management, interactive learning, structured examinations, and performance tracking into one application.

With locally running AI models, MCQ-CHEF also provides intelligent question-processing and explanation capabilities without depending on paid AI APIs or cloud-based AI services.

## 🎯 Vision

> **Prepare Smarter. Practice Better. Understand Deeper.**

MCQ-CHEF aims to create a personal learning environment where students can move beyond simply reading questions and actively understand, practice, and evaluate their knowledge.

<h2>✨ Features & Capabilities</h2>

<table>
<tr>
<td width="50%" valign="top">

<h3>📄 PDF-Based Question Management</h3>

- PDF-based MCQ extraction and organization.
- Flexible PDF parsing.
- Question management with source provenance.
- Answer and explanation management.
- Support for optional OCR-based processing.

<h3>📚 Learn Mode</h3>

- Interactive question practice.
- Answer-focused learning experience.
- AI-powered explanations.
- Bookmark management.
- Wrong-answer management.
- Learning progress tracking.

<h3>📝 Exam Mode</h3>

- Structured examination sessions.
- Independent exam sessions.
- Immutable examination answer snapshots.
- Persistent examination records.
- Confirmed and provisional scoring.
- Exam history and result management.

</td>
<td width="50%" valign="top">

<h3>📊 Performance & Analytics</h3>

- Examination performance tracking.
- Score analysis.
- Learning progress monitoring.
- Historical examination records.
- Exportable performance information.

<h3>🤖 Local AI Integration</h3>

- Ollama-based local AI integration.
- Gemma 3:4B as the default configured model.
- Qwen3.5:9B alternative.
- Single-model execution.
- Memory-aware execution safeguards.
- Controlled retry mechanism.
- Persistent background AI worker.

<h3>💾 Data Reliability</h3>

- SQLite-based persistent storage.
- Database integrity verification.
- Backup and restore support.
- Foreign-key integrity checks.
- Reliable examination data persistence.

</td>
</tr>
</table>

---

## 🏗️ System Architecture

MCQ-CHEF follows a modular local-first architecture.

```mermaid
flowchart TD
    A["User Interface<br/>HTML • CSS • JavaScript"]

    B["Flask Application<br/>Python Backend"]

    C["Application Services"]

    D["PDF Processing Engine"]
    E["Question Management"]
    F["Learning & Exam Engine"]
    G["Performance Analytics"]

    H["SQLite Database"]
    I["Persistent AI Worker"]
    J["Ollama Runtime"]
    K["Local AI Models"]

    A --> B
    B --> C

    C --> D
    C --> E
    C --> F
    C --> G

    D --> H
    E --> H
    F --> H
    G --> H

    C --> I
    I --> J
    J --> K
```

_Conceptual component overview; exact internal module boundaries are implementation-dependent._

---

## ⚙️ Application Workflow

```mermaid
flowchart TD
    A["Import Study PDF"]
    B["PDF Processing"]
    C["Question Extraction"]
    D["Question Organization"]
    E["Personal Question Bank"]

    F["Learn Mode"]
    G["Exam Mode"]

    H["Learning & Answer Review"]
    I["Examination Submission"]
    J["Result & Scoring"]
    K["Performance Tracking"]

    A --> B --> C --> D --> E

    E --> F
    E --> G

    F --> H
    G --> I --> J --> K
```

## 📚 Learn Mode vs Exam Mode

| Capability           | Learn Mode          | Exam Mode            |
| -------------------- | ------------------- | -------------------- |
| Primary Purpose      | Practice & Learning | Knowledge Evaluation |
| Question Practice    | ✓                   | ✓                    |
| Learning Support     | ✓                   | Separate exam flow   |
| Answer Management    | ✓                   | ✓                    |
| Session Persistence  | ✓                   | ✓                    |
| Performance Tracking | ✓                   | ✓                    |

Both modes serve different learning requirements while sharing the application's question-management foundation.

---

## 🧮 Dual Scoring System

MCQ-CHEF uses two scoring classifications:

**1. Confirmed Score**

Represents the score calculated from questions whose answers have been confirmed and can be reliably evaluated.

**2. Provisional Score**

Represents a provisional evaluation that accounts for questions whose answer verification is not yet complete.

This distinction prevents unverified answers from being treated as confirmed results.

MCQ-CHEF also preserves examination answer snapshots through immutable records in `quiz_session_answers`, maintaining the integrity of submitted examination data.

---

## 🤖 Local AI Architecture

MCQ-CHEF integrates locally running AI through **Ollama**.

| Component             | Configuration                  |
| --------------------- | ------------------------------ |
| AI Runtime            | Ollama                         |
| Default Model         | Gemma 3:4B                     |
| Alternative Model     | Qwen3.5:9B                     |
| Execution             | Single-model execution         |
| Memory Management     | Memory-aware safeguards        |
| Retry Policy          | One retry using the same model |
| Background Processing | Persistent AI worker           |

### Why Local AI?

- No dependency on paid AI APIs.
- No mandatory cloud AI services.
- Local model execution.
- Better control over AI processing.
- Reduced external data dependency.

The AI worker maintains background processing and supports recovery of interrupted work.

---

## 🛠️ Technology Stack

| Category         | Technology              |
| ---------------- | ----------------------- |
| Backend          | Python                  |
| Web Framework    | Flask                   |
| Frontend         | HTML5, CSS3, JavaScript |
| Database         | SQLite                  |
| PDF Processing   | PyMuPDF                 |
| OCR              | Tesseract (Optional)    |
| Local AI Runtime | Ollama                  |
| AI Models        | Gemma 3:4B, Qwen3.5:9B  |
| Version Control  | Git & GitHub            |

---

## 🔐 Privacy & Security

Privacy and local data ownership are important design principles of MCQ-CHEF.

- Local-first application architecture.
- Locally managed SQLite database.
- Local AI model execution.
- No mandatory paid API integration.
- No mandatory cloud AI dependency.
- Controlled background AI execution.

Your learning environment is designed to operate without requiring an external AI service.

---

## 🧪 Testing & Quality Assurance

MCQ-CHEF development follows a structured testing and verification process.

| Testing Area          | Verified Work                           |
| --------------------- | --------------------------------------- |
| Core Regression       | Passed                                  |
| PDF Integration       | Passed                                  |
| Parser Fixtures       | 16 fixtures verified                    |
| Database Integrity    | Passed                                  |
| Backup & Restore      | Isolated verification passed            |
| Foreign-Key Integrity | 0 violations                            |
| AI Worker             | Persistent execution and recovery fixes |

The v1.1.0 release includes verified core application, parsing, database, and backup/restore improvements.

---

## 🚀 Getting Started

### Prerequisites

- Python
- Git
- Ollama
- A supported local AI model

### 1. Clone the Repository

```bash
git clone https://github.com/ashish-jonnada/MCQ-CHEF.git
cd MCQ-CHEF
```

### 2. Create a Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Ollama

Install and start [Ollama](https://ollama.com/).

**Default Model — Gemma 3:4B**

```bash
ollama pull gemma3:4b
```

**Alternative Model — Qwen3.5:9B**

```bash
ollama pull qwen3.5:9b
```

> **Note:** Gemma 3:4B is the default configured model. Qwen3.5:9B is an alternative for users who want to try another local model. Use the model configured in the application's AI settings.

### 5. Run MCQ-CHEF

```bash
python app.py
```

---

**Current Release: v1.1.0**

MCQ-CHEF v1.1.0 represents a major development milestone covering:

- Flexible PDF parsing improvements.
- Persistent AI worker improvements.
- Dual scoring implementation.
- Immutable examination snapshots.
- Core regression and integration testing.
- Database integrity verification.
- Isolated backup and restore validation.

Development and release management are maintained through Git with `main` and `develop` branches.

---

## 🛣️ Future Development

MCQ-CHEF is continuously evolving towards a more intelligent, adaptive, and personalized learning experience.

Future development is organized into incremental phases, focusing on improving question management, AI processing, examination workflows, and personalized learning.

### 🔹 v1.2.0 — Intelligent Learning & AI Improvements

Focus: Making question processing smarter and improving the overall learning experience.

- **Intelligent Question-Level Scheduling** — Improve how individual questions are selected and processed.
- **Priority-Based AI Processing** — Introduce fair scheduling and progressive AI processing.
- **Adaptive Learning Readiness** — Improve question readiness evaluation based on available answer information.
- **Pending Answer Management** — Better handling of questions awaiting AI-assisted answers in Learn Mode.
- **Question Order Preservation** — Maintain consistent question ordering across learning workflows.
- **Readiness-Based Filters** — Filter questions according to their answer and verification status.
- **Improved Recovery Experience** — Better recovery and handling of interrupted background AI jobs.
- **AI Processing Progress** — Provide clearer visibility into background processing progress.
- **Explanation Feedback** — Improve the handling and review of question explanations.
- **Weak Question Revision** — Strengthen revision workflows for difficult and incorrectly answered questions.

### 🔹 Future Phases — Advanced Platform Capabilities

Focus: Expanding MCQ-CHEF into a more personalized learning platform.

- **User Authentication** — Introduce secure user authentication.
- **Multi-User Support** — Support independent learning environments for multiple users.
- **Advanced Personalized Learning** — Develop more adaptive learning experiences based on individual learning progress.

### 🔹 v2.0.0 — AI Tutor

Focus: Moving beyond question practice towards intelligent learning assistance.

- AI Tutor experience.
- Context-aware question explanations.
- Personalized learning assistance.
- Intelligent guidance for understanding difficult concepts.

_All items above represent planned development directions and are not claims of currently implemented functionality._

---

## 🤝 Contributing

Contributions, suggestions, and improvements are welcome.

If you would like to contribute:

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Test your implementation.
5. Submit a Pull Request.

---

<div align="center">
  <p><strong>Prepare Smarter. Practice Better. Learn Better.</strong></p>
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=14&duration=3000&pause=1200&color=D6A43B&center=true&vCenter=true&width=450&height=30&lines=Made+with+%E2%9D%A4%EF%B8%8F;Built+for+better+learning" height="30" alt="Made with love">
  <p>⭐ If you find this project useful, consider giving it a Star!</p>
  <p><a href="https://github.com/ashish-jonnada/MCQ-CHEF">View Repository on GitHub</a></p>
</div>
