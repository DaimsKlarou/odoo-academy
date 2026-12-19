/*
 * Service worker de Kairos Académie.
 * Volontairement minimal : il n'affiche qu'une page « hors ligne » quand le réseau manque.
 * Il ne met JAMAIS en cache les pages de l'apprenant ni les réponses d'API : un appareil
 * partagé ne doit pas révéler la progression ou les données d'un autre apprenant.
 */
const CACHE = "academy-shell-v2"; // v2 : nouvelles icônes Kairos Académie
const OFFLINE_URL = "/hors-ligne";
const PRECACHE = [OFFLINE_URL, "/icons/icon-192.png", "/icons/icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  // Seules les navigations (chargement d'une page) sont gérées, et seulement en cas d'échec réseau.
  if (event.request.mode !== "navigate") return;
  event.respondWith(
    fetch(event.request).catch(() => caches.match(OFFLINE_URL)),
  );
});
