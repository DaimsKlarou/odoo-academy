"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { AuthShell, PasswordField } from "@/components/auth-shell";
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
    <form onSubmit={onSubmit} className="mt-8 space-y-5">
      <label className="block">
        <span className="text-sm font-semibold">Adresse e-mail</span>
        <input name="email" type="email" required autoComplete="email" className="field" />
      </label>
      <PasswordField
        label="Mot de passe"
        name="password"
        autoComplete="current-password"
        action={
          <Link href="/mot-de-passe-oublie" className="text-xs font-medium text-brand hover:underline">
            Mot de passe oublié ?
          </Link>
        }
      />
      {error && (
        <p role="alert" className="rounded-xl bg-bad/10 px-3 py-2 text-sm text-bad">
          {error}
        </p>
      )}
      <button type="submit" disabled={pending} className="btn-primary w-full py-3 text-base">
        {pending ? "Connexion…" : "Se connecter"}
      </button>
    </form>
  );
}

function Screen() {
  const next = safeNext(useSearchParams().get("suite"));
  return (
    <AuthShell
      active="connexion"
      next={next}
      title="Bon retour"
      subtitle="Connectez-vous pour reprendre là où vous vous êtes arrêté."
    >
      <LoginForm />
    </AuthShell>
  );
}

export default function ConnexionPage() {
  return (
    <Suspense>
      <Screen />
    </Suspense>
  );
}
