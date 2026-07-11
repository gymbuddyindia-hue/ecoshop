/* Eco-Shop service worker. Served from the site root so its scope is "/".
   Network-first for the app shell (so updates land immediately), with a cache
   fallback for offline. API calls always go to the network (never cached). */
const CACHE = 'ecoshop-shell-v1';

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // Never cache the API or the service worker itself.
  if (url.pathname.startsWith('/api/') || url.pathname === '/sw.js') return;

  event.respondWith(
    fetch(req)
      .then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        return res;
      })
      .catch(() =>
        caches.match(req).then((hit) => hit || caches.match('/')),
      ),
  );
});
