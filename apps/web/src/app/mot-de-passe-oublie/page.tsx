"use client";

import Link from "next/link";
import { useState } from "react";
import { ApiError, api } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api<{ detail: string }>("/auth/mot-de-passe-oublie", { method: "POST", body: { email } });
      setMessage(r.detail);
    } catch (err) {
      setMessage(err instanceof ApiError ? err.message : "Demande impossible.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <h1 className="text-2xl font-semibold">Mot de passe oublié</h1>
      <p className="mt-2 text-sm text-muted">Indiquez votre adresse : un lien valable 30 minutes vous sera envoyé.</p>
      <form className="mt-6 space-y-4" onSubmit={submit}>
        <label className="block text-sm">
          Adresse e-mail
          <input className="field" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <button type="submit" className="btn-primary w-full" disabled={busy}>
          Envoyer le lien
        </button>
      </form>
      {message && <p className="mt-4 text-sm" role="status">{message}</p>}
      <Link href="/connexion" className="mt-6 inline-block text-sm text-brand underline">
        Retour à la connexion
      </Link>
    </div>
  );
}
