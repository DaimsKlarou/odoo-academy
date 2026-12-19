/**
 * Communauté côté navigateur : types des réponses de l'API (membres, connexions, messagerie, publications),
 * envoi d'images et petites aides d'affichage. Utilisé par app/messagerie, app/membres et app/fiches.
 */

import { api } from "@/lib/api";

/** Ce que les autres voient d'une personne : jamais le nom ni l'e-mail. */
export type Member = {
  pseudo: string;
  avatar_version: number;
  grade: number;
  grade_titre: string;
  equipe: boolean;
};

export type Relation =
  | { etat: "moi" | "aucune" }
  | { etat: "envoyee" | "recue"; demande_id: number }
  | { etat: "connecte"; conversation_id: number | null };

export type MemberRow = Member & { relation: Relation };

export type Profile = Member & {
  bio: string | null;
  xp: number;
  membre_depuis: string;
  accepte_demandes: boolean;
  relation: Relation;
  connexions: number;
  publications: number;
  vitrine: {
    points: number;
    medailles: { lab: string; titre: string; odoo_version: string; metal: string }[];
    trophees: { code: string; label: string; obtenu: boolean }[];
    certificats: { numero: string; grade_titre: string; mention: string }[];
    modules_valides: string[];
    lecons_validees: number;
  };
};

export type Link = { id: number; membre: Member; message: string | null; at: string };
export type Connections = { connexions: Link[]; recues: Link[]; envoyees: Link[]; bloques: Member[] };

export type ConversationSummary = {
  id: number;
  type: "prive" | "groupe" | "grade";
  titre: string;
  icone: string | null;
  categorie: string | null;
  autre: Member | null;
  dernier: { extrait: string | null; auteur: string | null; moi: boolean; at: string } | null;
  non_lus: number;
  fond: string | null;
  activite: string;
};

export type Card = {
  type: "challenge" | "offre" | "defi";
  titre: string;
  description: string;
  echeance: string | null;
  lien: string | null;
  participants: number;
  moi_participe: boolean;
};

export type ChatMessage = {
  id: number;
  auteur: Member | null;
  moi: boolean;
  body: string;
  image: { id: string; largeur: number; hauteur: number } | null;
  reponse: { id: number; auteur: string | null; extrait: string } | null;
  carte: Card | null;
  reactions: { emoji: string; n: number; moi: boolean }[];
  at: string;
  masque: boolean;
  supprime: boolean;
};

export type ConversationHeader = {
  id: number;
  type: ConversationSummary["type"];
  titre: string;
  description: string | null;
  icone: string | null;
  categorie: string | null;
  annonce: boolean;
  autre: Member | null;
  membres: number;
  fond: string | null;
  animateur: boolean;
  ecriture_bloquee: string | null;
  lu_par_autre: number | null;
  dernier_lu: number;
};

export type ConversationData = { conversation: ConversationHeader; messages: ChatMessage[]; plus_anciens: boolean };

export type PostCard = {
  id: string;
  titre: string;
  extrait: string;
  couverture: string | null;
  module: string | null;
  type: string;
  auteur: Member | null;
  publiee: boolean;
  masquee: boolean;
  at: string;
  modifiee: string;
  lecture_min: number;
  reactions: number;
  commentaires: number;
  enregistree: boolean;
  ma_reaction: string | null;
  moi: boolean;
};

export type Post = PostCard & {
  content: Record<string, unknown>;
  detail_reactions: { emoji: string; n: number }[];
  equipe: boolean;
};

export type Comment = {
  id: number;
  parent_id: number | null;
  auteur: Member | null;
  body: string;
  at: string;
  moi: boolean;
  supprime: boolean;
  masque: boolean;
};

export const POST_TYPES: Record<string, { label: string; icon: string }> = {
  astuce: { label: "Astuce", icon: "💡" },
  retour: { label: "Retour d'expérience", icon: "🧭" },
  question: { label: "Question", icon: "❓" },
  opportunite: { label: "Opportunité", icon: "💼" },
};

export const CARD_TYPES: Record<Card["type"], { label: string; icon: string; action: string }> = {
  challenge: { label: "Challenge", icon: "🏁", action: "Je participe" },
  offre: { label: "Offre", icon: "💼", action: "Je postule" },
  defi: { label: "Défi", icon: "⚔️", action: "Je relève le défi" },
};

export const REACTIONS = ["👍", "❤️", "😂", "😮", "🙏", "👏"];

export const mediaUrl = (id: string) => `/backend/medias/${id}`;

const MEDIA_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

/** Envoie une image (le serveur la vérifie et la réencode). Renvoie son identifiant et sa taille. */
export async function uploadMedia(file: File, usage: "message" | "publication") {
  if (!MEDIA_TYPES.has(file.type)) throw new Error("Choisissez une image JPEG, PNG ou WebP.");
  if (file.size > 5 * 1024 * 1024) throw new Error("Image trop lourde (5 Mo maximum).");
  return api<{ id: string; largeur: number; hauteur: number }>(`/medias?usage=${usage}`, { method: "POST", body: file });
}

/** Ouvre le sélecteur de fichiers du système et renvoie l'image choisie (ou null). */
export function pickImage(): Promise<File | null> {
  return new Promise((resolve) => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = "image/jpeg,image/png,image/webp";
    input.onchange = () => resolve(input.files?.[0] ?? null);
    input.oncancel = () => resolve(null);
    input.click();
  });
}

/** « 14:32 », « Hier », « lun. », « 12/11/2026 » : comme la liste des discussions de WhatsApp. */
export function shortWhen(iso: string, now = new Date()): string {
  const date = new Date(iso);
  const day = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const diff = Math.round((day(now) - day(date)) / 86_400_000);
  if (diff === 0) return date.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  if (diff === 1) return "Hier";
  if (diff < 7) return date.toLocaleDateString("fr-FR", { weekday: "short" });
  return date.toLocaleDateString("fr-FR");
}

export function timeOf(iso: string): string {
  return new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

export function dayLabel(iso: string, now = new Date()): string {
  const label = shortWhen(iso, now);
  if (label.includes(":")) return "Aujourd'hui";
  if (label === "Hier") return label;
  return new Date(iso).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });
}

export function relativeWhen(iso: string, now = new Date()): string {
  const minutes = Math.round((now.getTime() - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return "à l'instant";
  if (minutes < 60) return `il y a ${minutes} min`;
  if (minutes < 24 * 60) return `il y a ${Math.round(minutes / 60)} h`;
  return new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" });
}

/** Titres des grades (mêmes libellés que l'API, app/domain/grades.py). */
export const GRADE_TITLES = ["Étudiant", "Stagiaire Odoo", "Consultant fonctionnel junior", "Développeur Odoo junior",
  "Consultant-développeur confirmé", "Expert technique", "Ingénieur DevOps Odoo", "Responsable SI"]; // prettier-ignore

export const GROUP_CATEGORIES: Record<string, { label: string; icon: string }> = {
  challenge: { label: "Challenges", icon: "🏁" },
  offres: { label: "Offres", icon: "💼" },
  defis: { label: "Défis", icon: "⚔️" },
  libre: { label: "Discussion libre", icon: "💬" },
};

export const isStaff = (role: string | undefined) => role === "mentor" || role === "formateur" || role === "admin";
