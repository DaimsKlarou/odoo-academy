"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ApiError, api } from "@/lib/api";

function ResetForm() {
  const token = useSearchParams().get("jeton") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (password !== confirm) return setError("Les deux mots de passe ne correspondent pas.");
    try {
      await api("/auth/reinitialiser", { method: "POST", body: { token, new_password: password } });
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Réinitialisation impossible.");
    }
  }

  if (done) {
    return (
      <p className="mt-6 text-sm">
        Mot de passe modifié.{" "}
        <Link href="/connexion" className="text-brand underline">
          Connectez-vous
        </Link>
        .
      </p>
    );
  }
  return (
    <form className="mt-6 space-y-4" onSubmit={submit}>
      <label className="block text-sm">
        Nouveau mot de passe (12 caractères minimum)
        <input className="field" type="password" minLength={12} required autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </label>
      <label className="block text-sm">
        Confirmation
        <input className="field" type="password" minLength={12} required autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      </label>
      {error && <p className="text-sm text-bad">{error}</p>}
      <button type="submit" className="btn-primary w-full" disabled={!token}>
        Enregistrer
      </button>
      {!token && <p className="text-sm text-bad">Lien incomplet : ouvrez le lien reçu par e-mail.</p>}
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <h1 className="text-2xl font-semibold">Nouveau mot de passe</h1>
      <Suspense fallback={<p className="mt-6 text-sm text-muted">Chargement…</p>}>
        <ResetForm />
      </Suspense>
    </div>
  );
}
