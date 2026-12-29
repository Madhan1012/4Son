/* 4Son PWA Service Worker
 * - Caches the app shell (index.html, manifest, icons) and hashed Vite /assets/*
 *   so 4Son is installable as a standalone web app and opens cleanly even when
 *   the host is temporarily sleeping or unreachable.
 * - NEVER caches /api/* requests so execution, submissions, and host health
 *   checks always reflect live host reachability.
 */

const CACHE_NAME = "4son-shell-v1";
const APP_SHELL_URLS = [
  "/",
  "/index.html",
  "/manifest.webmanifest",
  "/icon-192.png",
  "/icon-512.png",
  "/icon.svg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL_URLS))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k !== CACHE_NAME)
            .map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Never intercept or cache live API calls
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
    return;
  }

  // Navigation requests (SPA routes): network-first, fall back to cached app shell
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put("/index.html", copy));
          }
          return response;
        })
        .catch(async () => {
          const cached =
            (await caches.match("/index.html")) || (await caches.match("/"));
          if (cached) return cached;
          return new Response(
            "<!doctype html><html><body style='font-family:system-ui;background:#1a1a1a;color:#eff1f6;padding:2rem;text-align:center'><h1>4Son Host Unreachable</h1><p>Check that your Linux host is awake, Tailscale is connected, and <code>make serve-tailnet</code> is running.</p></body></html>",
            { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } }
          );
        })
    );
    return;
  }

  // Immutable content-hashed static bundles (/assets/*): cache-first
  if (url.pathname.startsWith("/assets/")) {
    event.respondWith(
      caches.match(request).then(
        (cached) =>
          cached ||
          fetch(request).then((response) => {
            if (response.ok) {
              const copy = response.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
            }
            return response;
          })
      )
    );
    return;
  }

  // Other same-origin static files (manifest, icons): stale-while-revalidate
  event.respondWith(
    caches.match(request).then((cached) => {
      const networkFetch = fetch(request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(() => cached || new Response("", { status: 503 }));
      return cached || networkFetch;
    })
  );
});
