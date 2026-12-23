/* CairoAir app shell: install once, then open with no connection. */
const CACHE = "cairoair-v1";
const SHELL = [
  "/app/",
  "/app/mobile.css",
  "/app/mobile.js",
  "/app/manifest.webmanifest",
  "/fonts/NotoSansArabic-Regular.ttf",
  "/fonts/NotoSansArabic-Bold.ttf",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.pathname === "/api/brief") {
    // network first, keep the last good answer, fall back to it offline
    event.respondWith(
      fetch(event.request)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put("/api/brief", copy));
          return res;
        })
        .catch(() => caches.match("/api/brief"))
    );
    return;
  }
  event.respondWith(
    caches.match(event.request).then((hit) => hit || fetch(event.request).then((res) => {
      const copy = res.clone();
      caches.open(CACHE).then((c) => c.put(event.request, copy));
      return res;
    }).catch(() => caches.match("/app/")))
  );
});
