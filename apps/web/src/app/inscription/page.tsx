"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ApiError } from "@/lib/api";
import { useSession } from "@/lib/session";

function safeNext(value: string | null): string {
  return value && value.startsWith("/") && !value.startsWith("//") && value !== "/labs" ? value : "/bienvenue";
}

function RegisterForm() {
  const { register } = useSession();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("suite"));
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password"));
    if (password !== String(form.get("confirm"))) {
      setError("Les deux mots de passe ne correspondent pas.");
      return;
    }
    setPending(true);
    setError(null);
    try {
      await register(String(form.get("email")), password, String(form.get("name")));
      router.push(next);
    } catch (err) {
      // Même message que l'adresse existe ou non (l'API ne révèle pas les comptes existants).
      setError(
        err instanceof ApiError && err.status !== 401 ? err.message : "Ce compte ne peut pas être créé ou ouvert.",
      );
      setPending(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-8 space-y-4">
      <label className="block">
        <span className="text-sm font-medium">Nom affiché</span>
        <input name="name" required minLength={2} maxLength={80} autoComplete="nickname" className="field" />
      </label>
      <label className="block">
        <span className="text-sm font-medium">Adresse e-mail</span>
        <input name="email" type="email" required autoComplete="email" className="field" />
      </label>
      <label className="block">
        <span className="text-sm font-medium">Mot de passe</span>
        <input
          name="password"
          type="password"
          required
          minLength={12}
          maxLength={128}
          autoComplete="new-password"
          className="field"
        />
        <span className="mt-1 block text-xs text-muted">12 caractères minimum.</span>
      </label>
      <label className="block">
        <span className="text-sm font-medium">Confirmer le mot de passe</span>
        <input name="confirm" type="password" required autoComplete="new-password" className="field" />
      </label>
      {error && (
        <p role="alert" className="rounded-md bg-red-500/10 px-3 py-2 text-sm text-red-700 dark:text-red-300">
          {error}
        </p>
      )}
      <button type="submit" disabled={pending} className="btn-primary w-full">
        {pending ? "Création…" : "Créer mon compte"}
      </button>
      <p className="text-center text-sm text-muted">
        Déjà inscrit ?{" "}
        <Link href={`/connexion?suite=${encodeURIComponent(next)}`} className="text-brand underline">
          Se connecter
        </Link>
      </p>
    </form>
  );
}

export default function InscriptionPage() {
  return (
    <div className="mx-auto max-w-sm px-4 py-16">
      <h1 className="text-2xl font-semibold">Créer un compte</h1>
      <p className="mt-2 text-sm text-muted">Gratuit. Votre progression est enregistrée sur tous vos appareils.</p>
      <Suspense>
        <RegisterForm />
      </Suspense>
    </div>
  );
}
