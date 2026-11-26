const aEls = {
  analyticsBtn: document.getElementById("analyticsBtn"),
  analyticsView: document.getElementById("analyticsView"),
  analyticsHomeView: document.getElementById("analyticsHomeView"),
  analyticsWorkspaceView: document.getElementById("analyticsWorkspaceView"),
  analyticsBackBtn: document.getElementById("analyticsBackBtn"),
  analyticsGlobalBtn: document.getElementById("analyticsGlobalBtn"),
  analyticsBackToPdfsBtn: document.getElementById("analyticsBackToPdfsBtn"),
  analyticsWorkspaceHomeBtn: document.getElementById("analyticsWorkspaceHomeBtn"),
  analyticsPdfGrid: document.getElementById("analyticsPdfGrid"),
  analyticsScopeEyebrow: document.getElementById("analyticsScopeEyebrow"),
  analyticsScopeTitle: document.getElementById("analyticsScopeTitle"),
  analyticsOverviewGrid: document.getElementById("analyticsOverviewGrid"),
  analyticsLearnSummary: document.getElementById("analyticsLearnSummary"),
  analyticsExamSummary: document.getElementById("analyticsExamSummary"),
  analyticsWeakList: document.getElementById("analyticsWeakList"),
  analyticsSectionList: document.getElementById("analyticsSectionList"),
  analyticsHistoryList: document.getElementById("analyticsHistoryList"),
  createBackupBtn: document.getElementById("createBackupBtn"),
  backupStatusToast: document.getElementById("backupStatusToast"),
  backupsList: document.getElementById("backupsList"),
};

const analyticsState = {
  currentPdf: null,
};

async function openAnalyticsView() {
  if (typeof window.closeMobileMenu === "function") window.closeMobileMenu();
  if (typeof window.setActiveNav === "function") window.setActiveNav("analytics");
  if (typeof window.stopQuizTimer === "function") window.stopQuizTimer();
  if (typeof window.clearActiveQuizPointer === "function") window.clearActiveQuizPointer();

  window.hideAllViews();
  aEls.analyticsView.hidden = false;
  if (aEls.backupStatusToast) aEls.backupStatusToast.hidden = true;

  await Promise.all([showAnalyticsHome(), loadBackupsList()]);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function showAnalyticsHome() {
  analyticsState.currentPdf = null;
  aEls.analyticsHomeView.hidden = false;
  aEls.analyticsWorkspaceView.hidden = true;
  await renderAnalyticsPdfCards();
}

async function renderAnalyticsPdfCards() {
  aEls.analyticsPdfGrid.innerHTML = `<div class="empty-state"><h3>Loading PDFs...</h3></div>`;
  const res = await fetch("/api/pdfs");
  if (!res.ok) {
    aEls.analyticsPdfGrid.innerHTML = `<div class="empty-state"><h3>Failed to load PDFs</h3></div>`;
    return;
  }
  const data = await res.json();
  const pdfs = data.pdfs || [];
  aEls.analyticsPdfGrid.innerHTML = "";

  if (pdfs.length === 0) {
    aEls.analyticsPdfGrid.innerHTML = `
      <div class="empty-state">
        <h3>No PDFs uploaded yet</h3>
        <p>Upload an MCQ PDF from the Dashboard to view PDF-wise analytics.</p>
      </div>
    `;
    return;
  }

  pdfs.forEach((pdf) => {
    const card = document.createElement("article");
    card.className = "pdf-card";
    const statusLabel = pdf.status === "processed" ? "Ready" : "Needs Review";
    const statusClass = pdf.status === "processed" ? "badge-processed" : "badge-review";
    card.innerHTML = `
      <div class="pdf-info">
        <div class="pdf-title-row">
          <h3 class="pdf-filename">${window.escapeHtml(pdf.original_filename)}</h3>
          <span class="status-badge ${statusClass}">${statusLabel}</span>
        </div>
        <div class="pdf-meta">
          <span>${pdf.question_count} Questions</span>
          <span>&middot;</span>
          <span>${pdf.section_count || 0} Sections</span>
        </div>
      </div>
      <div class="pdf-actions">
        <button type="button" class="btn btn-navy btn-sm" data-open-pdf-analytics>View Analytics</button>
      </div>
    `;
    card.querySelector("[data-open-pdf-analytics]").addEventListener("click", () => {
      openAnalyticsWorkspace(pdf);
    });
    aEls.analyticsPdfGrid.appendChild(card);
  });
}

async function openAnalyticsWorkspace(pdf = null) {
  analyticsState.currentPdf = pdf;
  aEls.analyticsHomeView.hidden = true;
  aEls.analyticsWorkspaceView.hidden = false;

  if (pdf) {
    aEls.analyticsScopeEyebrow.textContent = "PDF Analytics";
    aEls.analyticsScopeTitle.textContent = pdf.original_filename;
  } else {
    aEls.analyticsScopeEyebrow.textContent = "Global Analytics";
    aEls.analyticsScopeTitle.textContent = "All Uploaded PDFs";
  }

  await loadAnalyticsData(pdf ? pdf.id : null);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function loadAnalyticsData(pdfId = null) {
  const url = pdfId ? `/api/analytics?pdf_id=${encodeURIComponent(pdfId)}` : "/api/analytics";
  const res = await fetch(url);
  if (!res.ok) return;
  const data = await res.json();
  renderAnalytics(data, pdfId);
}

function renderAnalytics(data, pdfId = null) {
  const { overview, learn, exam, sections, weak_areas, recent_activity } = data;

  const pdfPill = pdfId
    ? ""
    : `<div class="metric-pill"><span class="metric-label">Total PDFs</span><strong>${overview.total_pdfs}</strong></div>`;

  aEls.analyticsOverviewGrid.innerHTML = `
    ${pdfPill}
    <div class="metric-pill"><span class="metric-label">Total Questions</span><strong>${overview.total_questions}</strong></div>
    <div class="metric-pill"><span class="metric-label">Attempted</span><strong>${overview.questions_attempted}</strong></div>
    <div class="metric-pill"><span class="metric-label">Correct</span><strong>${overview.correct}</strong></div>
    <div class="metric-pill"><span class="metric-label">Wrong</span><strong>${overview.wrong}</strong></div>
    <div class="metric-pill"><span class="metric-label">Accuracy</span><strong>${overview.accuracy}%</strong></div>
    <div class="metric-pill"><span class="metric-label">Learn Attempts</span><strong>${overview.learn_attempts}</strong></div>
    <div class="metric-pill"><span class="metric-label">Completed Exams</span><strong>${overview.completed_exams}</strong></div>
  `;

  aEls.analyticsLearnSummary.innerHTML = `
    <span>Attempts: ${learn.attempts}</span>
    <span>Practiced: ${learn.questions_attempted} (${learn.unique_questions_attempted} unique)</span>
    <span>Correct: ${learn.correct}</span>
    <span>Wrong: ${learn.wrong}</span>
    <span>Accuracy: ${learn.accuracy}%</span>
    <span>Bookmarks: ${overview.bookmarks_count}</span>
  `;

  const imp = exam.score_improvement !== null ? `${exam.score_improvement >= 0 ? "+" : ""}${exam.score_improvement}%` : "N/A";
  aEls.analyticsExamSummary.innerHTML = `
    <span>Completed: ${exam.completed_attempts}</span>
    <span>Best: ${exam.best_score}%</span>
    <span>Average: ${exam.average_score}%</span>
    <span>Latest: ${exam.latest_score}%</span>
    <span>Improvement: ${imp}</span>
    <span>Accuracy: ${exam.accuracy}%</span>
  `;

  aEls.analyticsWeakList.innerHTML = "";
  if (weak_areas.length === 0) {
    aEls.analyticsWeakList.innerHTML = `
      <div class="empty-state">
        <h3>No weak areas flagged</h3>
        <p>Sections with accuracy below 70% after attempted questions will appear here.</p>
      </div>
    `;
  } else {
    weak_areas.forEach((w) => {
      const card = document.createElement("article");
      card.className = "question-card question-card--flagged";
      card.innerHTML = `
        <div class="question-card-top">
          <span class="question-num-badge">${w.accuracy}% Accuracy</span>
          <span class="page-badge">${window.escapeHtml(w.pdf_filename)}</span>
        </div>
        <p class="question-text">${window.escapeHtml(w.section_name)}</p>
        <div class="question-footer">
          <div class="question-footer-left">
            <span class="answer-tag">Attempted: ${w.attempted} &middot; Correct: ${w.correct} &middot; Wrong: ${w.wrong}</span>
          </div>
          <div class="question-footer-right">
            <button type="button" class="btn btn-gold btn-sm" data-practice-weak>Practice Section</button>
          </div>
        </div>
      `;
      card.querySelector("[data-practice-weak]").addEventListener("click", () => {
        if (typeof window.startSectionLearnSession === "function") {
          window.startSectionLearnSession(w.pdf_id, w.section_name);
        }
      });
      aEls.analyticsWeakList.appendChild(card);
    });
  }

  aEls.analyticsSectionList.innerHTML = "";
  if (sections.length === 0) {
    aEls.analyticsSectionList.innerHTML = `<div class="empty-state"><h3>No section data</h3></div>`;
  } else {
    sections.forEach((s) => {
      const accText = s.accuracy !== null ? `${s.accuracy}%` : "Not attempted";
      const card = document.createElement("article");
      card.className = "question-card";
      card.innerHTML = `
        <div class="question-card-top">
          <span class="question-num-badge">${window.escapeHtml(s.section_name)}</span>
          <span class="page-badge">${window.escapeHtml(s.pdf_filename)}</span>
        </div>
        <div class="pdf-meta">
          <span>Total: ${s.total_questions}</span>
          <span>Attempted: ${s.attempted}</span>
          <span>Correct: ${s.correct}</span>
          <span>Wrong: ${s.wrong}</span>
          <span>Accuracy: ${accText}</span>
        </div>
      `;
      aEls.analyticsSectionList.appendChild(card);
    });
  }

  aEls.analyticsHistoryList.innerHTML = "";
  const history = recent_activity || [];
  if (history.length === 0) {
    aEls.analyticsHistoryList.innerHTML = `
      <div class="empty-state">
        <h3>No attempts yet</h3>
        <p>Start a Learn or Exam session to see attempt history here.</p>
      </div>
    `;
  } else {
    history.forEach((h) => {
      const card = document.createElement("article");
      card.className = "question-card";
      const modeLabel = h.mode === "exam" ? "Exam Mode" : "Learn Mode";
      const statusLabel = h.status.replace("_", " ");
      const dateStr = h.completed_at || h.started_at;
      const when = dateStr ? new Date(dateStr).toLocaleString() : "";
      const scoreText = h.status === "in_progress"
        ? "In progress"
        : `${h.score_correct}/${h.total_questions} (${h.score_percentage}%)`;
      card.innerHTML = `
        <div class="question-card-top">
          <span class="question-num-badge">${modeLabel} &middot; ${window.escapeHtml(statusLabel)}</span>
          <span class="page-badge">${window.escapeHtml(h.pdf_filename)}</span>
        </div>
        <div class="pdf-meta">
          <span>Session #${h.id}</span>
          <span>Questions: ${h.total_questions}</span>
          <span>Score: ${scoreText}</span>
          ${when ? `<span>${window.escapeHtml(when)}</span>` : ""}
        </div>
      `;
      aEls.analyticsHistoryList.appendChild(card);
    });
  }
}

function showBackupToast(msg, isError = false) {
  if (!aEls.backupStatusToast) return;
  aEls.backupStatusToast.className = `status-toast ${isError ? "status-toast--error" : "status-toast--success"}`;
  aEls.backupStatusToast.textContent = msg;
  aEls.backupStatusToast.hidden = false;
}

async function loadBackupsList() {
  const res = await fetch("/api/admin/backups");
  if (!res.ok) return;
  const data = await res.json();
  const backups = data.backups || [];

  aEls.backupsList.innerHTML = "";
  if (backups.length === 0) {
    aEls.backupsList.innerHTML = `<p class="section-subtitle">No manual backups created yet.</p>`;
    return;
  }

  backups.forEach((b) => {
    const row = document.createElement("div");
    row.className = "resume-item";
    row.innerHTML = `
      <div class="resume-item-info">
        <strong>${window.escapeHtml(b.filename)}</strong>
        <span>${(b.size / 1024).toFixed(1)} KB &middot; Created ${new Date(b.created_at).toLocaleString()}</span>
      </div>
      <button type="button" class="btn btn-outline btn-sm" data-restore-file="${window.escapeHtml(b.filename)}">Restore</button>
    `;
    row.querySelector("[data-restore-file]").addEventListener("click", async () => {
      const ok = window.confirm(`Restore database from "${b.filename}"? A safety backup of the current database will be created first.`);
      if (!ok) return;
      const rRes = await fetch("/api/admin/backups/restore", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filename: b.filename }),
      });
      const rData = await rRes.json();
      if (!rRes.ok) {
        showBackupToast(rData.error || "Restore failed.", true);
        return;
      }
      showBackupToast(`Restored from ${rData.restored_from} (safety backup: ${rData.safety_backup}).`);
      await Promise.all([
        loadAnalyticsData(analyticsState.currentPdf ? analyticsState.currentPdf.id : null),
        loadBackupsList(),
      ]);
    });
    aEls.backupsList.appendChild(row);
  });
}

if (aEls.analyticsBtn) {
  aEls.analyticsBtn.addEventListener("click", openAnalyticsView);
}
if (aEls.analyticsBackBtn) {
  aEls.analyticsBackBtn.addEventListener("click", () => window.showDashboard());
}
if (aEls.analyticsGlobalBtn) {
  aEls.analyticsGlobalBtn.addEventListener("click", () => openAnalyticsWorkspace(null));
}
if (aEls.analyticsBackToPdfsBtn) {
  aEls.analyticsBackToPdfsBtn.addEventListener("click", showAnalyticsHome);
}
if (aEls.analyticsWorkspaceHomeBtn) {
  aEls.analyticsWorkspaceHomeBtn.addEventListener("click", showAnalyticsHome);
}
if (aEls.createBackupBtn) {
  aEls.createBackupBtn.addEventListener("click", async () => {
    aEls.createBackupBtn.disabled = true;
    try {
      const res = await fetch("/api/admin/backups", { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        showBackupToast(data.error || "Backup failed.", true);
        return;
      }
      showBackupToast(`Backup created & verified: ${data.backup.filename}`);
      await loadBackupsList();
    } finally {
      aEls.createBackupBtn.disabled = false;
    }
  });
}
