"use client";

import { useState } from "react";
import type { User } from "@/lib/api";

// Couleurs assez sombres pour que les initiales blanches restent lisibles (contraste d'au moins 4,5 : 1).
const COLORS = ["#714b67", "#0f6b70", "#9a4a07", "#1d4fb3", "#0b7a52", "#6d3fc4", "#a8321f", "#475569"];

function colorOf(id: string): string {
  let hash = 0;
  for (const char of id) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return COLORS[hash % COLORS.length];
}

function initialsOf(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  const letters = words.length > 1 ? words[0][0] + words[words.length - 1][0] : (words[0] ?? "?").slice(0, 2);
  return letters.toUpperCase();
}

type Props = {
  user: Pick<User, "id" | "display_name" | "avatar_version">;
  /** Côté du cercle, en pixels. */
  size?: number;
  className?: string;
};

/**
 * Photo de profil, ou initiales sur fond coloré tant qu'il n'y a pas de photo (ou si elle ne se charge pas).
 * Décoratif : le nom de la personne est toujours écrit à côté, donc l'image n'a pas de texte alternatif.
 */
export function UserAvatar({ user, size = 36, className = "" }: Props) {
  const [failedVersion, setFailedVersion] = useState<number | null>(null);
  const showPhoto = user.avatar_version > 0 && failedVersion !== user.avatar_version;
  const box = { width: size, height: size };

  if (showPhoto) {
    return (
      // eslint-disable-next-line @next/next/no-img-element -- photo privée servie avec le cookie de session : l'optimiseur de Next ne peut pas la lire
      <img
        // Le numéro de version change à chaque nouvelle photo : l'URL change, le navigateur la recharge.
        src={`/backend/me/avatar?v=${user.avatar_version}`}
        alt=""
        {...box}
        onError={() => setFailedVersion(user.avatar_version)}
        className={`shrink-0 rounded-full object-cover ${className}`}
      />
    );
  }
  return (
    <span
      aria-hidden
      style={{ ...box, backgroundColor: colorOf(user.id), fontSize: Math.round(size * 0.4) }}
      className={`inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-white select-none ${className}`}
    >
      {initialsOf(user.display_name)}
    </span>
  );
}
