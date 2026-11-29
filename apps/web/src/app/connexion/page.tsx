"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ApiError } from "@/lib/api";
import { useSession } from "@/lib/session";

/** N'accepte qu'un chemin interne comme page de retour : pas de redirection vers un autre site. */
function safeNext(value: string | null): string {
  return value && value.startsWith("/") && !value.startsWith("//") ? value : "/campus";
}

function LoginForm() {
  const { login } = useSession();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("suite"));
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError(null);
    try {
      await login(String(form.get("email")), String(form.get("password")));
      router.push(next);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Connexion impossible pour l'instant.");
      setPending(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="mt-8 space-y-4">
      <label className="block">
        <span className="text-sm font-medium">Adresse e-mail</span>
        <input name="email" type="email" required autoComplete="email" className="field" />
      </label>
      <label className="block">
        <span className="text-sm font-medium">Mot de passe</span>
        <input name="password" type="password" required autoComplete="current-password" className="field" />
      </label>
      {error && (
        <p role="alert" className="rounded-md bg-red-500/10 px-3 py-2 text-sm text-red-700 dark:text-red-300">
          {error}
        </p>
      )}
      <button type="submit" disabled={pending} className="btn-primary w-full">
        {pending ? "Connexion…" : "Se connecter"}
      </button>
      <p className="text-center text-sm">
        <Link href="/mot-de-passe-oublie" className="text-muted underline hover:text-foreground">
          Mot de passe oublié ?
        </Link>
      </p>
      <p className="text-center text-sm text-muted">
        Pas encore de compte ?{" "}
        <Link href={`/inscription?suite=${encodeURIComponent(next)}`} className="text-brand underline">
          Créer un compte
        </Link>
      </p>
    </form>
  );
}

export default function ConnexionPage() {
  return (
    <div className="mx-auto max-w-sm px-4 py-16">
      <h1 className="text-2xl font-semibold">Connexion</h1>
      <p className="mt-2 text-sm text-muted">Retrouvez vos labs et votre progression.</p>
      <Suspense>
        <LoginForm />
      </Suspense>
    </div>
  );
}
