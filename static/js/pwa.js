const pwaState = {
  deferredPrompt: null,
  waitingWorker: null,
  registration: null,
};

const pwaEls = {
  installAppBtn: document.getElementById("installAppBtn"),
  offlineBanner: document.getElementById("offlineBanner"),
  retryConnectionBtn: document.getElementById("retryConnectionBtn"),
  updateBanner: document.getElementById("updateBanner"),
  applyUpdateBtn: document.getElementById("applyUpdateBtn"),
};

function isStandaloneMode() {
  return (
    window.matchMedia("(display-mode: standalone)").matches ||
    window.navigator.standalone === true
  );
}

function updateOnlineStatusUI() {
  if (!pwaEls.offlineBanner) return;
  pwaEls.offlineBanner.hidden = navigator.onLine;
}

function isExamActive() {
  const examView = document.getElementById("examView");
  return Boolean(examView && !examView.hidden);
}

function promptUpdateIfSafe(worker) {
  pwaState.waitingWorker = worker;
  if (!pwaEls.updateBanner) return;
  // Never interrupt an active Exam Mode session
  if (isExamActive()) return;
  pwaEls.updateBanner.hidden = false;
}

window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  if (isStandaloneMode()) return;
  pwaState.deferredPrompt = e;
  if (pwaEls.installAppBtn) {
    pwaEls.installAppBtn.hidden = false;
  }
});

window.addEventListener("appinstalled", () => {
  pwaState.deferredPrompt = null;
  if (pwaEls.installAppBtn) {
    pwaEls.installAppBtn.hidden = true;
  }
});

if (pwaEls.installAppBtn) {
  pwaEls.installAppBtn.addEventListener("click", async () => {
    if (!pwaState.deferredPrompt) return;
    pwaState.deferredPrompt.prompt();
    await pwaState.deferredPrompt.userChoice;
    pwaState.deferredPrompt = null;
    pwaEls.installAppBtn.hidden = true;
  });
}

if (pwaEls.retryConnectionBtn) {
  pwaEls.retryConnectionBtn.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/pdfs", { cache: "no-store" });
      if (res.ok) {
        if (pwaEls.offlineBanner) pwaEls.offlineBanner.hidden = true;
        if (typeof window.loadPdfs === "function") window.loadPdfs();
      }
    } catch (err) {
      if (pwaEls.offlineBanner) pwaEls.offlineBanner.hidden = false;
    }
  });
}

if (pwaEls.applyUpdateBtn) {
  pwaEls.applyUpdateBtn.addEventListener("click", () => {
    if (pwaState.waitingWorker) {
      pwaState.waitingWorker.postMessage({ type: "SKIP_WAITING" });
    }
  });
}

window.addEventListener("online", updateOnlineStatusUI);
window.addEventListener("offline", updateOnlineStatusUI);
updateOnlineStatusUI();

if ("serviceWorker" in navigator) {
  window.addEventListener("load", async () => {
    try {
      const reg = await navigator.serviceWorker.register("/sw.js");
      pwaState.registration = reg;

      if (reg.waiting) {
        promptUpdateIfSafe(reg.waiting);
      }

      reg.addEventListener("updatefound", () => {
        const newWorker = reg.installing;
        if (!newWorker) return;
        newWorker.addEventListener("statechange", () => {
          if (newWorker.state === "installed" && navigator.serviceWorker.controller) {
            promptUpdateIfSafe(newWorker);
          }
        });
      });

      let refreshing = false;
      navigator.serviceWorker.addEventListener("controllerchange", () => {
        if (refreshing) return;
        if (isExamActive()) return;
        refreshing = true;
        window.location.reload();
      });
    } catch (err) {
      // Service worker registration failed (e.g. non-secure origin)
    }
  });
}

window.checkDeferredAppUpdate = function checkDeferredAppUpdate() {
  if (pwaState.waitingWorker && !isExamActive() && pwaEls.updateBanner) {
    pwaEls.updateBanner.hidden = false;
  }
};
