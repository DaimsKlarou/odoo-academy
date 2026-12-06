"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api";
import { AVATAR_ACCEPT, AvatarError, prepareAvatar } from "@/lib/avatar";

type Props = {
  /** Reçoit la photo prête à envoyer (recadrée, 256 px), ou `null` quand la personne la retire. */
  onPick: (photo: Blob | null) => void | Promise<void>;
  /** Ce qui s'affiche tant qu'aucune photo n'a été choisie ici. */
  placeholder: React.ReactNode;
  label?: string;
  /** Inscription : montre la photo choisie, avec « Retirer ». Réglages : la page montre déjà la photo enregistrée. */
  showPreview?: boolean;
  disabled?: boolean;
};

export function AvatarPicker({ onPick, placeholder, label = "Choisir une photo", showPreview = true, disabled }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Libère l'aperçu précédent à chaque changement et au démontage.
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview);
    },
    [preview],
  );

  async function onChange(event: React.ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    input.value = ""; // permet de rechoisir le même fichier
    if (!file) return;
    setError(null);
    setBusy(true);
    try {
      const photo = await prepareAvatar(file);
      await onPick(photo);
      if (showPreview) setPreview(URL.createObjectURL(photo));
    } catch (e) {
      setError(e instanceof AvatarError || e instanceof ApiError ? e.message : "La photo n'a pas pu être enregistrée.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex items-center gap-4">
      <div className="shrink-0">
        {preview ? (
          // eslint-disable-next-line @next/next/no-img-element -- aperçu local (blob:), rien à optimiser
          <img src={preview} alt="Aperçu de la photo choisie" width={72} height={72} className="h-[72px] w-[72px] rounded-full object-cover" />
        ) : (
          placeholder
        )}
      </div>
      <div className="min-w-0">
        <input ref={inputRef} type="file" accept={AVATAR_ACCEPT} hidden onChange={onChange} />
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="btn-secondary px-3 py-2 text-sm"
            disabled={disabled || busy}
            onClick={() => inputRef.current?.click()}
          >
            {busy ? "Préparation…" : label}
          </button>
          {showPreview && preview && (
            <button
              type="button"
              className="text-sm text-muted underline hover:text-foreground"
              onClick={() => {
                setPreview(null);
                void onPick(null);
              }}
            >
              Retirer
            </button>
          )}
        </div>
        <p className="mt-1.5 text-xs text-muted">JPEG, PNG ou WebP. Elle est recadrée en carré.</p>
        {error && (
          <p role="alert" className="mt-1.5 text-xs text-bad">
            {error}
          </p>
        )}
      </div>
    </div>
  );
}
