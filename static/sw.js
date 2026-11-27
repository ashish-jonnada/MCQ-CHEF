const CACHE_NAME = "mcq-chef-shell-v11";
const SHELL_ASSETS = [
  "/",
  "/static/css/style.css?v=15",
  "/static/js/app.js?v=15",
  "/static/js/quiz.js?v=11",
  "/static/js/tools.js?v=8",
  "/static/js/analytics.js?v=2",
  "/static/js/pwa.js?v=2",
  "/manifest.webmanifest",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS))
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key !== CACHE_NAME)
            .map((oldKey) => caches.delete(oldKey))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);

  // Only handle same-origin GET requests
  if (event.request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  // NEVER cache API routes (exam answers, sessions, questions, PDFs)
  if (url.pathname.startsWith("/api/")) {
    event.respondWith(
      fetch(event.request).catch(
        () =>
          new Response(
            JSON.stringify({
              error: "You are offline. Server connectivity is required.",
              offline: true
            }),
            {
              status: 503,
              headers: { "Content-Type": "application/json" }
            }
          )
      )
    );
    return;
  }

  // Navigation requests: network-first, fallback to cached app shell
  if (event.request.mode === "navigate") {
    event.respondWith(
      fetch(event.request).catch(() => caches.match("/"))
    );
    return;
  }

  // Static shell assets: cache-first with network fallback
  event.respondWith(
    caches.match(event.request).then((cached) => cached || fetch(event.request))
  );
});
