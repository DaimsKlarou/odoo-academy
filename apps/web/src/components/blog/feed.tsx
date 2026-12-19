"use client";

/**
 * Fil des publications (Fiches > Publications) : récentes ou populaires, filtres (mes connexions, enregistrées,
 * les miennes avec brouillons), type, module et recherche. Pages de 20, bouton « Voir plus ».
 */

import { MagnifyingGlassIcon, PencilSquareIcon } from "@heroicons/react/24/outline";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PostCard } from "@/components/blog/post-card";
import { api } from "@/lib/api";
import { POST_TYPES, type PostCard as Card } from "@/lib/communaute";
import { TRACKS, moduleLabel } from "@/lib/modules";

export const MODULE_OPTIONS = TRACKS.flatMap((t) => t.modules.map((code) => ({ code, label: moduleLabel(code), track: t.label })));

const FILTERS = [
  { id: "", label: "Tout" },
  { id: "connexions", label: "Mes connexions" },
  { id: "enregistrees", label: "Enregistrées" },
  { id: "miennes", label: "Mes publications" },
];

export function Feed() {
  const [tri, setTri] = useState<"recent" | "populaire">("recent");
  const [filtre, setFiltre] = useState("");
  const [type, setType] = useState("");
  const [module, setModule] = useState("");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<Card[] | null>(null);
  const [page, setPage] = useState(1);
  const [more, setMore] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setQuery(q.trim()), 300);
    return () => clearTimeout(timer);
  }, [q]);

  const url = useCallback(
    (p: number) => {
      const params = new URLSearchParams({ tri, page: String(p) });
      if (filtre) params.set("filtre", filtre);
      if (type) params.set("type", type);
      if (module) params.set("module", module);
      if (query) params.set("q", query);
      return `/publications?${params}`;
    },
    [tri, filtre, type, module, query],
  );

  useEffect(() => {
    let cancelled = false;
    api<{ items: Card[]; suite: boolean }>(url(1)).then(
      (out) => {
        if (cancelled) return;
        setItems(out.items);
        setMore(out.suite);
        setPage(1);
      },
      () => !cancelled && setItems([]),
    );
    return () => {
      cancelled = true;
    };
  }, [url]);

  async function loadMore() {
    const out = await api<{ items: Card[]; suite: boolean }>(url(page + 1));
    setItems((list) => [...(list ?? []), ...out.items]);
    setMore(out.suite);
    setPage(page + 1);
  }

  async function bookmark(id: string) {
    const out = await api<{ enregistree: boolean }>(`/publications/${id}/enregistrer`, { method: "POST" });
    setItems((list) => (list ?? []).map((p) => (p.id === id ? { ...p, enregistree: out.enregistree } : p)).filter((p) => filtre !== "enregistrees" || p.enregistree));
  }

  const pill = (on: boolean) => `rounded-full border px-3 py-1 text-sm transition ${on ? "border-brand bg-brand/10 font-semibold text-brand" : "border-border text-muted hover:border-brand/50"}`;

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <label className="relative min-w-56 flex-1">
          <MagnifyingGlassIcon className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
          <input
            className="w-full rounded-xl border border-border bg-surface py-2.5 pr-3 pl-9 text-sm outline-none focus:border-brand"
            placeholder="Rechercher une astuce, un retour, une question…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            aria-label="Rechercher dans les publications"
          />
        </label>
        <Link href="/fiches/nouvelle" className="btn-primary">
          <PencilSquareIcon className="h-5 w-5" /> Écrire
        </Link>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <div className="flex rounded-full border border-border p-0.5 text-sm" role="radiogroup" aria-label="Tri">
          {(["recent", "populaire"] as const).map((t) => (
            <button key={t} type="button" role="radio" aria-checked={tri === t} onClick={() => setTri(t)} className={`rounded-full px-3 py-1 ${tri === t ? "bg-brand text-white dark:text-background" : "text-muted"}`}>
              {t === "recent" ? "Récentes" : "Populaires"}
            </button>
          ))}
        </div>
        {FILTERS.map((f) => (
          <button key={f.id} type="button" aria-pressed={filtre === f.id} className={pill(filtre === f.id)} onClick={() => setFiltre(f.id)}>
            {f.label}
          </button>
        ))}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <button type="button" aria-pressed={!type} className={pill(!type)} onClick={() => setType("")}>
          Tous les types
        </button>
        {Object.entries(POST_TYPES).map(([id, t]) => (
          <button key={id} type="button" aria-pressed={type === id} className={pill(type === id)} onClick={() => setType(type === id ? "" : id)}>
            {t.icon} {t.label}
          </button>
        ))}
        <select className="rounded-full border border-border bg-surface px-3 py-1 text-sm text-muted" value={module} onChange={(e) => setModule(e.target.value)} aria-label="Module">
          <option value="">Tous les modules</option>
          {TRACKS.map((t) => (
            <optgroup key={t.code} label={t.label}>
              {t.modules.map((code) => (
                <option key={code} value={code}>
                  {moduleLabel(code)}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      </div>
      <div className="mt-6 grid gap-4">
        {items === null && <p className="text-sm text-muted">Chargement…</p>}
        {items?.length === 0 && (
          <div className="panel p-8 text-center">
            <p className="text-3xl" aria-hidden>
              ✍️
            </p>
            <p className="mt-2 font-semibold">{filtre === "miennes" ? "Vous n'avez encore rien publié." : "Aucune publication pour ces critères."}</p>
            <p className="mt-1 text-sm text-muted">Partagez une astuce Odoo, un retour de lab ou posez une question à la communauté.</p>
            <Link href="/fiches/nouvelle" className="btn-primary mt-4">
              Écrire une publication
            </Link>
          </div>
        )}
        {items?.map((post) => <PostCard key={post.id} post={post} onBookmark={() => bookmark(post.id)} />)}
        {more && (
          <button type="button" className="btn-secondary mx-auto" onClick={loadMore}>
            Voir plus
          </button>
        )}
      </div>
    </div>
  );
}
