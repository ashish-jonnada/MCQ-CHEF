const state = {
  pdfs: [],
  currentPreview: null,
  pendingDelete: null,
  editingQuestionId: null,
  selectedAnswersByPdf: {},
};

const els = {
  brandHome: document.getElementById("brandHome"),
  mobileMenuBtn: document.getElementById("mobileMenuBtn"),
  topbarActions: document.getElementById("topbarActions"),
  navDashboardBtn: document.getElementById("navDashboardBtn"),
  uploadTriggerBtn: document.getElementById("uploadTriggerBtn"),
  pdfFileInput: document.getElementById("pdfFileInput"),
  uploadDropzone: document.getElementById("uploadDropzone"),
  uploadStatusArea: document.getElementById("uploadStatusArea"),
  dashboardView: document.getElementById("dashboardView"),
  previewView: document.getElementById("previewView"),
  statTotalPdfs: document.getElementById("statTotalPdfs"),
  statTotalQuestions: document.getElementById("statTotalQuestions"),
  statVerifiedQuestions: document.getElementById("statVerifiedQuestions"),
  statNeedsReview: document.getElementById("statNeedsReview"),
  pdfListCountLabel: document.getElementById("pdfListCountLabel"),
  pdfSearchInput: document.getElementById("pdfSearchInput"),
  pdfSortSelect: document.getElementById("pdfSortSelect"),
  pdfListContainer: document.getElementById("pdfListContainer"),
  emptyState: document.getElementById("emptyState"),
  backToDashboardBtn: document.getElementById("backToDashboardBtn"),
  previewStartQuizBtn: document.getElementById("previewStartQuizBtn"),
  viewOriginalPdfLink: document.getElementById("viewOriginalPdfLink"),
  previewFilename: document.getElementById("previewFilename"),
  previewStatusBadge: document.getElementById("previewStatusBadge"),
  previewStatusMessage: document.getElementById("previewStatusMessage"),
  previewTotalQuestions: document.getElementById("previewTotalQuestions"),
  previewTotalSections: document.getElementById("previewTotalSections"),
  previewTotalPages: document.getElementById("previewTotalPages"),
  previewFlaggedCount: document.getElementById("previewFlaggedCount"),
  sectionFilter: document.getElementById("sectionFilter"),
  renameSectionBtn: document.getElementById("renameSectionBtn"),
  flaggedOnlyToggle: document.getElementById("flaggedOnlyToggle"),
  previewNotification: document.getElementById("previewNotification"),
  questionsContainer: document.getElementById("questionsContainer"),
  editQuestionModal: document.getElementById("editQuestionModal"),
  editQuestionForm: document.getElementById("editQuestionForm"),
  editQuestionText: document.getElementById("editQuestionText"),
  editOptionA: document.getElementById("editOptionA"),
  editOptionB: document.getElementById("editOptionB"),
  editOptionC: document.getElementById("editOptionC"),
  editOptionD: document.getElementById("editOptionD"),
  editCorrectAnswer: document.getElementById("editCorrectAnswer"),
  editSectionSelect: document.getElementById("editSectionSelect"),
  editNewSectionGroup: document.getElementById("editNewSectionGroup"),
  editNewSectionInput: document.getElementById("editNewSectionInput"),
  editFormError: document.getElementById("editFormError"),
  cancelEditBtn: document.getElementById("cancelEditBtn"),
  saveEditBtn: document.getElementById("saveEditBtn"),
  renameSectionModal: document.getElementById("renameSectionModal"),
  renameSectionForm: document.getElementById("renameSectionForm"),
  renameSectionInput: document.getElementById("renameSectionInput"),
  renameFormError: document.getElementById("renameFormError"),
  cancelRenameBtn: document.getElementById("cancelRenameBtn"),
  saveRenameBtn: document.getElementById("saveRenameBtn"),
  deleteModal: document.getElementById("deleteModal"),
  deleteModalTitle: document.getElementById("deleteModalTitle"),
  deleteModalDesc: document.getElementById("deleteModalDesc"),
  cancelDeleteBtn: document.getElementById("cancelDeleteBtn"),
  confirmDeleteBtn: document.getElementById("confirmDeleteBtn"),
};

function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = value ?? "";
  return div.innerHTML;
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let idx = 0;
  let num = bytes;
  while (num >= 1024 && idx < units.length - 1) {
    num /= 1024;
    idx += 1;
  }
  return `${num.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}

function formatDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function statusLabel(status) {
  const map = {
    processed: "Processed",
    needs_review: "Needs Review",
    ocr_required: "OCR Required",
    failed: "Failed",
  };
  return map[status] || status;
}

function hideAllViews() {
  els.dashboardView.hidden = true;
  els.previewView.hidden = true;
  const ids = ["quizSetupView", "practiceView", "examView", "resultsView", "learningToolsView", "analyticsView"];
  ids.forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.hidden = true;
  });
}

function closeMobileMenu() {
  if (els.topbarActions) els.topbarActions.classList.remove("is-open");
  if (els.mobileMenuBtn) els.mobileMenuBtn.setAttribute("aria-expanded", "false");
}

function setActiveNav(name) {
  const dashBtn = els.navDashboardBtn;
  const toolsBtn = document.getElementById("learningToolsBtn");
  const analyticsBtn = document.getElementById("analyticsBtn");
  if (dashBtn) dashBtn.classList.toggle("is-active", name === "dashboard");
  if (toolsBtn) toolsBtn.classList.toggle("is-active", name === "tools");
  if (analyticsBtn) analyticsBtn.classList.toggle("is-active", name === "analytics");
}

function showDashboard() {
  closeMobileMenu();
  setActiveNav("dashboard");
  if (typeof window.stopQuizTimer === "function") window.stopQuizTimer();
  if (typeof window.clearActiveQuizPointer === "function") window.clearActiveQuizPointer();
  hideAllViews();
  els.dashboardView.hidden = false;
  state.currentPreview = null;
  if (els.previewNotification) els.previewNotification.hidden = true;
  loadPdfs();
}

function showPreviewNotification(message, isError = false) {
  if (!els.previewNotification) return;
  if (!message) {
    els.previewNotification.hidden = true;
    return;
  }
  els.previewNotification.className = `status-toast ${isError ? "status-toast--error" : "status-toast--success"}`;
  els.previewNotification.textContent = message;
  els.previewNotification.hidden = false;
}

function syncPreviewHeaderAndFilter(pdfStats, sections, targetSection = null) {
  if (!state.currentPreview) return;
  const { pdf } = state.currentPreview;
  if (pdfStats) {
    Object.assign(pdf, pdfStats);
  }
  if (sections) {
    state.currentPreview.sections = sections;
  }

  const currentSections = state.currentPreview.sections || [];
  els.previewStatusBadge.textContent = statusLabel(pdf.status);
  els.previewStatusBadge.className = `status-badge status-badge--${pdf.status}`;
  els.previewStatusMessage.textContent = pdf.status_message || "";
  els.previewTotalQuestions.textContent = pdf.question_count;
  els.previewTotalSections.textContent = currentSections.length;
  els.previewFlaggedCount.textContent = pdf.needs_review_count;

  const previousSelection = targetSection !== null ? targetSection : els.sectionFilter.value;
  els.sectionFilter.innerHTML = `<option value="ALL">All Sections (${pdf.question_count})</option>`;
  let hasPrevious = false;
  currentSections.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.name;
    opt.textContent = `${s.name} (${s.count})`;
    if (s.name === previousSelection) hasPrevious = true;
    els.sectionFilter.appendChild(opt);
  });

  els.sectionFilter.value = hasPrevious ? previousSelection : "ALL";
  if (els.renameSectionBtn) {
    els.renameSectionBtn.hidden = els.sectionFilter.value === "ALL";
  }
}

function showUploadStatus(items) {
  els.uploadStatusArea.innerHTML = "";
  if (!items || items.length === 0) {
    els.uploadStatusArea.hidden = true;
    return;
  }

  els.uploadStatusArea.hidden = false;
  items.forEach((item) => {
    const toast = document.createElement("div");
    let variant = "status-toast--success";
    if (item.outcome === "error") variant = "status-toast--error";
    else if (item.outcome === "duplicate" || item.status === "needs_review" || item.status === "ocr_required") {
      variant = "status-toast--warn";
    }
    toast.className = `status-toast ${variant}`;
    toast.innerHTML = `
      <div>
        <strong>${escapeHtml(item.filename)}</strong>: ${escapeHtml(item.message)}
      </div>
      ${
        item.outcome === "duplicate" && item.pdf_id
          ? `<button type="button" class="btn btn-outline btn-sm" data-dup-open="${item.pdf_id}">Open Existing PDF</button>`
          : ""
      }
    `;
    const dupBtn = toast.querySelector("[data-dup-open]");
    if (dupBtn) {
      dupBtn.addEventListener("click", () => openQuestionBank(Number(dupBtn.dataset.dupOpen)));
    }
    els.uploadStatusArea.appendChild(toast);
  });
}

async function loadPdfs() {
  const res = await fetch("/api/pdfs");
  if (!res.ok) return;
  const data = await res.json();
  state.pdfs = data.pdfs || [];

  els.statTotalPdfs.textContent = data.stats.total_pdfs;
  els.statTotalQuestions.textContent = data.stats.total_questions;
  if (els.statVerifiedQuestions) {
    els.statVerifiedQuestions.textContent =
      data.stats.verified_questions ?? Math.max(0, data.stats.total_questions - data.stats.needs_review_total);
  }
  els.statNeedsReview.textContent = data.stats.needs_review_total;
  els.pdfListCountLabel.textContent = `${data.stats.total_pdfs} document${data.stats.total_pdfs === 1 ? "" : "s"}`;

  renderPdfList();
}

function renderPdfList() {
  els.pdfListContainer.innerHTML = "";

  if (state.pdfs.length === 0) {
    els.emptyState.hidden = false;
    return;
  }

  els.emptyState.hidden = true;

  const query = (els.pdfSearchInput ? els.pdfSearchInput.value : "").trim().toLowerCase();
  const sortMode = els.pdfSortSelect ? els.pdfSortSelect.value : "recent";

  let list = state.pdfs.filter((pdf) =>
    (pdf.original_filename || "").toLowerCase().includes(query)
  );

  if (sortMode === "alpha") {
    list.sort((a, b) => a.original_filename.localeCompare(b.original_filename));
  } else if (sortMode === "questions") {
    list.sort((a, b) => b.question_count - a.question_count || b.id - a.id);
  } else {
    list.sort((a, b) => b.id - a.id);
  }

  if (list.length === 0) {
    els.pdfListContainer.innerHTML = `
      <div class="empty-state">
        <h3>No matching PDFs</h3>
        <p>No uploaded PDFs match "${escapeHtml(query)}".</p>
      </div>
    `;
    return;
  }

  list.forEach((pdf) => {
    const card = document.createElement("article");
    card.className = "pdf-card";
    card.innerHTML = `
      <div class="pdf-info">
        <div class="pdf-title-row">
          <h3 class="pdf-filename">${escapeHtml(pdf.original_filename)}</h3>
          <span class="status-badge status-badge--${escapeHtml(pdf.status)}">
            ${escapeHtml(statusLabel(pdf.status))}
          </span>
          ${
            pdf.active_session_count > 0
              ? `<span class="status-badge status-badge--needs_review">Unfinished Quiz</span>`
              : ""
          }
        </div>
        <div class="pdf-meta">
          <span>${pdf.question_count} question${pdf.question_count === 1 ? "" : "s"}</span>
          <span>${pdf.section_count ?? 0} section${pdf.section_count === 1 ? "" : "s"}</span>
          <span>${pdf.page_count} page${pdf.page_count === 1 ? "" : "s"}</span>
          <span>${formatBytes(pdf.file_size)}</span>
          <span>Uploaded ${escapeHtml(formatDate(pdf.uploaded_at))}</span>
        </div>
        ${pdf.status_message ? `<p class="pdf-status-note">${escapeHtml(pdf.status_message)}</p>` : ""}
      </div>
      <div class="pdf-actions">
        <button type="button" class="btn btn-gold btn-sm" data-quiz-id="${pdf.id}" ${pdf.question_count === 0 ? "disabled" : ""}>
          Start Quiz
        </button>
        <button type="button" class="btn btn-navy btn-sm" data-open-id="${pdf.id}">
          Manage Questions
        </button>
        <a class="btn btn-outline btn-sm" href="/api/pdfs/${pdf.id}/file" target="_blank" rel="noopener noreferrer">
          View PDF
        </a>
        <button type="button" class="btn btn-outline btn-sm" style="padding: 6px 8px;" aria-label="Delete PDF" title="Delete PDF" data-delete-id="${pdf.id}" data-delete-name="${escapeHtml(pdf.original_filename)}">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <polyline points="3 6 5 6 21 6"></polyline>
            <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path>
            <path d="M10 11v6"></path>
            <path d="M14 11v6"></path>
            <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"></path>
          </svg>
        </button>
      </div>
    `;

    card.querySelector("[data-quiz-id]").addEventListener("click", () => {
      if (typeof window.openQuizSetup === "function") window.openQuizSetup(pdf.id);
    });
    card.querySelector("[data-open-id]").addEventListener("click", () => openQuestionBank(pdf.id));
    card.querySelector("[data-delete-id]").addEventListener("click", (e) => {
      const btn = e.currentTarget;
      openDeleteModal("pdf", Number(btn.dataset.deleteId), btn.dataset.deleteName);
    });

    els.pdfListContainer.appendChild(card);
  });
}

async function handleFilesUpload(fileList) {
  const files = Array.from(fileList || []);
  if (files.length === 0) return;

  showUploadStatus(
    files.map((f) => ({
      filename: f.name,
      outcome: "processing",
      message: "Uploading and extracting MCQs...",
    }))
  );

  const formData = new FormData();
  files.forEach((f) => formData.append("files", f));

  try {
    const res = await fetch("/api/pdfs/upload", {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) {
      showUploadStatus([{ filename: "Upload", outcome: "error", message: data.error || "Upload failed." }]);
      return;
    }

    showUploadStatus(data.results);
    await loadPdfs();

    // If a single PDF succeeded, open its extraction preview directly
    if (data.results.length === 1 && data.results[0].outcome === "success") {
      await openQuestionBank(data.results[0].pdf_id);
    }
  } catch (err) {
    showUploadStatus([{ filename: "Upload", outcome: "error", message: "Network error during upload." }]);
  } finally {
    els.pdfFileInput.value = "";
  }
}

async function openQuestionBank(pdfId, highlightQuestionId = null) {
  try {
    const res = await fetch(`/api/pdfs/${pdfId}/questions`);
    if (!res.ok) {
      showUploadStatus([{ filename: "Preview", outcome: "error", message: "Failed to load extracted questions." }]);
      return;
    }
    const data = await res.json();
    state.currentPreview = data;

    const { pdf, sections } = data;
    els.previewFilename.textContent = pdf.original_filename;
    els.previewTotalPages.textContent = pdf.page_count;
    els.viewOriginalPdfLink.href = `/api/pdfs/${pdf.id}/file`;

    syncPreviewHeaderAndFilter(pdf, sections, "ALL");
    if (els.previewNotification) els.previewNotification.hidden = true;
    if (els.flaggedOnlyToggle) els.flaggedOnlyToggle.checked = false;
    renderQuestions();

    hideAllViews();
    els.previewView.hidden = false;
    if (highlightQuestionId) {
      const target = document.querySelector(`[data-mgmt-qid="${highlightQuestionId}"]`);
      if (target) {
        target.classList.add("question-card--highlight");
        target.scrollIntoView({ behavior: "smooth", block: "center" });
        return;
      }
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (err) {
    showUploadStatus([{ filename: "Preview", outcome: "error", message: "Error opening question bank." }]);
  }
}

function populateQuestionCard(card, q) {
  const isFlagged = q.verification_status === "needs_verification";
  const opts = [
    { letter: "A", text: q.option_a },
    { letter: "B", text: q.option_b },
    { letter: "C", text: q.option_c },
    { letter: "D", text: q.option_d },
  ];

  card.className = `question-card ${isFlagged ? "question-card--flagged" : ""}`;
  card.dataset.mgmtQid = String(q.id);
  card.innerHTML = `
    <div class="question-card-top">
      <span class="question-num-badge">Q${escapeHtml(q.question_number)}</span>
      <div class="question-meta-right">
        <span class="page-badge">Page ${q.source_page}</span>
        <span class="status-badge ${isFlagged ? "status-badge--needs_review" : "status-badge--processed"}">
          ${isFlagged ? "Needs Verification" : "Verified"}
        </span>
      </div>
    </div>
    <p class="question-text">${escapeHtml(q.question_text)}</p>
    <div class="options-grid">
      ${opts
        .map((o) => {
          const isMissing = !o.text;
          const isCorrect = q.correct_answer === o.letter;
          let cls = "mgmt-option-item";
          if (isMissing) cls += " option-item--missing";
          else if (isCorrect) cls += " mgmt-option-item--answer";
          return `
            <div class="${cls}">
              <span class="option-letter">${o.letter})</span>
              <span>${isMissing ? "[Missing option]" : escapeHtml(o.text)}</span>
            </div>
          `;
        })
        .join("")}
    </div>
    <div class="question-footer">
      <div class="question-footer-left">
        <span class="answer-tag">
          Correct Answer: ${q.correct_answer ? escapeHtml(q.correct_answer) : "Not detected"}
        </span>
        ${
          isFlagged && q.verification_reason
            ? `<span class="verification-note">${escapeHtml(q.verification_reason)}</span>`
            : ""
        }
      </div>
      <div class="question-footer-right">
        <button type="button" class="btn btn-outline btn-sm" data-edit-question>Edit Question</button>
        <button type="button" class="btn btn-outline btn-sm" data-toggle-verify>
          ${isFlagged ? "Mark as Verified" : "Flag for Verification"}
        </button>
        <button type="button" class="btn btn-outline btn-sm" data-delete-question>Delete</button>
      </div>
    </div>
  `;

  card.querySelector("[data-edit-question]").addEventListener("click", () => openEditModal(q));
  card.querySelector("[data-toggle-verify]").addEventListener("click", () => toggleQuestionVerification(q));
  card.querySelector("[data-delete-question]").addEventListener("click", () => {
    openDeleteModal("question", q.id, `Q${q.question_number} (ID #${q.id})`);
  });
}

function renderQuestions() {
  if (!state.currentPreview) return;
  const { pdf, questions } = state.currentPreview;
  const selectedSection = els.sectionFilter.value;
  const flaggedOnly = els.flaggedOnlyToggle ? els.flaggedOnlyToggle.checked : false;

  const filtered = questions.filter((q) => {
    if (selectedSection !== "ALL" && q.section_name !== selectedSection) return false;
    if (flaggedOnly && q.verification_status !== "needs_verification") return false;
    return true;
  });

  els.questionsContainer.innerHTML = "";

  if (filtered.length === 0) {
    els.questionsContainer.innerHTML = `
      <div class="empty-state">
        <h3>No matching questions</h3>
        <p>${
          questions.length === 0
            ? "No structured MCQs were extracted from this PDF. Check the original PDF or OCR status."
            : "Try clearing the section or verification filter."
        }</p>
      </div>
    `;
    return;
  }

  // Group by section preserving extraction order
  const groups = new Map();
  filtered.forEach((q) => {
    const sec = q.section_name || "General";
    if (!groups.has(sec)) groups.set(sec, []);
    groups.get(sec).push(q);
  });

  groups.forEach((secQuestions, secName) => {
    const groupEl = document.createElement("div");
    groupEl.innerHTML = `<h3 class="section-group-title">${escapeHtml(secName)} (${secQuestions.length})</h3>`;

    secQuestions.forEach((q) => {
      const card = document.createElement("article");
      populateQuestionCard(card, q);
      groupEl.appendChild(card);
    });

    els.questionsContainer.appendChild(groupEl);
  });
}

function openEditModal(q) {
  state.editingQuestionId = q.id;
  els.editQuestionText.value = q.question_text || "";
  els.editOptionA.value = q.option_a || "";
  els.editOptionB.value = q.option_b || "";
  els.editOptionC.value = q.option_c || "";
  els.editOptionD.value = q.option_d || "";
  els.editCorrectAnswer.value = q.correct_answer || "";

  const sections = (state.currentPreview && state.currentPreview.sections) || [];
  const existingNames = new Set(sections.map((s) => s.name));
  if (q.section_name) existingNames.add(q.section_name);

  els.editSectionSelect.innerHTML = "";
  existingNames.forEach((name) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    els.editSectionSelect.appendChild(opt);
  });
  const newOpt = document.createElement("option");
  newOpt.value = "__NEW__";
  newOpt.textContent = "+ Create new section...";
  els.editSectionSelect.appendChild(newOpt);

  els.editSectionSelect.value = q.section_name || "General";
  els.editNewSectionGroup.hidden = true;
  els.editNewSectionInput.value = "";
  els.editFormError.hidden = true;
  els.editQuestionModal.hidden = false;
}

function closeEditModal() {
  state.editingQuestionId = null;
  els.editFormError.hidden = true;
  els.editQuestionModal.hidden = true;
}

async function saveQuestionEdits(e) {
  e.preventDefault();
  if (!state.editingQuestionId || !state.currentPreview) return;

  const question_text = els.editQuestionText.value.trim();
  const option_a = els.editOptionA.value.trim();
  const option_b = els.editOptionB.value.trim();
  const option_c = els.editOptionC.value.trim();
  const option_d = els.editOptionD.value.trim();
  const correct_answer = els.editCorrectAnswer.value.trim().toUpperCase();
  const section_name =
    els.editSectionSelect.value === "__NEW__"
      ? els.editNewSectionInput.value.trim()
      : els.editSectionSelect.value.trim();

  if (!question_text) {
    els.editFormError.textContent = "Question text cannot be empty.";
    els.editFormError.hidden = false;
    return;
  }
  if (!option_a || !option_b || !option_c || !option_d) {
    els.editFormError.textContent = "All four options (A, B, C, D) are required.";
    els.editFormError.hidden = false;
    return;
  }
  if (!["A", "B", "C", "D"].includes(correct_answer)) {
    els.editFormError.textContent = "Please select a valid correct answer (A, B, C, or D).";
    els.editFormError.hidden = false;
    return;
  }
  if (!section_name) {
    els.editFormError.textContent = "Please select or enter a section name.";
    els.editFormError.hidden = false;
    return;
  }

  els.saveEditBtn.disabled = true;
  try {
    const res = await fetch(`/api/questions/${state.editingQuestionId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question_text,
        option_a,
        option_b,
        option_c,
        option_d,
        correct_answer,
        section_name,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      els.editFormError.textContent = data.error || "Failed to save changes.";
      els.editFormError.hidden = false;
      return;
    }

    const idx = state.currentPreview.questions.findIndex((item) => item.id === data.question.id);
    if (idx !== -1) state.currentPreview.questions[idx] = data.question;
    syncPreviewHeaderAndFilter(data.pdf, data.sections);
    renderQuestions();
    closeEditModal();
    showPreviewNotification(`Saved changes to Q${data.question.question_number}.`);
  } catch (err) {
    els.editFormError.textContent = "Network error while saving changes.";
    els.editFormError.hidden = false;
  } finally {
    els.saveEditBtn.disabled = false;
  }
}

async function toggleQuestionVerification(q) {
  if (!state.currentPreview) return;
  const nextStatus = q.verification_status === "needs_verification" ? "verified" : "needs_verification";
  try {
    const res = await fetch(`/api/questions/${q.id}/verification`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ verification_status: nextStatus }),
    });
    const data = await res.json();
    if (!res.ok) {
      showPreviewNotification(data.error || "Failed to update verification status.", true);
      return;
    }
    const idx = state.currentPreview.questions.findIndex((item) => item.id === data.question.id);
    if (idx !== -1) state.currentPreview.questions[idx] = data.question;
    syncPreviewHeaderAndFilter(data.pdf, null);
    renderQuestions();
    showPreviewNotification(
      `Q${data.question.question_number} marked as ${nextStatus === "verified" ? "Verified" : "Needs Verification"}.`
    );
  } catch (err) {
    showPreviewNotification("Network error updating verification status.", true);
  }
}

function openRenameSectionModal() {
  const current = els.sectionFilter.value;
  if (!current || current === "ALL") return;
  els.renameSectionInput.value = current;
  els.renameFormError.hidden = true;
  els.renameSectionModal.hidden = false;
}

function closeRenameSectionModal() {
  els.renameFormError.hidden = true;
  els.renameSectionModal.hidden = true;
}

async function saveSectionRename(e) {
  e.preventDefault();
  if (!state.currentPreview) return;
  const old_name = els.sectionFilter.value;
  const new_name = els.renameSectionInput.value.trim();
  if (!new_name) {
    els.renameFormError.textContent = "Section name cannot be empty.";
    els.renameFormError.hidden = false;
    return;
  }
  if (new_name === old_name) {
    closeRenameSectionModal();
    return;
  }

  els.saveRenameBtn.disabled = true;
  try {
    const res = await fetch(`/api/pdfs/${state.currentPreview.pdf.id}/sections`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ old_name, new_name }),
    });
    const data = await res.json();
    if (!res.ok) {
      els.renameFormError.textContent = data.error || "Failed to rename section.";
      els.renameFormError.hidden = false;
      return;
    }

    state.currentPreview.questions.forEach((q) => {
      if (q.section_name === old_name) q.section_name = new_name;
    });
    syncPreviewHeaderAndFilter(null, data.sections, new_name);
    renderQuestions();
    closeRenameSectionModal();
    showPreviewNotification(`Renamed section to "${new_name}".`);
  } catch (err) {
    els.renameFormError.textContent = "Network error while renaming section.";
    els.renameFormError.hidden = false;
  } finally {
    els.saveRenameBtn.disabled = false;
  }
}

function openDeleteModal(type, id, label) {
  state.pendingDelete = { type, id, label };
  if (type === "question") {
    els.deleteModalTitle.textContent = "Delete Question?";
    els.deleteModalDesc.textContent = `Delete ${label} from this question bank? The original PDF will not be modified.`;
    els.confirmDeleteBtn.textContent = "Delete Question";
  } else {
    els.deleteModalTitle.textContent = "Delete PDF & Extracted Questions?";
    els.deleteModalDesc.textContent = `Delete "${label}" and all of its extracted questions? This cannot be undone.`;
    els.confirmDeleteBtn.textContent = "Delete PDF";
  }
  els.deleteModal.hidden = false;
}

function closeDeleteModal() {
  state.pendingDelete = null;
  els.deleteModal.hidden = true;
}

async function confirmDelete() {
  if (!state.pendingDelete) return;
  const { type, id, label } = state.pendingDelete;
  els.confirmDeleteBtn.disabled = true;

  try {
    if (type === "question") {
      const res = await fetch(`/api/questions/${id}`, { method: "DELETE" });
      const data = await res.json();
      if (res.ok) {
        state.currentPreview.questions = state.currentPreview.questions.filter((q) => q.id !== id);
        syncPreviewHeaderAndFilter(data.pdf, data.sections);
        renderQuestions();
        closeDeleteModal();
        showPreviewNotification(`Deleted ${label}.`);
      } else {
        showPreviewNotification(data.error || "Failed to delete question.", true);
      }
    } else {
      const res = await fetch(`/api/pdfs/${id}`, { method: "DELETE" });
      if (res.ok) {
        closeDeleteModal();
        await loadPdfs();
      }
    }
  } finally {
    els.confirmDeleteBtn.disabled = false;
  }
}

// Event Listeners
els.brandHome.addEventListener("click", showDashboard);
els.brandHome.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") showDashboard();
});
if (els.navDashboardBtn) {
  els.navDashboardBtn.addEventListener("click", showDashboard);
}
if (els.mobileMenuBtn && els.topbarActions) {
  els.mobileMenuBtn.addEventListener("click", () => {
    const isOpen = els.topbarActions.classList.toggle("is-open");
    els.mobileMenuBtn.setAttribute("aria-expanded", isOpen ? "true" : "false");
  });
}

els.uploadTriggerBtn.addEventListener("click", () => {
  closeMobileMenu();
  els.pdfFileInput.click();
});
els.uploadDropzone.addEventListener("click", () => els.pdfFileInput.click());
if (els.pdfSearchInput) {
  els.pdfSearchInput.addEventListener("input", renderPdfList);
}
if (els.pdfSortSelect) {
  els.pdfSortSelect.addEventListener("change", renderPdfList);
}
els.uploadDropzone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") els.pdfFileInput.click();
});

els.pdfFileInput.addEventListener("change", (e) => handleFilesUpload(e.target.files));

els.uploadDropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  els.uploadDropzone.classList.add("is-dragover");
});

els.uploadDropzone.addEventListener("dragleave", () => {
  els.uploadDropzone.classList.remove("is-dragover");
});

els.uploadDropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  els.uploadDropzone.classList.remove("is-dragover");
  handleFilesUpload(e.dataTransfer.files);
});

els.backToDashboardBtn.addEventListener("click", showDashboard);
if (els.previewStartQuizBtn) {
  els.previewStartQuizBtn.addEventListener("click", () => {
    if (state.currentPreview && typeof window.openQuizSetup === "function") {
      window.openQuizSetup(state.currentPreview.pdf.id);
    }
  });
}
els.sectionFilter.addEventListener("change", () => {
  if (els.renameSectionBtn) {
    els.renameSectionBtn.hidden = els.sectionFilter.value === "ALL";
  }
  renderQuestions();
});
if (els.flaggedOnlyToggle) {
  els.flaggedOnlyToggle.addEventListener("change", renderQuestions);
}
if (els.renameSectionBtn) {
  els.renameSectionBtn.addEventListener("click", openRenameSectionModal);
}

els.editSectionSelect.addEventListener("change", () => {
  els.editNewSectionGroup.hidden = els.editSectionSelect.value !== "__NEW__";
});
els.editQuestionForm.addEventListener("submit", saveQuestionEdits);
els.cancelEditBtn.addEventListener("click", closeEditModal);
els.editQuestionModal.addEventListener("click", (e) => {
  if (e.target === els.editQuestionModal) closeEditModal();
});

els.renameSectionForm.addEventListener("submit", saveSectionRename);
els.cancelRenameBtn.addEventListener("click", closeRenameSectionModal);
els.renameSectionModal.addEventListener("click", (e) => {
  if (e.target === els.renameSectionModal) closeRenameSectionModal();
});

els.cancelDeleteBtn.addEventListener("click", closeDeleteModal);
els.confirmDeleteBtn.addEventListener("click", confirmDelete);
els.deleteModal.addEventListener("click", (e) => {
  if (e.target === els.deleteModal) closeDeleteModal();
});

window.hideAllViews = hideAllViews;
window.showDashboard = showDashboard;
window.openQuestionBank = openQuestionBank;
window.loadPdfs = loadPdfs;
window.setActiveNav = setActiveNav;
window.closeMobileMenu = closeMobileMenu;
window.escapeHtml = escapeHtml;

// Initial load
loadPdfs();

// Theme toggle (Dark default, persisted in localStorage)
const THEME_STORAGE_KEY = "mcq-chef-theme";
function applyTheme(theme) {
  const active = theme === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", active);
  localStorage.setItem(THEME_STORAGE_KEY, active);
  const metaTheme = document.querySelector('meta[name="theme-color"]');
  if (metaTheme) metaTheme.setAttribute("content", active === "dark" ? "#111318" : "#0b1324");
  const btn = document.getElementById("themeToggleBtn");
  const icon = document.getElementById("themeToggleIcon");
  const tip = active === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode";
  if (btn) {
    btn.setAttribute("aria-label", tip);
    btn.setAttribute("title", tip);
  }
  if (icon) {
    icon.innerHTML = active === "dark"
      ? '<circle cx="12" cy="12" r="4"></circle><path d="M12 2v2"></path><path d="M12 20v2"></path><path d="m4.93 4.93 1.41 1.41"></path><path d="m17.66 17.66 1.41 1.41"></path><path d="M2 12h2"></path><path d="M20 12h2"></path><path d="m6.34 17.66-1.41 1.41"></path><path d="m19.07 4.93-1.41 1.41"></path>'
      : '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"></path>';
  }
}

(function initTheme() {
  const saved = localStorage.getItem(THEME_STORAGE_KEY) || "dark";
  applyTheme(saved);
  const btn = document.getElementById("themeToggleBtn");
  if (btn) {
    btn.addEventListener("click", () => {
      const curr = document.documentElement.getAttribute("data-theme") || "dark";
      applyTheme(curr === "dark" ? "light" : "dark");
    });
  }
})();
