"use client";

import { useEffect } from "react";

/** Enregistre le service worker en production uniquement (en développement, il gênerait le rechargement à chaud). */
export function ServiceWorkerRegister() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      // Sans service worker, l'application fonctionne normalement : rien à signaler à l'utilisateur.
    });
  }, []);
  return null;
}
