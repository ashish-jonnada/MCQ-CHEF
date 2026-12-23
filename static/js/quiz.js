const ACTIVE_SESSION_KEY = "mcq_chef_active_session_id";

const quizState = {
  sourceData: null,
  session: null,
  mode: "learn",
  questions: [],
  currentIndex: 0,
  answers: {},
  markedForReview: new Set(),
  timerSecondsLeft: 0,
  timerInterval: null,
  pendingSavePayload: null,
  isCompleting: false,
  allQuestions: [],
  readinessFilter: "all",
  readinessPollTimer: null,
  readinessPollInFlight: false,
  notifiedAiQuestionIds: new Set(),
  notifyHistory: [],
  toastTimer: null,
  toastQueue: [],
  toastVisible: false,
};

const qEls = {
  quizSetupView: document.getElementById("quizSetupView"),
  quizSetupBackBtn: document.getElementById("quizSetupBackBtn"),
  quizSetupFilename: document.getElementById("quizSetupFilename"),
  quizSetupForm: document.getElementById("quizSetupForm"),
  quizSectionSelect: document.getElementById("quizSectionSelect"),
  quizCountSelect: document.getElementById("quizCountSelect"),
  examTimerGroup: document.getElementById("examTimerGroup"),
  examTimerSelect: document.getElementById("examTimerSelect"),
  quizShuffleToggle: document.getElementById("quizShuffleToggle"),
  quizSetupError: document.getElementById("quizSetupError"),
  startQuizSessionBtn: document.getElementById("startQuizSessionBtn"),
  resumeSessionsPanel: document.getElementById("resumeSessionsPanel"),
  resumeSessionsList: document.getElementById("resumeSessionsList"),
  completedSessionsPanel: document.getElementById("completedSessionsPanel"),
  completedSessionsList: document.getElementById("completedSessionsList"),

  practiceView: document.getElementById("practiceView"),
  practiceFilename: document.getElementById("practiceFilename"),
  practiceSaveStatus: document.getElementById("practiceSaveStatus"),
  practiceQuestionCounter: document.getElementById("practiceQuestionCounter"),
  practiceAnsweredCounter: document.getElementById("practiceAnsweredCounter"),
  practiceProgressBar: document.getElementById("practiceProgressBar"),
  practiceQuestionCard: document.getElementById("practiceQuestionCard"),
  practicePrevBtn: document.getElementById("practicePrevBtn"),
  practiceFlagBtn: document.getElementById("practiceFlagBtn"),
  practiceNextUnansweredBtn: document.getElementById("practiceNextUnansweredBtn"),
  practiceNextBtn: document.getElementById("practiceNextBtn"),
  practiceNavigatorGrid: document.getElementById("practiceNavigatorGrid"),
  practiceNavToggleBtn: document.getElementById("practiceNavToggleBtn"),
  practiceNavigatorBody: document.getElementById("practiceNavigatorBody"),
  finishPracticeBtn: document.getElementById("finishPracticeBtn"),

  examView: document.getElementById("examView"),
  examFilename: document.getElementById("examFilename"),
  examSaveStatus: document.getElementById("examSaveStatus"),
  examTimerDisplay: document.getElementById("examTimerDisplay"),
  examQuestionCounter: document.getElementById("examQuestionCounter"),
  examStatusSummary: document.getElementById("examStatusSummary"),
  examProgressBar: document.getElementById("examProgressBar"),
  examQuestionCard: document.getElementById("examQuestionCard"),
  examPrevBtn: document.getElementById("examPrevBtn"),
  examMarkReviewBtn: document.getElementById("examMarkReviewBtn"),
  examClearBtn: document.getElementById("examClearBtn"),
  examNextBtn: document.getElementById("examNextBtn"),
  examNavigatorGrid: document.getElementById("examNavigatorGrid"),
  examNavToggleBtn: document.getElementById("examNavToggleBtn"),
  examNavigatorBody: document.getElementById("examNavigatorBody"),
  submitExamBtn: document.getElementById("submitExamBtn"),

  submitExamModal: document.getElementById("submitExamModal"),
  submitExamDesc: document.getElementById("submitExamDesc"),
  submitExamSummary: document.getElementById("submitExamSummary"),
  cancelSubmitExamBtn: document.getElementById("cancelSubmitExamBtn"),
  confirmSubmitExamBtn: document.getElementById("confirmSubmitExamBtn"),

  resultsView: document.getElementById("resultsView"),
  resultsDashboardBtn: document.getElementById("resultsDashboardBtn"),
  exportResultsPdfBtn: document.getElementById("exportResultsPdfBtn"),
  retryWrongBtn: document.getElementById("retryWrongBtn"),
  newQuizBtn: document.getElementById("newQuizBtn"),
  resultsModeLabel: document.getElementById("resultsModeLabel"),
  resultsFilename: document.getElementById("resultsFilename"),
  resultPercentage: document.getElementById("resultPercentage"),
  resultTotal: document.getElementById("resultTotal"),
  resultCorrect: document.getElementById("resultCorrect"),
  resultWrong: document.getElementById("resultWrong"),
  resultUnanswered: document.getElementById("resultUnanswered"),
  resultTimeTaken: document.getElementById("resultTimeTaken"),
  resultsReviewList: document.getElementById("resultsReviewList"),
};

function stopQuizTimer() {
  if (quizState.timerInterval) {
    clearInterval(quizState.timerInterval);
    quizState.timerInterval = null;
  }
}

function setActiveQuizPointer(sessionId) {
  sessionStorage.setItem(ACTIVE_SESSION_KEY, String(sessionId));
  window.history.replaceState(null, "", `#session=${sessionId}`);
}

function clearActiveQuizPointer() {
  sessionStorage.removeItem(ACTIVE_SESSION_KEY);
  if (window.location.hash.startsWith("#session=")) {
    window.history.replaceState(null, "", window.location.pathname);
  }
}

function setSaveIndicator(stateName) {
  const el = quizState.mode === "exam" ? qEls.examSaveStatus : qEls.practiceSaveStatus;
  if (!el) return;
  el.hidden = false;
  if (stateName === "saving") {
    el.className = "save-pill save-pill--saving";
    el.textContent = "Saving...";
  } else if (stateName === "saved") {
    el.className = "save-pill";
    el.textContent = "Saved";
  } else if (stateName === "error") {
    el.className = "save-pill save-pill--error";
    el.innerHTML = `Save Failed <button type="button" class="save-retry-btn" id="retrySaveBtn">Retry</button>`;
    const retryBtn = el.querySelector("#retrySaveBtn");
    if (retryBtn) {
      retryBtn.addEventListener("click", () => {
        if (quizState.pendingSavePayload) {
          persistAnswerPayload(quizState.pendingSavePayload);
        }
      });
    }
  }
}

async function persistAnswerPayload(payload) {
  if (!quizState.session) return;
  quizState.pendingSavePayload = payload;
  setSaveIndicator("saving");

  try {
    const res = await fetch(`/api/quiz-sessions/${quizState.session.id}/answer`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      setSaveIndicator("error");
      return;
    }
    const data = await res.json();
    quizState.session = data.session;
    quizState.pendingSavePayload = null;
    setSaveIndicator("saved");
  } catch (err) {
    setSaveIndicator("error");
  }
}

async function persistQuestionPosition(newIndex) {
  if (!quizState.session) return;
  try {
    await fetch(`/api/quiz-sessions/${quizState.session.id}/position`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current_question_index: newIndex }),
    });
  } catch (err) {
    // Non-fatal; position also saved on next answer
  }
}

function getSelectedQuizMode() {
  const checked = document.querySelector('input[name="quizMode"]:checked');
  return checked ? checked.value : "learn";
}

function updateQuestionCountOptions() {
  if (!quizState.sourceData) return;
  const sec = qEls.quizSectionSelect.value;
  const pool =
    sec === "ALL"
      ? quizState.sourceData.questions
      : quizState.sourceData.questions.filter((q) => q.section_name === sec);
  const maxCount = pool.length;

  qEls.quizCountSelect.innerHTML = `<option value="ALL">All questions (${maxCount})</option>`;
  [10, 20, 30, 45].forEach((n) => {
    if (n < maxCount) {
      const opt = document.createElement("option");
      opt.value = String(n);
      opt.textContent = `${n} questions`;
      qEls.quizCountSelect.appendChild(opt);
    }
  });
}

function formatDurationMMSS(secs) {
  const s = Math.max(0, secs);
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

function renderSessionPanels(sessionsData) {
  const inProgress = sessionsData.in_progress || [];
  const completed = sessionsData.completed || [];

  qEls.resumeSessionsList.innerHTML = "";
  if (inProgress.length > 0) {
    qEls.resumeSessionsPanel.hidden = false;
    inProgress.forEach((s) => {
      const modeTitle = s.mode === "exam" ? "Exam Mode" : "Learn Mode";
      const timerNote = s.mode === "exam" ? ` · Remaining: ${formatDurationMMSS(s.remaining_seconds)}` : "";
      const row = document.createElement("div");
      row.className = "resume-item";
      row.innerHTML = `
        <div class="resume-item-info">
          <strong>${modeTitle} (Session #${s.id})</strong>
          <span>Progress: ${s.current_question_index + 1} / ${s.total_questions} · Answered: ${s.answered_count} · Unanswered: ${s.unanswered_count}${timerNote}</span>
        </div>
        <button type="button" class="btn btn-gold btn-sm" data-resume-id="${s.id}">Resume Quiz</button>
      `;
      row.querySelector("[data-resume-id]").addEventListener("click", () => loadAndOpenSession(s.id));
      qEls.resumeSessionsList.appendChild(row);
    });
  } else {
    qEls.resumeSessionsPanel.hidden = true;
  }

  qEls.completedSessionsList.innerHTML = "";
  if (completed.length > 0) {
    qEls.completedSessionsPanel.hidden = false;
    completed.slice(0, 5).forEach((s) => {
      const modeTitle = s.mode === "exam" ? "Exam Mode" : "Learn Mode";
      const row = document.createElement("div");
      row.className = "resume-item";
      row.innerHTML = `
        <div class="resume-item-info">
          <strong>${modeTitle} — ${s.score_percentage}% (${s.score_correct}/${s.total_questions})</strong>
          <span>Status: ${window.escapeHtml(s.status)} · Answered: ${s.answered_count} · Unanswered: ${s.unanswered_count}</span>
        </div>
        <button type="button" class="btn btn-outline btn-sm" data-view-result-id="${s.id}">View Results</button>
      `;
      row.querySelector("[data-view-result-id]").addEventListener("click", () => loadAndOpenSession(s.id));
      qEls.completedSessionsList.appendChild(row);
    });
  } else {
    qEls.completedSessionsPanel.hidden = true;
  }
}

async function openQuizSetup(pdfId) {
  stopQuizTimer();
  clearActiveQuizPointer();

  const [qRes, sRes] = await Promise.all([
    fetch(`/api/pdfs/${pdfId}/questions`),
    fetch(`/api/pdfs/${pdfId}/quiz-sessions`),
  ]);
  if (!qRes.ok) return;
  const data = await qRes.json();
  const sessionsData = sRes.ok ? await sRes.json() : { in_progress: [], completed: [] };

  quizState.sourceData = data;
  renderSessionPanels(sessionsData);

  qEls.quizSetupFilename.textContent = data.pdf.original_filename;
  qEls.quizSectionSelect.innerHTML = `<option value="ALL">All Sections (${data.questions.length})</option>`;
  data.sections.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.name;
    opt.textContent = `${s.name} (${s.count})`;
    qEls.quizSectionSelect.appendChild(opt);
  });

  updateQuestionCountOptions();
  qEls.quizSetupError.hidden = true;
  qEls.quizShuffleToggle.checked = false;

  const mode = getSelectedQuizMode();
  qEls.examTimerGroup.hidden = mode !== "exam";
  qEls.startQuizSessionBtn.textContent = mode === "exam" ? "Start Exam" : "Start Learn Mode";

  window.hideAllViews();
  qEls.quizSetupView.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function startQuizFromSetup(e) {
  e.preventDefault();
  if (!quizState.sourceData) return;

  const mode = getSelectedQuizMode();
  const section = qEls.quizSectionSelect.value;
  const count = qEls.quizCountSelect.value;
  const shuffle = qEls.quizShuffleToggle.checked;
  const timer_minutes = Number(qEls.examTimerSelect.value || 60);
  const pdfId = quizState.sourceData.pdf.id;

  qEls.startQuizSessionBtn.disabled = true;
  qEls.quizSetupError.hidden = true;

  const proceedCreateSession = async () => {
    const proceedBtn = document.getElementById("quizConfirmProceedBtn");
    if (proceedBtn) proceedBtn.disabled = true;
    try {
      const res = await fetch("/api/quiz-sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pdf_id: pdfId, mode, section, count, shuffle, timer_minutes }),
      });
      const data = await res.json();
      if (!res.ok) {
        qEls.quizSetupError.textContent = data.error || "Could not start quiz session.";
        qEls.quizSetupError.hidden = false;
        return;
      }
      const modal = document.getElementById("quizStartConfirmModal");
      if (modal) modal.hidden = true;
      hydrateAndEnterSession(data);
    } catch (err) {
      qEls.quizSetupError.textContent = "Network error starting quiz session.";
      qEls.quizSetupError.hidden = false;
    } finally {
      if (proceedBtn) proceedBtn.disabled = false;
      qEls.startQuizSessionBtn.disabled = false;
    }
  };

  try {
    const sumRes = await fetch(
      `/api/pdfs/${pdfId}/quiz-summary?section=${encodeURIComponent(section)}&count=${encodeURIComponent(count)}`
    );
    const modal = document.getElementById("quizStartConfirmModal");
    if (!sumRes.ok || !modal) {
      await proceedCreateSession();
      return;
    }
    const s = await sumRes.json();
    const setTxt = (id, v) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(v ?? 0);
    };
    setTxt("sumTotal", s.total_questions);
    setTxt("sumSourceAvail", s.source_answers_available);
    setTxt("sumMissingPdf", s.missing_in_pdf);

    const titleEl = document.getElementById("quizStartConfirmTitle");
    if (titleEl) titleEl.textContent = mode === "exam" ? "Ready to start Exam?" : "Ready to start Learn Mode?";

    const cancelBtn = document.getElementById("quizConfirmCancelBtn");
    const proceedBtn = document.getElementById("quizConfirmProceedBtn");
    if (cancelBtn) {
      cancelBtn.onclick = () => {
        modal.hidden = true;
        qEls.startQuizSessionBtn.disabled = false;
      };
    }
    if (proceedBtn) {
      proceedBtn.disabled = false;
      proceedBtn.onclick = proceedCreateSession;
    }
    modal.hidden = false;
  } catch (err) {
    await proceedCreateSession();
  }
}

async function loadAndOpenSession(sessionId) {
  try {
    const res = await fetch(`/api/quiz-sessions/${sessionId}`);
    if (!res.ok) {
      clearActiveQuizPointer();
      return;
    }
    const data = await res.json();
    hydrateAndEnterSession(data);
  } catch (err) {
    clearActiveQuizPointer();
  }
}

function hydrateAndEnterSession(data) {
  stopQuizTimer();
  const { session, questions, answers } = data;
  quizState.session = session;
  quizState.mode = session.mode;
  quizState.allQuestions = questions.slice();
  quizState.readinessFilter = "all";
  quizState.questions = questions;
  quizState.currentIndex = Math.min(session.current_question_index || 0, Math.max(0, questions.length - 1));
  quizState.answers = {};
  quizState.markedForReview = new Set();
  quizState.pendingSavePayload = null;
  quizState.isCompleting = false;
  quizState.notifiedAiQuestionIds = new Set();
  quizState.notifyHistory = [];
  quizState.toastQueue = [];
  quizState.toastVisible = false;
  if (quizState.toastTimer) {
    clearTimeout(quizState.toastTimer);
    quizState.toastTimer = null;
  }
  const toastEl = document.getElementById("learnToast");
  if (toastEl) toastEl.hidden = true;
  stopReadinessPolling();
  renderLearnNotifyHistory();

  Object.entries(answers || {}).forEach(([qidStr, ansObj]) => {
    const qid = Number(qidStr);
    if (ansObj.selected_option) {
      quizState.answers[qid] = ansObj.selected_option;
    }
    if (ansObj.is_flagged) {
      quizState.markedForReview.add(qid);
    }
  });

  if (session.status !== "in_progress") {
    clearActiveQuizPointer();
    renderResultsView(session, questions, quizState.answers);
    return;
  }

  setActiveQuizPointer(session.id);
  window.hideAllViews();

  if (session.mode === "learn") {
    qEls.practiceFilename.textContent = session.pdf_filename || "Question Bank";
    setSaveIndicator("saved");
    qEls.practiceView.hidden = false;
    updateLearnReadinessUI();
    renderPracticeQuestion();
    startReadinessPolling();
  } else {
    qEls.examFilename.textContent = session.pdf_filename || "Question Bank";
    setSaveIndicator("saved");
    quizState.timerSecondsLeft = session.remaining_seconds ?? 0;
    updateExamTimerDisplay();
    quizState.timerInterval = setInterval(() => {
      quizState.timerSecondsLeft -= 1;
      updateExamTimerDisplay();
      if (quizState.timerSecondsLeft <= 0) {
        stopQuizTimer();
        completeActiveSession();
      }
    }, 1000);
    qEls.examView.hidden = false;
    renderExamQuestion();
  }
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function getOptionText(q, letter) {
  if (!letter) return "";
  return q[`option_${letter.toLowerCase()}`] || "";
}

function renderPracticeNavigator() {
  if (!qEls.practiceNavigatorGrid) return;
  qEls.practiceNavigatorGrid.innerHTML = "";
  quizState.questions.forEach((q, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    const selectedAns = quizState.answers[q.id];
    const hasAns = Boolean(selectedAns);
    const isMarked = quizState.markedForReview.has(q.id);
    let cls = "nav-q-btn";
    if (hasAns) {
      if (q.correct_answer) {
        cls += selectedAns === q.correct_answer ? " nav-q-btn--answered" : " nav-q-btn--incorrect";
      } else {
        cls += " nav-q-btn--pending";
      }
      if (isMarked) cls += " nav-q-btn--review";
    } else if (isMarked) {
      cls += " nav-q-btn--review";
    }
    if (idx === quizState.currentIndex) {
      cls += " nav-q-btn--current";
      btn.setAttribute("aria-current", "step");
    }
    btn.className = cls;
    btn.textContent = String(idx + 1);
    btn.addEventListener("click", () => {
      quizState.currentIndex = idx;
      persistQuestionPosition(idx);
      renderPracticeQuestion();
    });
    qEls.practiceNavigatorGrid.appendChild(btn);
  });
}

const _prioritizedQuestionIds = new Set();
const _bufferedQuestionIds = new Set();
const _activePromotedQuestionIds = new Set();
let _bufferDebounceTimer = null;
let _bufferSeq = 0;

function isAiEligibleQuestion(item) {
  if (!item || !item.id) return false;
  const needsAnswer = !item.correct_answer || item.verification_status === "needs_verification";
  const needsExplanation = !item.explanation;
  return needsAnswer || needsExplanation;
}

function maybePrioritizeLearnQuestion(q) {
  if (!q || !q.id || quizState.mode !== "learn" || !quizState.session?.id) return;
  const activeEligible = isAiEligibleQuestion(q);
  if (activeEligible) {
    _prioritizedQuestionIds.add(q.id);
  }

  const upcomingIds = [];
  for (let i = quizState.currentIndex + 1; i < quizState.questions.length && upcomingIds.length < 2; i += 1) {
    const cand = quizState.questions[i];
    if (cand && cand.id !== q.id && isAiEligibleQuestion(cand) && !_bufferedQuestionIds.has(cand.id)) {
      upcomingIds.push(cand.id);
    }
  }

  const needActiveSend = activeEligible && !_activePromotedQuestionIds.has(q.id);
  if (!needActiveSend && upcomingIds.length === 0) return;

  if (_bufferDebounceTimer) clearTimeout(_bufferDebounceTimer);
  const seq = ++_bufferSeq;
  const sid = quizState.session.id;
  _bufferDebounceTimer = setTimeout(() => {
    _bufferDebounceTimer = null;
    if (seq !== _bufferSeq || quizState.mode !== "learn" || quizState.session?.id !== sid) return;
    fetch(`/api/quiz-sessions/${sid}/ai-buffer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        active_question_id: q.id,
        upcoming_question_ids: upcomingIds,
      }),
    })
      .then((res) => {
        if (res.ok) {
          if (activeEligible) _activePromotedQuestionIds.add(q.id);
          _bufferedQuestionIds.add(q.id);
          upcomingIds.forEach((id) => _bufferedQuestionIds.add(id));
        }
      })
      .catch(() => {});
  }, 150);
}

function renderPracticeQuestion() {
  const total = quizState.questions.length;
  const idx = quizState.currentIndex;
  const q = quizState.questions[idx];
  maybePrioritizeLearnQuestion(q);
  const answeredCount = Object.keys(quizState.answers).length;
  let correctCount = 0;
  let wrongCount = 0;
  quizState.questions.forEach((item) => {
    const ans = quizState.answers[item.id];
    if (ans && item.correct_answer) {
      if (ans === item.correct_answer) correctCount += 1;
      else wrongCount += 1;
    }
  });
  const unansweredCount = total - answeredCount;
  const progressPct = total > 0 ? Math.round((answeredCount / total) * 100) : 0;
  const flaggedCount = quizState.markedForReview.size;
  const selectedLetter = quizState.answers[q.id] || "";
  const isAnswered = Boolean(selectedLetter);
  const isCorrect = isAnswered && q.correct_answer && selectedLetter === q.correct_answer;
  const isFlagged = quizState.markedForReview.has(q.id);

  qEls.practiceQuestionCounter.textContent = `Question ${idx + 1} of ${total} (${progressPct}%)`;
  qEls.practiceAnsweredCounter.textContent =
    `Answered: ${answeredCount} | Correct: ${correctCount} | Wrong: ${wrongCount} | Unanswered: ${unansweredCount} | Flagged: ${flaggedCount}`;
  qEls.practiceProgressBar.style.width = `${progressPct}%`;

  qEls.practicePrevBtn.disabled = idx === 0;
  qEls.practiceNextBtn.disabled = idx === total - 1;
  if (qEls.practiceFlagBtn) {
    const isFlagEligible =
      !q.correct_answer ||
      !q.explanation ||
      q.answer_source === "ai_local" ||
      q.verification_status === "needs_verification";
    qEls.practiceFlagBtn.hidden = !isFlagEligible;
    qEls.practiceFlagBtn.textContent = isFlagEligible && isFlagged ? "Unflag Review" : "Flag for Review";
  }

  const opts = [
    { letter: "A", text: q.option_a },
    { letter: "B", text: q.option_b },
    { letter: "C", text: q.option_c },
    { letter: "D", text: q.option_d },
  ];

  let feedbackHtml = "";
  let explanationHtml = "";
  if (isAnswered) {
    if (q.correct_answer) {
      const correctText = getOptionText(q, q.correct_answer);
      feedbackHtml = `
        <span class="feedback-badge ${isCorrect ? "feedback-badge--correct" : "feedback-badge--incorrect"}">
          ${isCorrect ? "Correct!" : "Incorrect!"}
        </span>
        <span class="answer-tag">Correct Answer: ${window.escapeHtml(q.correct_answer)}) ${window.escapeHtml(correctText)}</span>
      `;
    } else {
      feedbackHtml = `<span class="answer-tag">Correct Answer: Not detected</span>`;
    }
    if (q.explanation) {
      const srcLabel = q.explanation_source === "pdf" ? "PDF" : (q.explanation_source === "ai_local" ? "AI" : "");
      const srcBadge = srcLabel ? `<span class="page-badge">${srcLabel}</span>` : "";
      explanationHtml = `
        <p class="pdf-status-note" style="margin-top: 10px;">
          <strong>Explanation:</strong> ${srcBadge} ${window.escapeHtml(q.explanation)}
        </p>
      `;
    }
  }

  qEls.practiceQuestionCard.innerHTML = `
    <div class="question-card-top">
      <span class="question-num-badge">Q${window.escapeHtml(q.question_number)}</span>
      <div class="question-meta-right">
        ${(q.section_name || "").trim() ? `<span class="page-badge">${window.escapeHtml(q.section_name.trim())}</span>` : `<span class="page-badge">General</span>`}
        <button type="button" class="bookmark-btn ${q.is_bookmarked ? "is-bookmarked" : ""}" id="practiceBookmarkBtn">
          ${q.is_bookmarked ? "★ Bookmarked" : "☆ Bookmark"}
        </button>
      </div>
    </div>
    <p class="question-text">${window.escapeHtml(q.question_text)}</p>
    <div class="options-grid">
      ${opts
        .map((o) => {
          const isMissing = !o.text;
          let cls = "option-item";
          if (isMissing) cls += " option-item--missing";
          else if (isAnswered) {
            if (q.correct_answer) {
              if (o.letter === q.correct_answer) cls += " option-item--correct";
              else if (o.letter === selectedLetter) cls += " option-item--incorrect";
            } else if (o.letter === selectedLetter) {
              cls += " option-item--selected";
            }
          }
          return `
            <button type="button" class="${cls}" data-practice-opt="${o.letter}" ${isAnswered || isMissing ? "disabled" : ""}>
              <span class="option-letter">${o.letter})</span>
              <span>${isMissing ? "[Missing option]" : window.escapeHtml(o.text)}</span>
            </button>
          `;
        })
        .join("")}
    </div>
    ${feedbackHtml ? `<div class="question-footer"><div class="question-footer-left">${feedbackHtml}</div></div>` : ""}
    ${explanationHtml}
  `;

  if (!isAnswered) {
    qEls.practiceQuestionCard.querySelectorAll("[data-practice-opt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const chosen = btn.dataset.practiceOpt;
        quizState.answers[q.id] = chosen;
        renderPracticeQuestion();
        persistAnswerPayload({
          question_id: q.id,
          selected_option: chosen,
          current_question_index: quizState.currentIndex,
        });
      });
    });
  }

  const bmBtn = qEls.practiceQuestionCard.querySelector("#practiceBookmarkBtn");
  if (bmBtn) {
    bmBtn.addEventListener("click", async () => {
      const nextState = !q.is_bookmarked;
      const res = await fetch(`/api/bookmarks/${q.id}`, {
        method: nextState ? "POST" : "DELETE",
      });
      if (res.ok) {
        q.is_bookmarked = nextState;
        renderPracticeQuestion();
      }
    });
  }

  renderPracticeNavigator();
}

function updateExamTimerDisplay() {
  const secs = Math.max(0, quizState.timerSecondsLeft);
  qEls.examTimerDisplay.textContent = formatDurationMMSS(secs);
  qEls.examTimerDisplay.classList.toggle("timer-pill--low", secs <= 300);
}

function renderExamQuestion() {
  const total = quizState.questions.length;
  const idx = quizState.currentIndex;
  const q = quizState.questions[idx];
  const selectedLetter = quizState.answers[q.id] || "";
  const isMarked = quizState.markedForReview.has(q.id);

  const answeredCount = Object.keys(quizState.answers).length;
  const unansweredCount = total - answeredCount;
  const markedCount = quizState.markedForReview.size;

  qEls.examQuestionCounter.textContent = `Question ${idx + 1} of ${total}`;
  qEls.examStatusSummary.textContent = `Answered: ${answeredCount} | Unanswered: ${unansweredCount} | Marked: ${markedCount}`;
  if (qEls.examProgressBar) {
    qEls.examProgressBar.style.width = `${total > 0 ? Math.round((answeredCount / total) * 100) : 0}%`;
  }
  qEls.examPrevBtn.disabled = idx === 0;
  const isLast = idx === total - 1;
  qEls.examNextBtn.disabled = false;
  qEls.examNextBtn.textContent = isLast ? "Submit Exam" : "Next \u2192";
  qEls.examNextBtn.classList.toggle("btn-gold", isLast);
  qEls.examNextBtn.classList.toggle("btn-navy", !isLast);
  qEls.examMarkReviewBtn.textContent = isMarked ? "Unmark Review" : "Mark for Review";
  if (qEls.examClearBtn) {
    qEls.examClearBtn.disabled = !selectedLetter;
  }

  const opts = [
    { letter: "A", text: q.option_a },
    { letter: "B", text: q.option_b },
    { letter: "C", text: q.option_c },
    { letter: "D", text: q.option_d },
  ];

  qEls.examQuestionCard.innerHTML = `
    <div class="question-card-top">
      <span class="question-num-badge">Q${window.escapeHtml(q.question_number)}</span>
      <span class="page-badge">${window.escapeHtml(q.section_name || "General")}</span>
    </div>
    <p class="question-text">${window.escapeHtml(q.question_text)}</p>
    <div class="options-grid">
      ${opts
        .map((o) => {
          const isMissing = !o.text;
          let cls = "option-item";
          if (isMissing) cls += " option-item--missing";
          else if (o.letter === selectedLetter) cls += " option-item--selected";
          return `
            <button type="button" class="${cls}" data-exam-opt="${o.letter}" ${isMissing ? "disabled" : ""}>
              <span class="option-letter">${o.letter})</span>
              <span>${isMissing ? "[Missing option]" : window.escapeHtml(o.text)}</span>
            </button>
          `;
        })
        .join("")}
    </div>
  `;

  qEls.examQuestionCard.querySelectorAll("[data-exam-opt]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const chosen = btn.dataset.examOpt;
      quizState.answers[q.id] = chosen;
      renderExamQuestion();
      persistAnswerPayload({
        question_id: q.id,
        selected_option: chosen,
        current_question_index: quizState.currentIndex,
      });
    });
  });

  renderExamNavigator();
}

function renderExamNavigator() {
  qEls.examNavigatorGrid.innerHTML = "";
  quizState.questions.forEach((q, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    const hasAns = Boolean(quizState.answers[q.id]);
    const isMarked = quizState.markedForReview.has(q.id);
    let cls = "nav-q-btn";
    if (hasAns && isMarked) cls += " nav-q-btn--answered-review";
    else if (isMarked) cls += " nav-q-btn--review";
    else if (hasAns) cls += " nav-q-btn--answered";
    if (idx === quizState.currentIndex) {
      cls += " nav-q-btn--current";
      btn.setAttribute("aria-current", "step");
    }
    btn.className = cls;
    btn.textContent = String(idx + 1);
    btn.addEventListener("click", () => {
      quizState.currentIndex = idx;
      persistQuestionPosition(idx);
      renderExamQuestion();
    });
    qEls.examNavigatorGrid.appendChild(btn);
  });
}

async function completeActiveSession() {
  if (!quizState.session || quizState.isCompleting) return;
  quizState.isCompleting = true;
  stopQuizTimer();
  qEls.submitExamModal.hidden = true;

  try {
    if (quizState.pendingSavePayload) {
      await persistAnswerPayload(quizState.pendingSavePayload);
    }
    const res = await fetch(`/api/quiz-sessions/${quizState.session.id}/complete`, {
      method: "POST",
    });
    if (!res.ok) return;
    const data = await res.json();
    quizState.session = data.session;
    clearActiveQuizPointer();

    const restoredAnswers = {};
    Object.entries(data.answers || {}).forEach(([qidStr, ansObj]) => {
      if (ansObj.selected_option) restoredAnswers[Number(qidStr)] = ansObj.selected_option;
    });
    renderResultsView(data.session, data.questions, restoredAnswers);
    if (typeof window.checkDeferredAppUpdate === "function") window.checkDeferredAppUpdate();
  } finally {
    quizState.isCompleting = false;
  }
}

function formatTimeTaken(secs) {
  const s = Math.max(0, secs || 0);
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return `${mins}m ${rem}s`;
}

function renderResultsView(session, questions, answersMap) {
  const total = session.total_questions;
  const correct = session.score_correct;
  const wrong = session.score_wrong;
  const unanswered = session.score_unanswered;
  const percentage = Math.round(session.score_percentage);

  const wrongQuestions = questions.filter((q) => {
    const chosen = answersMap[q.id] || "";
    return chosen && (!q.correct_answer || chosen !== q.correct_answer);
  });

  qEls.resultsModeLabel.textContent =
    session.mode === "exam"
      ? session.status === "expired"
        ? "Exam Results (Time Expired)"
        : "Exam Results"
      : "Learn Mode Results";
  qEls.resultsFilename.textContent = session.pdf_filename || "Question Bank";
  const sc = session.scoring || null;
  const pctVal = sc
    ? (sc.confirmed_score !== null ? sc.confirmed_score : sc.overall_provisional_score)
    : percentage;
  const fracText = sc
    ? (sc.confirmed_score !== null
        ? `${sc.confirmed_correct} / ${sc.confirmed_total}`
        : (sc.overall_provisional_score !== null ? `${sc.provisional_correct} / ${sc.provisional_total}` : "0 / 0"))
    : `${correct} / ${total}`;

  qEls.resultPercentage.textContent = pctVal !== null ? `${pctVal}%` : "N/A";
  const fracEl = document.getElementById("resultScoreFraction");
  if (fracEl) fracEl.textContent = fracText;
  const fillEl = document.getElementById("resultProgressFill");
  if (fillEl) fillEl.style.width = `${pctVal !== null ? Math.min(100, Math.max(0, pctVal)) : 0}%`;

  const secEl = document.getElementById("resultSecondaryScore");
  if (secEl) {
    const notes = [];
    if (sc && sc.confirmed_score !== sc.overall_provisional_score) {
      const provStr = sc.overall_provisional_score !== null
        ? `${sc.overall_provisional_score}% (${sc.provisional_correct}/${sc.provisional_total})`
        : "N/A";
      notes.push(`Overall (incl. AI): ${provStr}`);
    }
    if (sc && sc.ai_provisional_count > 0) notes.push(`AI-Provisional: ${sc.ai_provisional_count}`);
    if (sc && sc.unverified_count > 0) notes.push(`Unverified: ${sc.unverified_count}`);
    if (notes.length > 0) {
      secEl.textContent = notes.join(" · ");
      secEl.hidden = false;
    } else {
      secEl.hidden = true;
    }
  }

  if (qEls.resultTotal) qEls.resultTotal.textContent = String(total);
  qEls.resultCorrect.textContent = String(correct);
  qEls.resultWrong.textContent = String(wrong);
  qEls.resultUnanswered.textContent = String(unanswered);
  if (qEls.resultTimeTaken) {
    qEls.resultTimeTaken.textContent = formatTimeTaken(session.time_taken_seconds);
  }
  if (qEls.exportResultsPdfBtn) {
    qEls.exportResultsPdfBtn.hidden = session.status === "in_progress";
    qEls.exportResultsPdfBtn.href = `/api/quiz-sessions/${session.id}/export-pdf`;
  }

  qEls.retryWrongBtn.hidden = !(session.mode === "learn" && wrongQuestions.length > 0);
  qEls.retryWrongBtn.onclick = async () => {
    const res = await fetch("/api/quiz-sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        pdf_id: session.pdf_id,
        mode: "learn",
        question_ids: wrongQuestions.map((q) => q.id),
      }),
    });
    if (res.ok) {
      hydrateAndEnterSession(await res.json());
    }
  };

  qEls.resultsReviewList.innerHTML = "";
  questions.forEach((q, idx) => {
    const chosen = answersMap[q.id] || "";
    const isUnanswered = !chosen;
    const rel = q.reliability_status || (q.correct_answer ? "confirmed" : "unverified");
    const isUnverified = rel === "unverified";
    const isAi = rel === "ai_provisional";
    const isCorrect = !isUnverified && !isUnanswered && q.correct_answer && chosen === q.correct_answer;

    const opts = [
      { letter: "A", text: q.option_a },
      { letter: "B", text: q.option_b },
      { letter: "C", text: q.option_c },
      { letter: "D", text: q.option_d },
    ];

    let badge = `<span class="status-badge status-badge--needs_review">Unanswered</span>`;
    if (isUnverified) {
      badge = `<span class="status-badge status-badge--needs_review">Unverified</span>`;
    } else if (!isUnanswered) {
      badge = isCorrect
        ? `<span class="feedback-badge feedback-badge--correct">Correct</span>`
        : `<span class="feedback-badge feedback-badge--incorrect">Incorrect</span>`;
    }
    const sourceBadge = isAi
      ? `<span class="status-badge status-badge--needs_review">AI-Provisional</span>`
      : (isUnverified ? "" : `<span class="status-badge status-badge--processed">Confirmed</span>`);
    const expHtml = q.explanation
      ? `<p class="pdf-status-note" style="margin-top: 8px;"><strong>Explanation (${window.escapeHtml(q.explanation_source || "info")}):</strong> ${window.escapeHtml(q.explanation)}</p>`
      : "";

    const card = document.createElement("article");
    card.className = "question-card";
    card.innerHTML = `
      <div class="question-card-top">
        <span class="question-num-badge">#${idx + 1} (Q${window.escapeHtml(q.question_number)})</span>
        <div class="question-meta-right">${sourceBadge}${badge}</div>
      </div>
      <p class="question-text">${window.escapeHtml(q.question_text)}</p>
      <div class="options-grid">
        ${opts
          .map((o) => {
            let cls = "mgmt-option-item";
            if (!o.text) cls += " option-item--missing";
            else if (o.letter === q.correct_answer) cls += " option-item--correct";
            else if (o.letter === chosen) cls += " option-item--incorrect";
            return `
              <div class="${cls}">
                <span class="option-letter">${o.letter})</span>
                <span>${o.text ? window.escapeHtml(o.text) : "[Missing option]"}</span>
              </div>
            `;
          })
          .join("")}
      </div>
      ${expHtml}
      <div class="question-footer">
        <span class="answer-tag">
          Your Answer: ${chosen || "None"} | Correct Answer: ${q.correct_answer ? `${window.escapeHtml(q.correct_answer)}${isAi ? " (AI-Provisional)" : ""}` : "Not detected"}
        </span>
      </div>
    `;
    qEls.resultsReviewList.appendChild(card);
  });

  window.hideAllViews();
  qEls.resultsView.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// Event Listeners
document.querySelectorAll('input[name="quizMode"]').forEach((radio) => {
  radio.addEventListener("change", () => {
    const mode = getSelectedQuizMode();
    qEls.examTimerGroup.hidden = mode !== "exam";
    qEls.startQuizSessionBtn.textContent = mode === "exam" ? "Start Exam" : "Start Learn Mode";
  });
});

qEls.quizSectionSelect.addEventListener("change", updateQuestionCountOptions);
qEls.quizSetupBackBtn.addEventListener("click", () => window.showDashboard());
qEls.quizSetupForm.addEventListener("submit", startQuizFromSetup);

qEls.practicePrevBtn.addEventListener("click", () => {
  if (quizState.currentIndex > 0) {
    quizState.currentIndex -= 1;
    persistQuestionPosition(quizState.currentIndex);
    renderPracticeQuestion();
  }
});

if (qEls.practiceFlagBtn) {
  qEls.practiceFlagBtn.addEventListener("click", () => {
    const q = quizState.questions[quizState.currentIndex];
    const nextFlagged = !quizState.markedForReview.has(q.id);
    if (nextFlagged) quizState.markedForReview.add(q.id);
    else quizState.markedForReview.delete(q.id);
    renderPracticeQuestion();
    persistAnswerPayload({
      question_id: q.id,
      is_flagged: nextFlagged,
      current_question_index: quizState.currentIndex,
    });
  });
}

qEls.practiceNextBtn.addEventListener("click", () => {
  if (quizState.currentIndex < quizState.questions.length - 1) {
    quizState.currentIndex += 1;
    persistQuestionPosition(quizState.currentIndex);
    renderPracticeQuestion();
  }
});

qEls.practiceNextUnansweredBtn.addEventListener("click", () => {
  const total = quizState.questions.length;
  for (let offset = 1; offset <= total; offset += 1) {
    const candidate = (quizState.currentIndex + offset) % total;
    if (!quizState.answers[quizState.questions[candidate].id]) {
      quizState.currentIndex = candidate;
      persistQuestionPosition(candidate);
      renderPracticeQuestion();
      return;
    }
  }
});

qEls.finishPracticeBtn.addEventListener("click", completeActiveSession);

qEls.examPrevBtn.addEventListener("click", () => {
  if (quizState.currentIndex > 0) {
    quizState.currentIndex -= 1;
    persistQuestionPosition(quizState.currentIndex);
    renderExamQuestion();
  }
});

qEls.examNextBtn.addEventListener("click", () => {
  if (quizState.currentIndex < quizState.questions.length - 1) {
    quizState.currentIndex += 1;
    persistQuestionPosition(quizState.currentIndex);
    renderExamQuestion();
  } else {
    qEls.submitExamBtn.click();
  }
});

qEls.examMarkReviewBtn.addEventListener("click", () => {
  const q = quizState.questions[quizState.currentIndex];
  const nextFlagged = !quizState.markedForReview.has(q.id);
  if (nextFlagged) quizState.markedForReview.add(q.id);
  else quizState.markedForReview.delete(q.id);
  renderExamQuestion();
  persistAnswerPayload({
    question_id: q.id,
    is_flagged: nextFlagged,
    current_question_index: quizState.currentIndex,
  });
});

if (qEls.examClearBtn) {
  qEls.examClearBtn.addEventListener("click", () => {
    const q = quizState.questions[quizState.currentIndex];
    if (!quizState.answers[q.id]) return;
    delete quizState.answers[q.id];
    renderExamQuestion();
    persistAnswerPayload({
      question_id: q.id,
      selected_option: "",
      current_question_index: quizState.currentIndex,
    });
  });
}

qEls.submitExamBtn.addEventListener("click", () => {
  const total = quizState.questions.length;
  const answered = Object.keys(quizState.answers).length;
  const unanswered = total - answered;
  const marked = quizState.markedForReview.size;
  if (qEls.submitExamSummary) {
    qEls.submitExamSummary.innerHTML = `
      <div class="metric-pill"><span class="metric-label">Total Questions</span><strong>${total}</strong></div>
      <div class="metric-pill"><span class="metric-label">Answered</span><strong>${answered}</strong></div>
      <div class="metric-pill"><span class="metric-label">Unanswered</span><strong>${unanswered}</strong></div>
      <div class="metric-pill"><span class="metric-label">Marked for Review</span><strong>${marked}</strong></div>
    `;
  }
  qEls.submitExamModal.hidden = false;
});

qEls.cancelSubmitExamBtn.addEventListener("click", () => {
  qEls.submitExamModal.hidden = true;
});

qEls.confirmSubmitExamBtn.addEventListener("click", completeActiveSession);

qEls.resultsDashboardBtn.addEventListener("click", () => window.showDashboard());
qEls.newQuizBtn.addEventListener("click", () => {
  if (quizState.session) openQuizSetup(quizState.session.pdf_id);
});

async function startCustomLearnSession(pdfId, questionIds) {
  const res = await fetch("/api/quiz-sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      pdf_id: pdfId,
      mode: "learn",
      question_ids: questionIds,
    }),
  });
  if (res.ok) {
    hydrateAndEnterSession(await res.json());
  }
}

function setupNavCollapse(btn, body) {
  if (!btn || !body) return;
  const collapseOnMobile = window.innerWidth <= 900;
  body.classList.toggle("is-collapsed", collapseOnMobile);
  btn.textContent = collapseOnMobile ? "Show" : "Hide";
  btn.setAttribute("aria-expanded", collapseOnMobile ? "false" : "true");
  btn.addEventListener("click", () => {
    const collapsed = body.classList.toggle("is-collapsed");
    btn.textContent = collapsed ? "Show" : "Hide";
    btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
  });
}

setupNavCollapse(qEls.practiceNavToggleBtn, qEls.practiceNavigatorBody);
setupNavCollapse(qEls.examNavToggleBtn, qEls.examNavigatorBody);

async function startSectionLearnSession(pdfId, sectionName) {
  const res = await fetch("/api/quiz-sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      pdf_id: pdfId,
      mode: "learn",
      section: sectionName,
      count: "ALL",
    }),
  });
  if (res.ok) {
    hydrateAndEnterSession(await res.json());
  }
}

window.openQuizSetup = openQuizSetup;
window.loadAndOpenSession = loadAndOpenSession;
window.stopQuizTimer = stopQuizTimer;
window.clearActiveQuizPointer = clearActiveQuizPointer;
window.startCustomLearnSession = startCustomLearnSession;
window.startSectionLearnSession = startSectionLearnSession;

// Restore active session on page load / browser refresh
(function restoreActiveSessionOnLoad() {
  let sid = null;
  if (window.location.hash.startsWith("#session=")) {
    sid = parseInt(window.location.hash.slice("#session=".length), 10);
  } else {
    const stored = sessionStorage.getItem(ACTIVE_SESSION_KEY);
    if (stored) sid = parseInt(stored, 10);
  }
  if (sid && !Number.isNaN(sid)) {
    loadAndOpenSession(sid);
  }
})();


// Phase 9: Adaptive Readiness & Learn Mode polling
function updateLearnReadinessUI() {
  const counts = { verified: 0, ai_generated: 0, processing: 0, no_answer: 0 };
  (quizState.allQuestions || []).forEach((q) => {
    const r = q.readiness || "no_answer";
    if (counts[r] !== undefined) counts[r] += 1;
  });
  const setTxt = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.textContent = String(val);
  };
  setTxt("countVerified", counts.verified);
  setTxt("countAiGenerated", counts.ai_generated);
  setTxt("countProcessing", counts.processing);
  setTxt("countNoAnswer", counts.no_answer);

  if (quizState.readinessFilter !== "all" && (counts[quizState.readinessFilter] || 0) === 0) {
    quizState.readinessFilter = "all";
    const currentQ = quizState.questions[quizState.currentIndex];
    const currentId = currentQ ? currentQ.id : null;
    quizState.questions = quizState.allQuestions.slice();
    const keptIdx = currentId ? quizState.questions.findIndex((q) => q.id === currentId) : -1;
    quizState.currentIndex = keptIdx >= 0 ? keptIdx : 0;
  }

  document.querySelectorAll("#learnReadinessFilters [data-readiness-filter]").forEach((btn) => {
    const key = btn.dataset.readinessFilter;
    btn.hidden = key !== "all" && (counts[key] || 0) === 0;
    btn.classList.toggle("btn-gold", key === quizState.readinessFilter);
  });
}

function applyReadinessFilter(filterKey) {
  quizState.readinessFilter = filterKey || "all";
  const currentQ = quizState.questions[quizState.currentIndex];
  const currentId = currentQ ? currentQ.id : null;
  const filtered =
    quizState.readinessFilter === "all"
      ? quizState.allQuestions.slice()
      : quizState.allQuestions.filter((q) => q.readiness === quizState.readinessFilter);

  quizState.questions = filtered.length > 0 ? filtered : quizState.allQuestions.slice();
  if (filtered.length === 0) quizState.readinessFilter = "all";
  const keptIdx = currentId ? quizState.questions.findIndex((q) => q.id === currentId) : -1;
  quizState.currentIndex = keptIdx >= 0 ? keptIdx : 0;
  updateLearnReadinessUI();
  renderPracticeQuestion();
}

function stopReadinessPolling() {
  if (quizState.readinessPollTimer) {
    clearInterval(quizState.readinessPollTimer);
    quizState.readinessPollTimer = null;
  }
  quizState.readinessPollInFlight = false;
}

async function pollLearnReadiness() {
  if (
    quizState.mode !== "learn" ||
    !quizState.session ||
    quizState.session.status !== "in_progress" ||
    document.hidden ||
    quizState.readinessPollInFlight
  ) {
    return;
  }
  const hasPending = (quizState.allQuestions || []).some(
    (q) => q.readiness === "processing" || q.readiness === "no_answer"
  );
  if (!hasPending) {
    stopReadinessPolling();
    return;
  }

  quizState.readinessPollInFlight = true;
  try {
    const res = await fetch(`/api/quiz-sessions/${quizState.session.id}/readiness`);
    if (!res.ok) return;
    const data = await res.json();
    const byId = new Map((data.questions || []).map((item) => [item.id, item]));
    let changed = false;
    const newlyReady = [];
    const activeQ = quizState.questions[quizState.currentIndex];
    const activeQId = activeQ ? activeQ.id : null;
    quizState.allQuestions.forEach((q) => {
      const upd = byId.get(q.id);
      if (!upd) return;
      const prevReadiness = q.readiness;
      if (
        (prevReadiness === "processing" || prevReadiness === "no_answer") &&
        upd.readiness === "ai_generated" &&
        _prioritizedQuestionIds.has(q.id) &&
        !quizState.notifiedAiQuestionIds.has(q.id)
      ) {
        quizState.notifiedAiQuestionIds.add(q.id);
        if (q.id !== activeQId) {
          newlyReady.push(q);
        }
      }
      if (
        q.readiness !== upd.readiness ||
        q.correct_answer !== upd.correct_answer ||
        q.explanation !== upd.explanation
      ) {
        q.readiness = upd.readiness;
        q.correct_answer = upd.correct_answer;
        q.answer_source = upd.answer_source;
        q.verification_status = upd.verification_status;
        q.explanation = upd.explanation;
        q.explanation_source = upd.explanation_source;
        changed = true;
      }
    });
    if (newlyReady.length > 0) {
      notifyAiCompletions(newlyReady);
    }
    if (changed) {
      applyReadinessFilter(quizState.readinessFilter);
    }
  } catch {
    // Graceful handling on network/API failure
  } finally {
    quizState.readinessPollInFlight = false;
  }
}

function startReadinessPolling() {
  stopReadinessPolling();
  const hasPending = (quizState.allQuestions || []).some(
    (q) => q.readiness === "processing" || q.readiness === "no_answer"
  );
  if (!hasPending) return;
  quizState.readinessPollTimer = setInterval(pollLearnReadiness, 4000);
}

document.getElementById("learnReadinessFilters")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-readiness-filter]");
  if (btn) applyReadinessFilter(btn.dataset.readinessFilter);
});

document.addEventListener("visibilitychange", () => {
  if (document.hidden) return;
  if (quizState.mode === "learn" && quizState.session?.status === "in_progress") {
    pollLearnReadiness();
  }
});


// Phase 9: AI Completion Notifications (Learn Mode only)
function showLearnToast(message) {
  const toast = document.getElementById("learnToast");
  if (!toast || quizState.mode !== "learn") return;
  if (quizState.toastVisible) {
    quizState.toastQueue.push(message);
    return;
  }
  quizState.toastVisible = true;
  toast.textContent = message;
  toast.hidden = false;
  if (quizState.toastTimer) clearTimeout(quizState.toastTimer);
  quizState.toastTimer = setTimeout(() => {
    toast.hidden = true;
    quizState.toastVisible = false;
    quizState.toastTimer = null;
    if (quizState.toastQueue.length > 0 && quizState.mode === "learn") {
      const nextMsg = quizState.toastQueue.shift();
      showLearnToast(nextMsg);
    }
  }, 4000);
}

function renderLearnNotifyHistory() {
  const countEl = document.getElementById("learnNotifyCount");
  const panelCountEl = document.getElementById("learnNotifyPanelCount");
  const listEl = document.getElementById("learnNotifyList");
  const total = (quizState.notifyHistory || []).length;
  if (countEl) countEl.textContent = String(total);
  if (panelCountEl) panelCountEl.textContent = String(total);
  if (!listEl) return;
  if (!quizState.notifyHistory || quizState.notifyHistory.length === 0) {
    listEl.innerHTML = '<span style="color:#9ca3af;">No AI updates yet in this session.</span>';
    return;
  }
  listEl.innerHTML = quizState.notifyHistory
    .map(
      (item) =>
        `<button type="button" data-notify-qid="${item.questionId}" style="background:transparent;border:none;border-bottom:1px solid rgba(255,255,255,0.08);color:#e5e7eb;text-align:left;padding:0.35rem 0.25rem;cursor:pointer;display:flex;flex-direction:column;gap:0.15rem;">
          <span style="display:flex;align-items:center;justify-content:space-between;gap:0.4rem;font-weight:600;font-size:0.8rem;">
            <span>${item.title}</span>
            <span style="font-size:0.7rem;color:#eab308;font-weight:500;">Needs Review</span>
          </span>
          <span style="font-size:0.74rem;color:#9ca3af;line-height:1.3;">${item.description}</span>
        </button>`
    )
    .join("");
}

function notifyAiCompletions(newlyReady) {
  if (!newlyReady || newlyReady.length === 0 || quizState.mode !== "learn") return;
  const desc = "AI answer and explanation are available. Review them whenever you're ready.";
  newlyReady.forEach((q) => {
    const label = q.question_number ? `Question ${q.question_number}` : `Question #${q.id}`;
    quizState.notifyHistory.unshift({
      questionId: q.id,
      title: `${label} is ready`,
      description: desc,
    });
  });
  renderLearnNotifyHistory();
  const panel = document.getElementById("learnNotifyPanel");
  if (panel && !panel.hidden) return;
  if (newlyReady.length === 1) {
    const q = newlyReady[0];
    const label = q.question_number ? `Question ${q.question_number}` : `Question #${q.id}`;
    showLearnToast(`${label} is ready (Needs Review).`);
  } else {
    showLearnToast(`${newlyReady.length} questions are ready for review.`);
  }
}

function navigateToNotifiedQuestion(questionId) {
  if (quizState.mode !== "learn") return;
  let idx = quizState.questions.findIndex((q) => q.id === questionId);
  if (idx < 0) {
    quizState.readinessFilter = "all";
    quizState.questions = quizState.allQuestions.slice();
    idx = quizState.questions.findIndex((q) => q.id === questionId);
  }
  if (idx >= 0) {
    quizState.currentIndex = idx;
    updateLearnReadinessUI();
    renderPracticeQuestion();
  }
}

function positionLearnNotifyPanel() {
  const panel = document.getElementById("learnNotifyPanel");
  const btn = document.getElementById("learnNotifyBtn");
  const main = document.getElementById("practiceView");
  if (!panel || panel.hidden || !btn) return;
  const vw = document.documentElement.clientWidth || window.innerWidth;
  const btnRect = btn.getBoundingClientRect();
  const mainRect = main ? main.getBoundingClientRect() : null;
  const rightGutter = mainRect ? vw - mainRect.right : 0;
  panel.style.top = `${Math.round(btnRect.bottom + 6)}px`;
  panel.style.maxHeight = "min(320px, calc(100vh - 140px))";
  if (rightGutter >= 240) {
    const w = Math.min(300, Math.floor(rightGutter - 24));
    panel.style.left = `${Math.round(mainRect.right + 12)}px`;
    panel.style.right = "auto";
    panel.style.width = `${w}px`;
  } else {
    const rightOffset = Math.max(12, Math.round(vw - btnRect.right));
    panel.style.left = "auto";
    panel.style.right = `${rightOffset}px`;
    panel.style.width = "min(300px, calc(100vw - 24px))";
  }
}

document.getElementById("learnNotifyBtn")?.addEventListener("click", () => {
  const panel = document.getElementById("learnNotifyPanel");
  const btn = document.getElementById("learnNotifyBtn");
  if (!panel || !btn) return;
  panel.hidden = !panel.hidden;
  btn.setAttribute("aria-expanded", String(!panel.hidden));
  if (!panel.hidden) positionLearnNotifyPanel();
});

window.addEventListener("resize", positionLearnNotifyPanel);

document.getElementById("learnNotifyList")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-notify-qid]");
  if (!btn) return;
  const qid = Number(btn.dataset.notifyQid);
  if (qid) navigateToNotifiedQuestion(qid);
});

document.addEventListener("click", (e) => {
  const panel = document.getElementById("learnNotifyPanel");
  const btn = document.getElementById("learnNotifyBtn");
  if (!panel || panel.hidden || !btn) return;
  if (!panel.contains(e.target) && !btn.contains(e.target)) {
    panel.hidden = true;
    btn.setAttribute("aria-expanded", "false");
  }
});

document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const panel = document.getElementById("learnNotifyPanel");
  const btn = document.getElementById("learnNotifyBtn");
  if (panel && !panel.hidden && btn) {
    panel.hidden = true;
    btn.setAttribute("aria-expanded", "false");
    btn.focus();
  }
});
