"use client";

import { CameraIcon } from "@heroicons/react/24/outline";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { AuthShell, PasswordField } from "@/components/auth-shell";
import { AvatarPicker } from "@/components/avatar-picker";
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
  const [photo, setPhoto] = useState<Blob | null>(null); // facultative : envoyée juste après la création du compte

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
      await register(String(form.get("email")), password, String(form.get("name")), photo);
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
    <form onSubmit={onSubmit} className="mt-8 space-y-5">
      <label className="block">
        <span className="text-sm font-semibold">Nom affiché</span>
        <input name="name" required minLength={2} maxLength={80} autoComplete="nickname" className="field" />
      </label>
      <label className="block">
        <span className="text-sm font-semibold">Adresse e-mail</span>
        <input name="email" type="email" required autoComplete="email" className="field" />
      </label>
      <PasswordField
        label="Mot de passe"
        name="password"
        autoComplete="new-password"
        minLength={12}
        hint="12 caractères minimum."
      />
      <PasswordField label="Confirmer le mot de passe" name="confirm" autoComplete="new-password" minLength={12} />
      <div>
        <span className="text-sm font-semibold">
          Photo de profil <span className="font-normal text-muted">(facultatif)</span>
        </span>
        <div className="mt-2">
          <AvatarPicker
            onPick={setPhoto}
            disabled={pending}
            label="Ajouter une photo"
            placeholder={
              <span
                aria-hidden
                className="flex h-[72px] w-[72px] items-center justify-center rounded-full border-2 border-dashed border-border text-muted"
              >
                <CameraIcon className="h-7 w-7" />
              </span>
            }
          />
        </div>
      </div>
      {error && (
        <p role="alert" className="rounded-xl bg-bad/10 px-3 py-2 text-sm text-bad">
          {error}
        </p>
      )}
      <button type="submit" disabled={pending} className="btn-primary w-full py-3 text-base">
        {pending ? "Création…" : "Créer mon compte"}
      </button>
    </form>
  );
}

function Screen() {
  const next = safeNext(useSearchParams().get("suite"));
  return (
    <AuthShell
      active="inscription"
      next={next}
      title="Créer un compte"
      subtitle="Gratuit. Votre progression est enregistrée sur tous vos appareils."
    >
      <RegisterForm />
    </AuthShell>
  );
}

export default function InscriptionPage() {
  return (
    <Suspense>
      <Screen />
    </Suspense>
  );
}
