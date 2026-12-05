// Service Worker Zählerwechsel: Seite und Dateien kommen immer zuerst frisch vom Server (ohne den 10-Minuten-Zwischenspeicher von GitHub Pages),
// der Cache dient nur als Offline-Fallback. Bei Änderungen am Verfahren die Versionsnummer erhöhen (zaehlerwechsel-v2 -> -v3).
const CACHE = 'zaehlerwechsel-v2';
const ASSETS = ["./", "./index.html", "./manifest.json", "./icon.svg", "./icon-180.png", "./icon-192.png", "./icon-512.png", "./icon-maskable-512.png"];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => Promise.all(ASSETS.map((a) => c.add(new Request(a, { cache: 'reload' })).catch(() => {})))));
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;            // Kartenkacheln, Adresssuche usw. gehen direkt ins Netz
  event.respondWith(
    fetch(req, { cache: 'no-cache' })
      .then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req, { ignoreSearch: true }).then((h) => h || caches.match('./index.html')))
  );
});
