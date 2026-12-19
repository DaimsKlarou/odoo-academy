"use client";

/** Fenêtre de signalement (message, publication, commentaire, membre) : un motif court, envoyé à l'équipe. */

import { useState } from "react";
import { api } from "@/lib/api";

type Props = { path: string; what: string; onClose: (sent: boolean) => void };

export function ReportDialog({ path, what, onClose }: Props) {
  const [motif, setMotif] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function send() {
    setBusy(true);
    setError(null);
    try {
      await api(path, { method: "POST", body: { motif: motif.trim() } });
      onClose(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Le signalement a échoué.");
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label={`Signaler ${what}`}>
      <div className="panel w-full max-w-sm p-5 shadow-2xl">
        <h2 className="font-display text-lg font-semibold">Signaler {what}</h2>
        <p className="mt-1 text-sm text-muted">L&apos;équipe pédagogique examinera votre signalement. La personne n&apos;est pas prévenue.</p>
        <label className="mt-4 block text-sm font-medium">
          Motif
          <textarea
            className="field min-h-24"
            maxLength={280}
            value={motif}
            onChange={(e) => setMotif(e.target.value)}
            placeholder="Propos blessants, spam, contenu hors sujet…"
            autoFocus
          />
        </label>
        {error && <p className="mt-2 text-sm text-bad">{error}</p>}
        <div className="mt-4 flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={() => onClose(false)}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={busy || motif.trim().length < 3} onClick={send}>
            Signaler
          </button>
        </div>
      </div>
    </div>
  );
}
