/* Service worker de l'appli installée : réseau d'abord, donc toujours le col du jour à jour ;
   sans connexion, la dernière version vue du site (jeu, fiches déjà ouvertes). Chrome l'exige aussi pour proposer l'installation. */
const CACHE = "cdj";
const BASE = ["/", "/carnet.js", "/app.js", "/data/cols.json", "/data/calendrier.json", "/data/noms-cols.json", "/favicon.svg",
  "/fonts/barlow-400.woff2", "/fonts/barlow-600.woff2", "/fonts/barlow-700.woff2", "/fonts/barlow-condensed-700.woff2", "/fonts/barlow-condensed-800-italic.woff2"];

self.addEventListener("install", e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(BASE)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(Promise.all([self.clients.claim(), self.registration.navigationPreload?.enable()])));

self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.method !== "GET" || new URL(r.url).origin !== location.origin) return;
  e.respondWith((async () => {
    try {
      const res = (r.mode === "navigate" && await e.preloadResponse) || await fetch(r);
      if (res.ok && !res.redirected) { const copie = res.clone(); e.waitUntil(caches.open(CACHE).then(c => c.put(r, copie))); }
      return res;
    } catch (err) {
      return await caches.match(r, {ignoreSearch: true}) || Response.error();
    }
  })());
});
