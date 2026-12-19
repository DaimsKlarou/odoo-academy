"use client";

import { useState } from "react";
import { api, type User } from "@/lib/api";
import { useSession } from "@/lib/session";

/** Écrire suppose un pseudo : c'est lui (jamais le nom) que voient les autres membres. */
export function PseudoGate({ children }: { children: React.ReactNode }) {
  const { user, setUser } = useSession();
  const [pseudo, setPseudo] = useState("");
  const [error, setError] = useState<string | null>(null);
  if (!user || user.pseudo) return <>{children}</>;

  async function save() {
    setError(null);
    try {
      setUser(await api<User>("/me/preferences", { method: "PATCH", body: { pseudo: pseudo.trim() } }));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Pseudo refusé.");
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <div className="panel p-6">
        <h1 className="font-display text-xl font-semibold">Choisissez votre pseudo</h1>
        <p className="mt-2 text-sm text-muted">
          Dans la messagerie, les groupes et les publications, les autres membres voient votre pseudo, votre photo, votre grade et votre bio — jamais votre
          nom ni votre e-mail.
        </p>
        <form
          className="mt-4"
          onSubmit={(e) => {
            e.preventDefault();
            save();
          }}
        >
          <label className="block text-sm font-medium">
            Pseudo (3 à 24 caractères : lettres, chiffres, point, tiret, souligné)
            <input className="field" value={pseudo} onChange={(e) => setPseudo(e.target.value)} maxLength={24} autoFocus />
          </label>
          {error && <p className="mt-2 text-sm text-bad">{error}</p>}
          <button type="submit" className="btn-primary mt-4 w-full" disabled={pseudo.trim().length < 3}>
            Continuer
          </button>
        </form>
      </div>
    </div>
  );
}
