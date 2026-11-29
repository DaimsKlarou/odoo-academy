import type { Metadata } from "next";

export const metadata: Metadata = { title: "Hors ligne", robots: { index: false } };

/** Page servie par le service worker quand le réseau est indisponible. */
export default function HorsLignePage() {
  return (
    <div className="mx-auto max-w-md px-4 py-24 text-center">
      <h1 className="text-2xl font-semibold">Vous êtes hors ligne</h1>
      <p className="mt-3 text-muted">
        Les exercices s&apos;exécutent sur de vraies instances Odoo et demandent une connexion. Reconnectez-vous pour
        reprendre là où vous en étiez.
      </p>
    </div>
  );
}
