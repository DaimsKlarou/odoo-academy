/**
 * Client de l'API Odoo Academy, servie sous /backend (même origine : cookies de session HttpOnly).
 *
 * - Le jeton CSRF est gardé en mémoire uniquement (jamais dans localStorage) et envoyé dans X-CSRF-Token
 *   pour toute requête qui modifie des données (règle 16).
 * - Sur une réponse 401, la session est rafraîchie une fois puis la requête est rejouée.
 */

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

let csrfToken: string | null = null;
let refreshing: Promise<boolean> | null = null;

export function setCsrfToken(token: string | null) {
  csrfToken = token;
}

type Options = { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown };

function send(path: string, { method = "GET", body }: Options): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json" };
  // Un fichier (Blob) part tel quel, avec son type ; tout le reste part en JSON.
  const raw = body instanceof Blob ? body : null;
  if (raw) headers["Content-Type"] = raw.type || "application/octet-stream";
  else if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET" && csrfToken) headers["X-CSRF-Token"] = csrfToken;
  return fetch(`/backend${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : (raw ?? JSON.stringify(body)),
    credentials: "same-origin",
    cache: "no-store",
  });
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) return "Certaines informations saisies ne sont pas valides.";
  } catch {
    // réponse sans corps JSON
  }
  return response.status >= 500 ? "Le service est momentanément indisponible." : "La demande a échoué.";
}

/** Rafraîchit la session (jeton d'accès de 15 min). Un seul rafraîchissement à la fois. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => {
    if (!csrfToken) {
      const recovered = await send("/auth/csrf", {});
      if (!recovered.ok) return false;
      csrfToken = (await recovered.json()).csrf_token;
    }
    const response = await send("/auth/refresh", { method: "POST" });
    if (!response.ok) return false;
    csrfToken = (await response.json()).csrf_token;
    return true;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  let response = await send(path, options);
  if (response.status === 401 && !path.startsWith("/auth/") && (await refreshSession())) {
    response = await send(path, options);
  }
  if (!response.ok) throw new ApiError(response.status, await errorMessage(response));
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

// --- Types des réponses de l'API ------------------------------------------------------------------------

export type User = {
  id: string;
  email: string;
  display_name: string;
  role: string;
  timezone: string;
  daily_goal_minutes: number;
  grade_level: number;
  xp: number;
  pseudo: string | null;
  leaderboard_opt_in: boolean;
  theme: "system" | "light" | "dark";
  reminder_hour: number | null;
  reduced_motion: boolean;
  /** 0 = pas de photo ; sinon change à chaque nouvelle photo (sert à renouveler l'image en cache). */
  avatar_version: number;
  /** Profil public : bio visible des autres membres (jamais le nom ni l'e-mail). */
  bio: string | null;
  accepts_connections: boolean;
  message_email: boolean;
  lab_lang: "fr_FR" | "en_US";
};

/** Notification de la cloche. `defi` est réservé aux défis entre utilisateurs (à venir). */
export type AppNotification = {
  id: number;
  kind: "grade" | "certificat" | "mention" | "defi" | (string & {});
  payload: Record<string, unknown>;
  created_at: string;
  read: boolean;
};

export type NotificationsState = { unread: number; items: AppNotification[] };

export type Ticket = {
  client: string;
  commune: string;
  interlocuteur: string;
  priorite: "P1" | "P2" | "P3";
  sla_minutes: number;
  message: string;
};

export type Lab = {
  id: string;
  module: string;
  niveau: string;
  titre: string;
  xp: number;
  ticket: Ticket;
  objectifs: string[];
  versions: string[];
  kind: "lab" | "aventure";
  aventure: {
    ville: number;
    points: number;
    temps_reference_minutes: number;
    detail: number;
    problemes: number;
    nb_indices: number;
  } | null;
  /** Présent pour les labs de développement : l'apprenant écrit du code dans l'onglet « Code ». */
  workspace: { modules: string[]; default_file: string | null } | null;
};

// --- Espace de code des labs (fichiers du module de l'apprenant) ----------------------------------------

export type WorkspaceFile = { path: string; size: number };

export type WorkspaceInfo = {
  modules: string[];
  default_file: string | null;
  files: WorkspaceFile[];
  max_file_kb: number;
  max_files: number;
  max_total_kb: number;
};

/** Résultat de « Appliquer » : `output` ne garde que les avertissements, erreurs et traces utiles. */
export type ApplyResult = { ok: boolean; seconds: number; summary: string; output: string[] };

export type CheckResult = { code: string; label: string; passed: boolean; detail: string };

export type LabSession = {
  id: string;
  lab_id: string;
  odoo_version: string;
  // « queued » : en file d'attente (plateforme pleine) ; « sleeping » : mis en veille faute de trafic (reprise en ~15 s).
  status: "queued" | "starting" | "running" | "sleeping" | "stopped" | "failed";
  phase: string | null;
  claimed: boolean;
  url: string | null;
  consultant: { login: string; password: string } | null;
  error: string | null;
  created_at: string;
  expires_at: string;
  completed_at: string | null;
  xp_awarded: number;
  last_attempt: { at: string; passed: boolean; results: CheckResult[] } | null;
  queue_position: number | null; // rang dans la file (1 = prochain), seulement si status = « queued »
  queue_size: number | null;
  idle_deadline: string | null; // moment où le lab sera supprimé s'il reste inutilisé
};

/** Libellé court de l'état d'un lab, pour les pastilles des listes. */
export function labStateLabel(status: LabSession["status"]): string {
  switch (status) {
    case "running":
      return "prêt";
    case "queued":
      return "en file d'attente";
    case "sleeping":
      return "en veille";
    default:
      return "en démarrage";
  }
}

/** Instance libre (bac à sable) : Odoo de démonstration, sans note ni XP, arrêté `minutes` après être prêt. */
export type Sandbox = {
  titre: string;
  description: string;
  odoo_version: string;
  applications: string[];
  minutes: number;
  session: LabSession | null;
  autre_lab: string | null; // un autre lab est ouvert : il faut l'arrêter avant
};

export type CheckResponse = {
  passed: boolean;
  results: CheckResult[];
  xp_awarded: number;
  score: number | null;
  meilleur: number | null;
  corriges: number | null;
  problemes: number | null;
};

// --- Orientation ------------------------------------------------------------------------------------------

export type Niveau = "aucun" | "debutant" | "intermediaire" | "avance";

export type Profile = {
  version: "17" | "18" | "19" | "inconnue";
  odoo_version?: "17" | "18" | "19";
  objectif: "certification" | "nouveau_metier" | "poste_actuel" | "projet_entreprise";
  poste: "consultant" | "developpeur" | "devops" | "responsable_si";
  niveaux: { odoo: Niveau; python: Niveau; sql: Niveau; linux: Niveau };
  modules_prioritaires: string[];
  secteur: "distribution" | "industrie" | "btp" | "services" | "commerce_en_ligne" | "autre";
  minutes_par_jour: number;
};

export type Parcours = {
  odoo_version: string;
  raison_version: string;
  poste: string;
  grade_cible: number;
  grade_cible_titre: string;
  modules: { code: string; label: string; raison: string }[];
  fondations: { code: string; titre: string }[];
  conseils: string[];
};
