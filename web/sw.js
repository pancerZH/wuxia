// Service Worker for 文字武侠 (offline play + fresh updates when online).
// Scope is web/ (e.g. https://wenzhe.one/wuxia/ or http://localhost:8000/).

const CACHE = "wuxia-offline-v1";

const SHELL = [
  "./",
  "./index.html",
  "./style.css",
  "./manifest.webmanifest",
  "./js/ui/app.js",
  "./js/ui/menus.js",
  "./js/engine/combat.js",
  "./js/engine/commands.js",
  "./js/engine/game.js",
  "./js/engine/model.js",
  "./js/engine/py.js",
  "./js/engine/skills.js",
  "./js/engine/text.js",
];

const IMG_RE = /\.(webp|png|jpe?g|gif|svg|ico)$/i;

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => Promise.allSettled(SHELL.map((u) => cache.add(new URL(u, self.registration.scope)))))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

async function cacheUrls(urls) {
  const cache = await caches.open(CACHE);
  const origin = self.location.origin;
  const unique = [...new Set(urls.filter((u) => typeof u === "string"))];
  await Promise.allSettled(unique.map(async (raw) => {
    const url = new URL(raw, self.registration.scope);
    if (url.origin !== origin) return;
    const isImg = IMG_RE.test(url.pathname);
    if (isImg && await cache.match(url, { ignoreSearch: true })) return;
    const res = await fetch(url, { cache: "no-cache" });
    if (res.ok) await cache.put(url, res);
  }));
}

self.addEventListener("message", (event) => {
  const msg = event.data;
  if (msg?.type === "PRECACHE" && Array.isArray(msg.urls)) {
    event.waitUntil(cacheUrls(msg.urls));
  }
});

async function networkFirst(request) {
  const cache = await caches.open(CACHE);
  try {
    const res = await fetch(request);
    if (res.ok) cache.put(request, res.clone());
    return res;
  } catch {
    const cached = await cache.match(request, { ignoreSearch: true });
    if (cached) return cached;
    if (request.mode === "navigate") {
      const url = new URL(request.url);
      if (url.pathname.endsWith("/")) {
        const idx = await cache.match(new URL("index.html", url), { ignoreSearch: true });
        if (idx) return idx;
      }
    }
    throw new Error("offline and not cached");
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(CACHE);
  const cached = await cache.match(request, { ignoreSearch: true });
  if (cached) return cached;
  const res = await fetch(request);
  if (res.ok) cache.put(request, res.clone());
  return res;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  event.respondWith(IMG_RE.test(url.pathname) ? cacheFirst(request) : networkFirst(request));
});
