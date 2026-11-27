const TOOL_META = {
  wrong: {
    title: "Wrong Answer Notebook",
    desc: "PDFs with at least one Learn Mode wrong answer.",
    emptyTitle: "No wrong answers recorded yet",
    emptyDesc: "Answer questions incorrectly in Learn Mode to build your PDF-wise Wrong Answer Notebook.",
    countLabel: (n) => `${n} wrong answer${n === 1 ? "" : "s"}`,
  },
  bookmarks: {
    title: "Bookmarked Questions",
    desc: "PDFs with permanently bookmarked questions.",
    emptyTitle: "No bookmarked questions yet",
    emptyDesc: "Use the Bookmark button in Learn Mode or Search to save questions for review.",
    countLabel: (n) => `${n} bookmarked question${n === 1 ? "" : "s"}`,
  },
  search: {
    title: "Search & Filter",
    desc: "Select a PDF to search its questions, options, and sections.",
    emptyTitle: "No PDFs with questions yet",
    emptyDesc: "Upload an MCQ PDF from the Dashboard to search its questions.",
    countLabel: (n) => `${n} question${n === 1 ? "" : "s"}`,
  },
  exam_history: {
    title: "Exam History",
    desc: "PDFs with completed or expired Exam Mode attempts.",
    emptyTitle: "No completed exams yet",
    emptyDesc: "Complete an Exam Mode session to review its results here.",
    countLabel: (n) => `${n} exam attempt${n === 1 ? "" : "s"}`,
  },
};

const toolsState = {
  activeTool: "wrong",
  pdfByTool: {
    wrong: null,
    bookmarks: null,
    search: null,
    exam_history: null,
  },
  wrongAnswers: [],
  bookmarks: [],
};

const tEls = {
  learningToolsBtn: document.getElementById("learningToolsBtn"),
  learningToolsView: document.getElementById("learningToolsView"),
  toolsHomeView: document.getElementById("toolsHomeView"),
  toolsPdfSelectView: document.getElementById("toolsPdfSelectView"),
  toolsWorkspaceView: document.getElementById("toolsWorkspaceView"),
  toolsBackBtn: document.getElementById("toolsBackBtn"),
  toolsBackToToolsBtn: document.getElementById("toolsBackToToolsBtn"),
  toolsBackToPdfsBtn: document.getElementById("toolsBackToPdfsBtn"),
  toolsSelectedToolTitle: document.getElementById("toolsSelectedToolTitle"),
  toolsSelectedToolDesc: document.getElementById("toolsSelectedToolDesc"),
  toolsPdfCardsList: document.getElementById("toolsPdfCardsList"),
  toolsWorkspaceEyebrow: document.getElementById("toolsWorkspaceEyebrow"),
  toolsSelectedPdfTitle: document.getElementById("toolsSelectedPdfTitle"),
  toolSelectButtons: document.querySelectorAll("[data-select-tool]"),
  toolsWrongTab: document.getElementById("toolsWrongTab"),
  toolsBookmarksTab: document.getElementById("toolsBookmarksTab"),
  toolsSearchTab: document.getElementById("toolsSearchTab"),
  toolsExamHistoryTab: document.getElementById("toolsExamHistoryTab"),
  examHistoryList: document.getElementById("examHistoryList"),
  wrongCountLabel: document.getElementById("wrongCountLabel"),
  toolsRetryWrongBtn: document.getElementById("toolsRetryWrongBtn"),
  wrongNotebookList: document.getElementById("wrongNotebookList"),
  bookmarksCountLabel: document.getElementById("bookmarksCountLabel"),
  practiceBookmarksBtn: document.getElementById("practiceBookmarksBtn"),
  bookmarksList: document.getElementById("bookmarksList"),
  toolsSearchInput: document.getElementById("toolsSearchInput"),
  toolsFilterSelect: document.getElementById("toolsFilterSelect"),
  toolsSectionSelect: document.getElementById("toolsSectionSelect"),
  toolsSearchRunBtn: document.getElementById("toolsSearchRunBtn"),
  toolsSearchResults: document.getElementById("toolsSearchResults"),
};

async function openLearningTools(initialTool = null, initialPdfId = null) {
  if (typeof window.closeMobileMenu === "function") window.closeMobileMenu();
  if (typeof window.setActiveNav === "function") window.setActiveNav("tools");
  if (typeof window.stopQuizTimer === "function") window.stopQuizTimer();
  if (typeof window.clearActiveQuizPointer === "function") window.clearActiveQuizPointer();
  window.hideAllViews();
  tEls.learningToolsView.hidden = false;

  if (initialTool && TOOL_META[initialTool]) {
    if (initialPdfId) {
      const res = await fetch("/api/pdfs");
      if (res.ok) {
        const data = await res.json();
        const match = (data.pdfs || []).find((p) => String(p.id) === String(initialPdfId));
        if (match) {
          await openToolPdfContent(initialTool, { id: match.id, filename: match.original_filename });
          return;
        }
      }
    }
    await openToolPdfList(initialTool);
    return;
  }

  showToolsHome();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function showToolsHome() {
  tEls.toolsPdfSelectView.hidden = true;
  tEls.toolsWorkspaceView.hidden = true;
  tEls.toolsHomeView.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function groupByPdf(items, getPdfId, getFilename) {
  const map = new Map();
  items.forEach((item) => {
    const id = getPdfId(item);
    if (!map.has(id)) {
      map.set(id, { id, filename: getFilename(item), count: 0 });
    }
    map.get(id).count += 1;
  });
  return Array.from(map.values());
}

async function openToolPdfList(tool) {
  toolsState.activeTool = tool;
  const meta = TOOL_META[tool];
  tEls.toolsSelectedToolTitle.textContent = meta.title;
  tEls.toolsSelectedToolDesc.textContent = meta.desc;

  tEls.toolsHomeView.hidden = true;
  tEls.toolsWorkspaceView.hidden = true;
  tEls.toolsPdfSelectView.hidden = false;
  tEls.toolsPdfCardsList.innerHTML = "";

  let pdfItems = [];
  if (tool === "wrong") {
    const res = await fetch("/api/wrong-answers");
    if (res.ok) {
      const data = await res.json();
      pdfItems = groupByPdf(data.wrong_answers || [], (x) => x.pdf_id, (x) => x.pdf_filename);
    }
  } else if (tool === "bookmarks") {
    const res = await fetch("/api/bookmarks");
    if (res.ok) {
      const data = await res.json();
      pdfItems = groupByPdf(data.bookmarks || [], (x) => x.pdf_id, (x) => x.pdf_filename);
    }
  } else if (tool === "search") {
    const res = await fetch("/api/pdfs");
    if (res.ok) {
      const data = await res.json();
      pdfItems = (data.pdfs || [])
        .filter((p) => p.question_count > 0)
        .map((p) => ({ id: p.id, filename: p.original_filename, count: p.question_count }));
    }
  } else if (tool === "exam_history") {
    const res = await fetch("/api/exam-history");
    if (res.ok) {
      const data = await res.json();
      pdfItems = groupByPdf(data.history || [], (x) => x.pdf_id, (x) => x.pdf_filename);
    }
  }

  if (pdfItems.length === 0) {
    tEls.toolsPdfCardsList.innerHTML = `
      <div class="empty-state">
        <h3>${window.escapeHtml(meta.emptyTitle)}</h3>
        <p>${window.escapeHtml(meta.emptyDesc)}</p>
      </div>
    `;
    return;
  }

  pdfItems.forEach((pdf) => {
    const isLastSelected = toolsState.pdfByTool[tool] && toolsState.pdfByTool[tool].id === pdf.id;
    const card = document.createElement("article");
    card.className = "pdf-card";
    card.dataset.toolPdfId = String(pdf.id);
    card.innerHTML = `
      <div class="pdf-info">
        <div class="pdf-title-row">
          <h3 class="pdf-filename">${window.escapeHtml(pdf.filename)}</h3>
          <span class="status-badge status-badge--processed">${window.escapeHtml(meta.countLabel(pdf.count))}</span>
          ${isLastSelected ? `<span class="page-badge">Last Opened</span>` : ""}
        </div>
      </div>
      <div class="pdf-actions">
        <button type="button" class="btn btn-navy btn-sm" data-open-tool-pdf="${pdf.id}">
          Open ${window.escapeHtml(meta.title)}
        </button>
      </div>
    `;
    card.querySelector("[data-open-tool-pdf]").addEventListener("click", () => {
      openToolPdfContent(tool, pdf);
    });
    tEls.toolsPdfCardsList.appendChild(card);
  });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function openToolPdfContent(tool, pdf) {
  toolsState.activeTool = tool;
  toolsState.pdfByTool[tool] = { id: pdf.id, filename: pdf.filename };
  const meta = TOOL_META[tool];

  tEls.toolsWorkspaceEyebrow.textContent = meta.title;
  tEls.toolsSelectedPdfTitle.textContent = pdf.filename;

  tEls.toolsHomeView.hidden = true;
  tEls.toolsPdfSelectView.hidden = true;
  tEls.toolsWorkspaceView.hidden = false;

  tEls.toolsWrongTab.hidden = tool !== "wrong";
  tEls.toolsBookmarksTab.hidden = tool !== "bookmarks";
  tEls.toolsSearchTab.hidden = tool !== "search";
  tEls.toolsExamHistoryTab.hidden = tool !== "exam_history";

  if (tool === "wrong") {
    await loadWrongNotebook(pdf.id);
  } else if (tool === "bookmarks") {
    await loadBookmarks(pdf.id);
  } else if (tool === "search") {
    if (tEls.toolsSearchInput) tEls.toolsSearchInput.value = "";
    if (tEls.toolsFilterSelect) tEls.toolsFilterSelect.value = "all";
    await updateToolsSectionsForPdf(pdf.id);
    await runToolsSearch();
  } else if (tool === "exam_history") {
    await loadExamHistory(pdf.id);
  }
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function loadExamHistory(pdfId) {
  if (!tEls.examHistoryList) return;
  const res = await fetch(`/api/exam-history?pdf_id=${encodeURIComponent(pdfId)}`);
  if (!res.ok) return;
  const data = await res.json();
  const items = data.history || [];

  tEls.examHistoryList.innerHTML = "";
  if (items.length === 0) {
    tEls.examHistoryList.innerHTML = `
      <div class="empty-state">
        <h3>No completed exams for this PDF</h3>
        <p>Completed Exam Mode attempts will appear here with scores, time taken, and full answer review.</p>
      </div>
    `;
    return;
  }

  items.forEach((item) => {
    const mins = Math.floor((item.time_taken_seconds || 0) / 60);
    const secs = (item.time_taken_seconds || 0) % 60;
    const dateStr = item.completed_at ? new Date(item.completed_at).toLocaleString() : "";
    const sc = item.scoring || null;
    const confLabel = sc
      ? (sc.confirmed_score !== null ? `${sc.confirmed_score}% (${sc.confirmed_correct}/${sc.confirmed_total})` : "N/A")
      : `${Math.round(item.score_percentage)}%`;
    const provLabel = sc && sc.overall_provisional_score !== null
      ? `${sc.overall_provisional_score}% (${sc.provisional_correct}/${sc.provisional_total})`
      : "N/A";
    const card = document.createElement("article");
    card.className = "question-card";
    card.innerHTML = `
      <div class="question-card-top">
        <span class="question-num-badge">Exam #${item.id} (Confirmed: ${confLabel})</span>
        <div class="question-meta-right">
          <span class="page-badge">${window.escapeHtml(item.pdf_filename)}</span>
          <span class="status-badge ${item.status === "expired" ? "status-badge--needs_review" : "status-badge--processed"}">
            ${item.status === "expired" ? "Time Expired" : "Completed"}
          </span>
        </div>
      </div>
      <div class="pdf-meta">
        <span>Total: ${item.total_questions}</span>
        <span>Confirmed: ${confLabel}</span>
        <span>Overall (incl. AI): ${provLabel}</span>
        <span>Correct: ${item.score_correct}</span>
        <span>Wrong: ${item.score_wrong}</span>
        <span>Unanswered: ${item.score_unanswered}</span>
        <span>Time Taken: ${mins}m ${secs}s</span>
        <span>Date: ${window.escapeHtml(dateStr)}</span>
      </div>
      <div class="question-footer">
        <div class="question-footer-left"></div>
        <div class="question-footer-right">
          <button type="button" class="btn btn-navy btn-sm" data-exam-view>View Results</button>
        </div>
      </div>
    `;
    card.querySelector("[data-exam-view]").addEventListener("click", () => {
      if (typeof window.loadAndOpenSession === "function") {
        window.loadAndOpenSession(item.id);
      }
    });
    tEls.examHistoryList.appendChild(card);
  });
}

async function loadWrongNotebook(pdfId) {
  const res = await fetch(`/api/wrong-answers?pdf_id=${encodeURIComponent(pdfId)}`);
  if (!res.ok) return;
  const data = await res.json();
  toolsState.wrongAnswers = data.wrong_answers || [];
  if (tEls.wrongCountLabel) {
    tEls.wrongCountLabel.textContent = `${toolsState.wrongAnswers.length} wrong answer${toolsState.wrongAnswers.length === 1 ? "" : "s"}`;
  }
  renderWrongNotebook();
}

function renderWrongNotebook() {
  tEls.wrongNotebookList.innerHTML = "";
  const items = toolsState.wrongAnswers;
  tEls.toolsRetryWrongBtn.disabled = items.length === 0;

  if (items.length === 0) {
    tEls.wrongNotebookList.innerHTML = `
      <div class="empty-state">
        <h3>No wrong answers for this PDF</h3>
        <p>Questions answered incorrectly in Learn Mode will appear here automatically.</p>
      </div>
    `;
    return;
  }

  items.forEach((item) => {
    const card = document.createElement("article");
    card.className = "question-card";
    card.innerHTML = `
      <div class="question-card-top">
        <span class="question-num-badge">Q${window.escapeHtml(item.question_number)}</span>
        <div class="question-meta-right">
          <span class="page-badge">${window.escapeHtml(item.section_name || "General")}</span>
        </div>
      </div>
      <p class="question-text">${window.escapeHtml(item.question_text)}</p>
      <div class="question-footer">
        <div class="question-footer-left">
          <span class="feedback-badge feedback-badge--incorrect">Your Answer: ${window.escapeHtml(item.selected_option)}</span>
          <span class="feedback-badge feedback-badge--correct">Correct Answer: ${window.escapeHtml(item.correct_answer)}</span>
        </div>
        <div class="question-footer-right">
          <button type="button" class="btn btn-outline btn-sm" data-open-mgmt>Open Question</button>
        </div>
      </div>
    `;
    card.querySelector("[data-open-mgmt]").addEventListener("click", () => {
      window.openQuestionBank(item.pdf_id, item.question_id);
    });
    tEls.wrongNotebookList.appendChild(card);
  });
}

async function loadBookmarks(pdfId) {
  const res = await fetch(`/api/bookmarks?pdf_id=${encodeURIComponent(pdfId)}`);
  if (!res.ok) return;
  const data = await res.json();
  toolsState.bookmarks = data.bookmarks || [];
  tEls.bookmarksCountLabel.textContent = `${toolsState.bookmarks.length} bookmarked question${toolsState.bookmarks.length === 1 ? "" : "s"}`;
  tEls.practiceBookmarksBtn.disabled = toolsState.bookmarks.length === 0;
  renderBookmarks(pdfId);
}

function renderBookmarks(pdfId) {
  tEls.bookmarksList.innerHTML = "";
  if (toolsState.bookmarks.length === 0) {
    tEls.bookmarksList.innerHTML = `
      <div class="empty-state">
        <h3>No bookmarked questions for this PDF</h3>
        <p>Use the Bookmark button in Learn Mode or Search to save important questions.</p>
      </div>
    `;
    return;
  }

  toolsState.bookmarks.forEach((q) => {
    const card = document.createElement("article");
    card.className = "question-card";
    card.innerHTML = `
      <div class="question-card-top">
        <span class="question-num-badge">Q${window.escapeHtml(q.question_number)}</span>
        <div class="question-meta-right">
          <span class="page-badge">${window.escapeHtml(q.section_name || "General")}</span>
        </div>
      </div>
      <p class="question-text">${window.escapeHtml(q.question_text)}</p>
      <div class="question-footer">
        <div class="question-footer-left">
          <span class="answer-tag">Correct Answer: ${window.escapeHtml(q.correct_answer || "Not detected")}</span>
        </div>
        <div class="question-footer-right">
          <button type="button" class="btn btn-outline btn-sm" data-open-bm>Open Question</button>
          <button type="button" class="btn btn-outline btn-sm" data-remove-bm>Remove Bookmark</button>
        </div>
      </div>
    `;
    card.querySelector("[data-open-bm]").addEventListener("click", () => {
      window.openQuestionBank(q.pdf_id, q.id);
    });
    card.querySelector("[data-remove-bm]").addEventListener("click", async () => {
      const delRes = await fetch(`/api/bookmarks/${q.id}`, { method: "DELETE" });
      if (delRes.ok) loadBookmarks(pdfId);
    });
    tEls.bookmarksList.appendChild(card);
  });
}

async function updateToolsSectionsForPdf(pdfId) {
  tEls.toolsSectionSelect.innerHTML = `<option value="ALL">All Sections</option>`;
  if (!pdfId) return;
  const res = await fetch(`/api/pdfs/${pdfId}/questions`);
  if (!res.ok) return;
  const data = await res.json();
  (data.sections || []).forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.name;
    opt.textContent = `${s.name} (${s.count})`;
    tEls.toolsSectionSelect.appendChild(opt);
  });
}

async function runToolsSearch() {
  const pdf = toolsState.pdfByTool.search;
  if (!pdf) return;
  const params = new URLSearchParams();
  const q = tEls.toolsSearchInput.value.trim();
  const filter = tEls.toolsFilterSelect.value;
  const section = tEls.toolsSectionSelect.value;

  params.set("pdf_id", String(pdf.id));
  if (q) params.set("q", q);
  if (filter) params.set("filter", filter);
  if (section && section !== "ALL") params.set("section", section);

  const res = await fetch(`/api/questions/search?${params.toString()}`);
  if (!res.ok) return;
  const data = await res.json();
  renderSearchResults(data.questions || []);
}

function renderSearchResults(questions) {
  tEls.toolsSearchResults.innerHTML = "";
  if (questions.length === 0) {
    tEls.toolsSearchResults.innerHTML = `
      <div class="empty-state">
        <h3>No matching questions found</h3>
        <p>Try a different keyword or filter.</p>
      </div>
    `;
    return;
  }

  questions.forEach((q) => {
    const card = document.createElement("article");
    card.className = "question-card";
    card.innerHTML = `
      <div class="question-card-top">
        <span class="question-num-badge">Q${window.escapeHtml(q.question_number)}</span>
        <div class="question-meta-right">
          <span class="page-badge">${window.escapeHtml(q.section_name || "General")}</span>
          <button type="button" class="bookmark-btn ${q.is_bookmarked ? "is-bookmarked" : ""}" data-search-bm>
            ${q.is_bookmarked ? "★ Bookmarked" : "☆ Bookmark"}
          </button>
        </div>
      </div>
      <p class="question-text">${window.escapeHtml(q.question_text)}</p>
      <div class="question-footer">
        <div class="question-footer-left">
          <span class="status-badge ${q.verification_status === "needs_verification" ? "status-badge--needs_review" : "status-badge--processed"}">
            ${q.verification_status === "needs_verification" ? "Needs Verification" : "Verified"}
          </span>
        </div>
        <div class="question-footer-right">
          <button type="button" class="btn btn-outline btn-sm" data-search-open>Open in Management</button>
          <button type="button" class="btn btn-gold btn-sm" data-search-practice>Practice</button>
        </div>
      </div>
    `;
    card.querySelector("[data-search-open]").addEventListener("click", () => {
      window.openQuestionBank(q.pdf_id, q.id);
    });
    card.querySelector("[data-search-practice]").addEventListener("click", () => {
      window.startCustomLearnSession(q.pdf_id, [q.id]);
    });
    card.querySelector("[data-search-bm]").addEventListener("click", async () => {
      const nextState = !q.is_bookmarked;
      const res = await fetch(`/api/bookmarks/${q.id}`, { method: nextState ? "POST" : "DELETE" });
      if (res.ok) runToolsSearch();
    });
    tEls.toolsSearchResults.appendChild(card);
  });
}

// Event Listeners
if (tEls.learningToolsBtn) {
  tEls.learningToolsBtn.addEventListener("click", () => openLearningTools());
}
if (tEls.toolsBackBtn) {
  tEls.toolsBackBtn.addEventListener("click", () => window.showDashboard());
}
if (tEls.toolsBackToToolsBtn) {
  tEls.toolsBackToToolsBtn.addEventListener("click", showToolsHome);
}
if (tEls.toolsBackToPdfsBtn) {
  tEls.toolsBackToPdfsBtn.addEventListener("click", () => openToolPdfList(toolsState.activeTool));
}
tEls.toolSelectButtons.forEach((btn) => {
  btn.addEventListener("click", () => openToolPdfList(btn.dataset.selectTool));
});

if (tEls.toolsRetryWrongBtn) {
  tEls.toolsRetryWrongBtn.addEventListener("click", () => {
    const pdf = toolsState.pdfByTool.wrong;
    if (!pdf || toolsState.wrongAnswers.length === 0) return;
    const qIds = Array.from(new Set(toolsState.wrongAnswers.map((item) => item.question_id)));
    window.startCustomLearnSession(pdf.id, qIds);
  });
}
if (tEls.practiceBookmarksBtn) {
  tEls.practiceBookmarksBtn.addEventListener("click", () => {
    const pdf = toolsState.pdfByTool.bookmarks;
    if (!pdf || toolsState.bookmarks.length === 0) return;
    const qIds = toolsState.bookmarks.map((b) => b.id);
    window.startCustomLearnSession(pdf.id, qIds);
  });
}
if (tEls.toolsFilterSelect) tEls.toolsFilterSelect.addEventListener("change", runToolsSearch);
if (tEls.toolsSectionSelect) tEls.toolsSectionSelect.addEventListener("change", runToolsSearch);
if (tEls.toolsSearchRunBtn) tEls.toolsSearchRunBtn.addEventListener("click", runToolsSearch);
if (tEls.toolsSearchInput) {
  tEls.toolsSearchInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      runToolsSearch();
    }
  });
}

window.openLearningTools = openLearningTools;
