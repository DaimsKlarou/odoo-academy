"use client";

/**
 * Colonne de gauche de la messagerie : discussions (privées, groupes, espaces de grade), connexions
 * (demandes reçues / envoyées, membres bloqués, recherche de membres) et création de groupe (équipe uniquement).
 */

import { MagnifyingGlassIcon, PlusIcon, XMarkIcon } from "@heroicons/react/24/outline";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { MemberAvatar } from "@/components/user-avatar";
import { api } from "@/lib/api";
import {
  type Connections,
  type ConversationSummary,
  GRADE_TITLES,
  GROUP_CATEGORIES,
  type MemberRow,
  shortWhen,
} from "@/lib/communaute";

type Props = {
  items: ConversationSummary[] | null;
  selected: number | null;
  onSelect: (id: number) => void;
  staff: boolean;
  requests: number;
  onChanged: () => void;
};

export function Sidebar({ items, selected, onSelect, staff, requests, onChanged }: Props) {
  const [tab, setTab] = useState<"discussions" | "connexions">("discussions");
  const [filter, setFilter] = useState("");
  const [creating, setCreating] = useState(false);
  const shown = (items ?? []).filter((c) => c.titre.toLowerCase().includes(filter.trim().toLowerCase()));

  return (
    <aside className="flex h-full min-h-0 flex-col border-r border-border bg-surface">
      <div className="flex items-center gap-2 px-4 pt-4 pb-2">
        <h1 className="font-display text-xl font-semibold">Messagerie</h1>
        <span className="flex-1" />
        {staff && (
          <button type="button" className="btn-secondary px-3 py-1.5 text-sm" onClick={() => setCreating(true)}>
            <PlusIcon className="h-4 w-4" /> Groupe
          </button>
        )}
      </div>
      <div className="mx-4 mb-2 flex rounded-xl bg-background p-1 text-sm" role="tablist">
        {(["discussions", "connexions"] as const).map((t) => (
          <button
            key={t}
            type="button"
            role="tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={`flex flex-1 items-center justify-center gap-1.5 rounded-lg py-1.5 font-medium ${tab === t ? "bg-surface shadow-sm" : "text-muted"}`}
          >
            {t === "discussions" ? "Discussions" : "Connexions"}
            {t === "connexions" && requests > 0 && <span className="rounded-full bg-bad px-1.5 text-[11px] font-bold text-white">{requests}</span>}
          </button>
        ))}
      </div>
      {tab === "discussions" ? (
        <>
          <label className="relative mx-4 mb-2 block">
            <MagnifyingGlassIcon className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
            <input
              className="w-full rounded-xl border border-border bg-background py-2 pr-3 pl-9 text-sm outline-none focus:border-brand"
              placeholder="Rechercher une discussion"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              aria-label="Rechercher une discussion"
            />
          </label>
          <ul className="min-h-0 flex-1 overflow-y-auto" aria-label="Discussions">
            {items === null && <li className="p-4 text-sm text-muted">Chargement…</li>}
            {items !== null && !shown.length && (
              <li className="p-6 text-center text-sm text-muted">
                {filter ? "Aucune discussion trouvée." : "Pas encore de discussion. Connectez-vous à d'autres membres pour échanger en privé."}
                <button type="button" className="btn-secondary mt-3 w-full text-sm" onClick={() => setTab("connexions")}>
                  Trouver des membres
                </button>
              </li>
            )}
            {shown.map((c) => (
              <li key={c.id}>
                <button
                  type="button"
                  onClick={() => onSelect(c.id)}
                  aria-current={selected === c.id}
                  className={`flex w-full items-center gap-3 px-4 py-2.5 text-left transition ${selected === c.id ? "bg-brand/10" : "hover:bg-brand/5"}`}
                >
                  {c.autre ? (
                    <MemberAvatar member={c.autre} size={48} />
                  ) : (
                    <span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-brand/10 text-2xl" aria-hidden>
                      {c.icone ?? "💬"}
                    </span>
                  )}
                  <span className="min-w-0 flex-1 border-b border-border/60 pb-2.5">
                    <span className="flex items-baseline gap-2">
                      <span className="truncate font-semibold">{c.titre}</span>
                      <span className={`ml-auto shrink-0 text-[11px] ${c.non_lus ? "font-semibold text-teal" : "text-muted"}`}>{c.dernier ? shortWhen(c.dernier.at) : ""}</span>
                    </span>
                    <span className="mt-0.5 flex items-center gap-2">
                      <span className="truncate text-sm text-muted">
                        {c.dernier
                          ? `${c.dernier.moi ? "Vous : " : c.type !== "prive" && c.dernier.auteur ? `${c.dernier.auteur} : ` : ""}${c.dernier.extrait ?? ""}`
                          : c.type === "grade"
                            ? "Espace de votre grade"
                            : "Nouvelle discussion"}
                      </span>
                      {c.non_lus > 0 && (
                        <span className="ml-auto grid h-5 min-w-5 shrink-0 place-items-center rounded-full bg-teal px-1.5 text-[11px] font-bold text-white" aria-label={`${c.non_lus} non lus`}>
                          {c.non_lus > 99 ? "99+" : c.non_lus}
                        </span>
                      )}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <ConnectionsPanel onOpen={onSelect} onChanged={onChanged} />
      )}
      {creating && (
        <GroupDialog
          onClose={(id) => {
            setCreating(false);
            if (id) {
              onChanged();
              onSelect(id);
            }
          }}
        />
      )}
    </aside>
  );
}

// ---------- Connexions ----------

function ConnectionsPanel({ onOpen, onChanged }: { onOpen: (id: number) => void; onChanged: () => void }) {
  const [data, setData] = useState<Connections | null>(null);
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<MemberRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Connections>("/connexions").then(setData, () => setError("Impossible de charger vos connexions."));
  }, []);
  useEffect(load, [load]);

  const searching = query.trim().length >= 2;
  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) return;
    const timer = setTimeout(() => {
      api<MemberRow[]>(`/membres?q=${encodeURIComponent(q)}`).then(setFound, () => setFound([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [query]);

  async function run(path: string, method: "POST" | "DELETE" = "POST", body?: unknown) {
    setError(null);
    try {
      await api(path, { method, body });
      load();
      onChanged();
      if (query.trim().length >= 2) setFound(await api<MemberRow[]>(`/membres?q=${encodeURIComponent(query.trim())}`));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action impossible.");
    }
  }

  async function message(pseudo: string) {
    try {
      const conv = await api<{ id: number }>("/messagerie/prive", { method: "POST", body: { pseudo } });
      onChanged();
      onOpen(conv.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Conversation impossible.");
    }
  }

  const row = "flex items-center gap-3 px-4 py-2";
  const name = (pseudo: string, sub: string) => (
    <Link href={`/membres/${encodeURIComponent(pseudo)}`} className="min-w-0 flex-1">
      <span className="block truncate text-sm font-semibold">{pseudo}</span>
      <span className="block truncate text-xs text-muted">{sub}</span>
    </Link>
  );
  const small = "rounded-lg px-2.5 py-1 text-xs font-semibold";

  return (
    <div className="min-h-0 flex-1 overflow-y-auto pb-4">
      <label className="relative mx-4 mb-2 block">
        <MagnifyingGlassIcon className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
        <input
          className="w-full rounded-xl border border-border bg-background py-2 pr-3 pl-9 text-sm outline-none focus:border-brand"
          placeholder="Chercher un membre par pseudo"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Chercher un membre par pseudo"
        />
      </label>
      {error && <p className="mx-4 mb-2 rounded-lg bg-bad/10 px-3 py-2 text-xs text-bad">{error}</p>}
      {searching && found && (
        <section aria-label="Résultats">
          <p className="label px-4 py-1">Membres</p>
          {!found.length && <p className="px-4 py-2 text-sm text-muted">Aucun membre avec ce pseudo.</p>}
          {found.map((m) => (
            <div key={m.pseudo} className={row}>
              <MemberAvatar member={m} size={40} />
              {name(m.pseudo, m.grade_titre)}
              {m.relation.etat === "connecte" && (
                <button type="button" className={`${small} bg-brand/10 text-brand`} onClick={() => message(m.pseudo)}>
                  Message
                </button>
              )}
              {m.relation.etat === "aucune" && (
                <button type="button" className={`${small} bg-teal text-white`} onClick={() => run("/connexions", "POST", { pseudo: m.pseudo })}>
                  Se connecter
                </button>
              )}
              {m.relation.etat === "envoyee" && <span className="text-xs text-muted">Demande envoyée</span>}
              {m.relation.etat === "recue" && (
                <button type="button" className={`${small} bg-teal text-white`} onClick={() => run(`/connexions/${(m.relation as { demande_id: number }).demande_id}/accepter`)}>
                  Accepter
                </button>
              )}
            </div>
          ))}
        </section>
      )}
      {data && (
        <>
          {data.recues.length > 0 && (
            <section aria-label="Demandes reçues">
              <p className="label px-4 pt-3 pb-1">Demandes reçues · {data.recues.length}</p>
              {data.recues.map((l) => (
                <div key={l.id} className="px-4 py-2">
                  <div className="flex items-center gap-3">
                    <MemberAvatar member={l.membre} size={40} />
                    {name(l.membre.pseudo, l.membre.grade_titre)}
                  </div>
                  {l.message && <p className="mt-1.5 ml-[52px] rounded-lg bg-background px-3 py-1.5 text-sm">« {l.message} »</p>}
                  <div className="mt-2 ml-[52px] flex gap-2">
                    <button type="button" className={`${small} bg-teal text-white`} onClick={() => run(`/connexions/${l.id}/accepter`)}>
                      Accepter
                    </button>
                    <button type="button" className={`${small} border border-border`} onClick={() => run(`/connexions/${l.id}/refuser`)}>
                      Refuser
                    </button>
                  </div>
                </div>
              ))}
            </section>
          )}
          <section aria-label="Mes connexions">
            <p className="label px-4 pt-3 pb-1">Mes connexions · {data.connexions.length}</p>
            {!data.connexions.length && <p className="px-4 py-2 text-sm text-muted">Cherchez un camarade par son pseudo ou depuis le classement, puis envoyez-lui une demande.</p>}
            {data.connexions.map((l) => (
              <div key={l.id} className={row}>
                <MemberAvatar member={l.membre} size={40} />
                {name(l.membre.pseudo, l.membre.grade_titre)}
                <button type="button" className={`${small} bg-brand/10 text-brand`} onClick={() => message(l.membre.pseudo)}>
                  Message
                </button>
              </div>
            ))}
          </section>
          {data.envoyees.length > 0 && (
            <section aria-label="Demandes envoyées">
              <p className="label px-4 pt-3 pb-1">En attente de réponse</p>
              {data.envoyees.map((l) => (
                <div key={l.id} className={row}>
                  <MemberAvatar member={l.membre} size={36} />
                  {name(l.membre.pseudo, "Demande envoyée")}
                  <button type="button" className={`${small} border border-border`} onClick={() => run(`/connexions/${l.id}`, "DELETE")}>
                    Annuler
                  </button>
                </div>
              ))}
            </section>
          )}
          {data.bloques.length > 0 && (
            <section aria-label="Membres bloqués">
              <p className="label px-4 pt-3 pb-1">Bloqués</p>
              {data.bloques.map((m) => (
                <div key={m.pseudo} className={row}>
                  <MemberAvatar member={m} size={36} />
                  <span className="min-w-0 flex-1 truncate text-sm">{m.pseudo}</span>
                  <button type="button" className={`${small} border border-border`} onClick={() => run(`/connexions/bloques/${encodeURIComponent(m.pseudo)}`, "DELETE")}>
                    Débloquer
                  </button>
                </div>
              ))}
            </section>
          )}
        </>
      )}
    </div>
  );
}

// ---------- Nouveau groupe (équipe) ----------

function GroupDialog({ onClose }: { onClose: (id: number | null) => void }) {
  const [titre, setTitre] = useState("");
  const [description, setDescription] = useState("");
  const [categorie, setCategorie] = useState("challenge");
  const [annonce, setAnnonce] = useState(false);
  const [pseudos, setPseudos] = useState("");
  const [grades, setGrades] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const out = await api<{ id: number }>("/messagerie/groupes", {
        method: "POST",
        body: {
          titre: titre.trim(),
          description: description.trim() || null,
          categorie,
          annonce,
          membres: pseudos.split(/[\s,;]+/).map((p) => p.replace(/^@/, "")).filter(Boolean),
          grades,
        },
      });
      onClose(out.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Création impossible.");
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label="Nouveau groupe">
      <div className="panel max-h-[90vh] w-full max-w-lg overflow-y-auto p-5 shadow-2xl">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold">Nouveau groupe</h2>
          <button type="button" aria-label="Fermer" onClick={() => onClose(null)} className="grid h-8 w-8 place-items-center rounded-full hover:bg-brand/10">
            <XMarkIcon className="h-5 w-5" />
          </button>
        </div>
        <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4" role="radiogroup" aria-label="Type de groupe">
          {Object.entries(GROUP_CATEGORIES).map(([id, c]) => (
            <button
              key={id}
              type="button"
              role="radio"
              aria-checked={categorie === id}
              onClick={() => setCategorie(id)}
              className={`rounded-xl border p-2 text-center text-sm ${categorie === id ? "border-brand bg-brand/10 font-semibold" : "border-border"}`}
            >
              <span className="block text-2xl" aria-hidden>
                {c.icon}
              </span>
              {c.label}
            </button>
          ))}
        </div>
        <label className="mt-3 block text-sm font-medium">
          Nom du groupe
          <input className="field" value={titre} onChange={(e) => setTitre(e.target.value)} maxLength={80} placeholder="Challenge Achats — promo de janvier" />
        </label>
        <label className="mt-3 block text-sm font-medium">
          Description
          <textarea className="field min-h-16" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={280} />
        </label>
        <fieldset className="mt-3">
          <legend className="text-sm font-medium">Ajouter tous les membres des grades</legend>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {GRADE_TITLES.map((g, i) => (
              <button
                key={g}
                type="button"
                aria-pressed={grades.includes(i)}
                onClick={() => setGrades((list) => (list.includes(i) ? list.filter((x) => x !== i) : [...list, i]))}
                className={`chip ${grades.includes(i) ? "border-brand bg-brand/10 text-brand" : ""}`}
              >
                {g}
              </button>
            ))}
          </div>
        </fieldset>
        <label className="mt-3 block text-sm font-medium">
          Et/ou des pseudos (séparés par des virgules)
          <input className="field" value={pseudos} onChange={(e) => setPseudos(e.target.value)} placeholder="awa_x, bob" />
        </label>
        <label className="mt-3 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={annonce} onChange={(e) => setAnnonce(e.target.checked)} className="h-4 w-4 accent-[var(--brand)]" />
          Groupe d&apos;annonces : seuls les animateurs écrivent
        </label>
        {error && <p className="mt-2 text-sm text-bad">{error}</p>}
        <div className="mt-4 flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={() => onClose(null)}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={busy || titre.trim().length < 3} onClick={create}>
            Créer le groupe
          </button>
        </div>
      </div>
    </div>
  );
}
