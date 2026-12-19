"use client";

/**
 * Profil public d'un membre (réservé aux membres connectés) : pseudo, photo, grade, bio, publications et vitrine.
 * Jamais le nom ni l'e-mail. Actions : demande de connexion, message (si connectés), blocage, signalement.
 */

import { EllipsisHorizontalIcon } from "@heroicons/react/24/outline";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { PostCard } from "@/components/blog/post-card";
import { useDismiss } from "@/components/notes/blocks";
import { ReportDialog } from "@/components/report-dialog";
import { RequireAuth } from "@/components/require-auth";
import { Showcase, type Vitrine } from "@/components/showcase";
import { MemberAvatar } from "@/components/user-avatar";
import { ApiError, api } from "@/lib/api";
import type { PostCard as Card, Profile } from "@/lib/communaute";

function MemberProfile({ pseudo }: { pseudo: string }) {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [missing, setMissing] = useState(false);
  const [posts, setPosts] = useState<Card[] | null>(null);
  const [tab, setTab] = useState<"publications" | "vitrine">("publications");
  const [note, setNote] = useState("");
  const [asking, setAsking] = useState(false);
  const [menu, setMenu] = useState(false);
  const [reporting, setReporting] = useState(false);
  const [info, setInfo] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const closeMenu = useCallback(() => setMenu(false), []);
  const menuRef = useDismiss(menu, closeMenu);

  const load = useCallback(() => {
    api<Profile>(`/membres/${encodeURIComponent(pseudo)}`).then(setProfile, (e) => {
      if (e instanceof ApiError && e.status === 404) setMissing(true);
    });
  }, [pseudo]);

  useEffect(() => {
    load();
    api<{ items: Card[] }>(`/publications?auteur=${encodeURIComponent(pseudo)}`).then(
      (out) => setPosts(out.items),
      () => setPosts([]),
    );
  }, [load, pseudo]);

  async function run(path: string, method: "POST" | "DELETE" = "POST", body?: unknown, done?: string) {
    setError(null);
    setInfo(null);
    try {
      await api(path, { method, body });
      if (done) setInfo(done);
      setAsking(false);
      load();
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action impossible.");
      return false;
    }
  }

  async function message() {
    try {
      const conv = await api<{ id: number }>("/messagerie/prive", { method: "POST", body: { pseudo: profile!.pseudo } });
      router.push(`/messagerie?c=${conv.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Conversation impossible.");
    }
  }

  if (missing) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <p className="text-4xl" aria-hidden>
          👤
        </p>
        <h1 className="mt-2 text-xl font-semibold">Membre introuvable</h1>
        <p className="mt-1 text-sm text-muted">Ce pseudo n&apos;existe pas ou ce profil n&apos;est pas visible.</p>
      </div>
    );
  }
  if (!profile) return <p className="px-4 py-10 text-center text-sm text-muted">Chargement…</p>;

  const rel = profile.relation;
  const since = new Date(profile.membre_depuis).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
  const item = "block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-border/50";

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <section className="panel overflow-hidden">
        <div className="h-24 bg-gradient-to-r from-brand via-brand-strong to-teal" aria-hidden />
        <div className="px-5 pb-5">
          <div className="flex flex-wrap items-end gap-4">
            <MemberAvatar member={profile} size={96} className="-mt-12 ring-4 ring-surface" />
            <div className="min-w-0 flex-1 pt-3">
              <h1 className="flex flex-wrap items-center gap-2 font-display text-2xl font-bold">
                {profile.pseudo}
                {profile.equipe && <span className="rounded-lg bg-teal/10 px-2 py-0.5 text-xs font-semibold text-teal">Équipe pédagogique</span>}
              </h1>
              <p className="text-sm text-muted">
                {profile.grade_titre} · membre depuis {since}
              </p>
            </div>
          </div>
          {profile.bio && <p className="mt-4 whitespace-pre-wrap">{profile.bio}</p>}
          <dl className="mt-4 flex flex-wrap gap-5 text-sm">
            <div>
              <dt className="text-muted">Points</dt>
              <dd className="font-semibold">{profile.vitrine.points}</dd>
            </div>
            <div>
              <dt className="text-muted">Connexions</dt>
              <dd className="font-semibold">{profile.connexions}</dd>
            </div>
            <div>
              <dt className="text-muted">Publications</dt>
              <dd className="font-semibold">{profile.publications}</dd>
            </div>
          </dl>
          <div className="mt-5 flex flex-wrap items-center gap-2">
            {rel.etat === "moi" && (
              <Link href="/reglages" className="btn-secondary">
                Modifier mon profil
              </Link>
            )}
            {rel.etat === "aucune" &&
              (profile.accepte_demandes ? (
                <button type="button" className="btn-primary" onClick={() => setAsking((v) => !v)}>
                  Se connecter
                </button>
              ) : (
                <span className="text-sm text-muted">Ce membre n&apos;accepte pas de nouvelles demandes de connexion.</span>
              ))}
            {rel.etat === "envoyee" && (
              <>
                <span className="chip">Demande envoyée</span>
                <button type="button" className="btn-secondary py-2 text-sm" onClick={() => run(`/connexions/${rel.demande_id}`, "DELETE")}>
                  Annuler la demande
                </button>
              </>
            )}
            {rel.etat === "recue" && (
              <>
                <button type="button" className="btn-primary" onClick={() => run(`/connexions/${rel.demande_id}/accepter`, "POST", undefined, "Vous êtes maintenant connectés.")}>
                  Accepter la demande
                </button>
                <button type="button" className="btn-secondary" onClick={() => run(`/connexions/${rel.demande_id}/refuser`)}>
                  Refuser
                </button>
              </>
            )}
            {rel.etat === "connecte" && (
              <button type="button" className="btn-primary" onClick={message}>
                Envoyer un message
              </button>
            )}
            {rel.etat !== "moi" && (
              <div ref={menuRef as React.RefObject<HTMLDivElement>} className="relative ml-auto">
                <button type="button" className="grid h-10 w-10 place-items-center rounded-full border border-border hover:border-brand" aria-label="Plus d'actions" aria-expanded={menu} onClick={() => setMenu((v) => !v)}>
                  <EllipsisHorizontalIcon className="h-5 w-5" />
                </button>
                {menu && (
                  <div className="panel absolute right-0 z-20 mt-2 w-56 p-1.5 shadow-xl">
                    {rel.etat === "connecte" && (
                      <button
                        type="button"
                        className={item}
                        onClick={async () => {
                          setMenu(false);
                          const list = await api<{ connexions: { id: number; membre: { pseudo: string } }[] }>("/connexions");
                          const link = list.connexions.find((l) => l.membre.pseudo === profile.pseudo);
                          if (link) run(`/connexions/${link.id}`, "DELETE", undefined, "Connexion retirée.");
                        }}
                      >
                        Retirer de mes connexions
                      </button>
                    )}
                    <button
                      type="button"
                      className={item}
                      onClick={() => {
                        setMenu(false);
                        setReporting(true);
                      }}
                    >
                      Signaler ce profil
                    </button>
                    <button
                      type="button"
                      className={`${item} text-bad hover:bg-bad/10`}
                      onClick={async () => {
                        setMenu(false);
                        if (await run("/connexions/bloques", "POST", { pseudo: profile.pseudo })) router.push("/messagerie");
                      }}
                    >
                      Bloquer {profile.pseudo}
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
          {asking && (
            <form
              className="mt-4 rounded-xl border border-border bg-background p-3"
              onSubmit={(e) => {
                e.preventDefault();
                run("/connexions", "POST", { pseudo: profile.pseudo, message: note.trim() || null }, "Demande envoyée.");
              }}
            >
              <label className="block text-sm font-medium">
                Un mot pour vous présenter (facultatif)
                <textarea
                  className="field min-h-20 text-sm"
                  maxLength={280}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Bonjour ! Je prépare aussi le module Achats, on échange sur les exercices ?"
                />
              </label>
              <div className="mt-2 flex justify-end gap-2">
                <button type="button" className="btn-secondary py-2 text-sm" onClick={() => setAsking(false)}>
                  Annuler
                </button>
                <button type="submit" className="btn-primary py-2 text-sm">
                  Envoyer la demande
                </button>
              </div>
            </form>
          )}
          {info && <p className="mt-3 rounded-xl bg-ok/10 px-3 py-2 text-sm text-ok">{info}</p>}
          {error && <p className="mt-3 rounded-xl bg-bad/10 px-3 py-2 text-sm text-bad">{error}</p>}
        </div>
      </section>

      <div className="mt-6 mb-4 flex gap-1 border-b border-border" role="tablist">
        {(
          [
            ["publications", `Publications · ${profile.publications}`],
            ["vitrine", "Vitrine"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-semibold ${tab === id ? "border-brand text-brand" : "border-transparent text-muted hover:text-foreground"}`}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === "publications" ? (
        <div className="grid gap-4">
          {posts === null && <p className="text-sm text-muted">Chargement…</p>}
          {posts?.length === 0 && (
            <p className="panel p-6 text-center text-sm text-muted">{rel.etat === "moi" ? "Vous n'avez encore rien publié." : "Aucune publication pour l'instant."}</p>
          )}
          {posts?.map((p) => <PostCard key={p.id} post={p} />)}
        </div>
      ) : (
        <Showcase preset={profile.vitrine as Vitrine} title={`🏆 Vitrine de ${profile.pseudo}`} />
      )}
      {reporting && <ReportDialog path={`/membres/${encodeURIComponent(profile.pseudo)}/signaler`} what="ce profil" onClose={() => setReporting(false)} />}
    </div>
  );
}

export default function MembrePage() {
  const { pseudo } = useParams<{ pseudo: string }>();
  const decoded = decodeURIComponent(pseudo);
  return (
    <RequireAuth>
      <MemberProfile key={decoded} pseudo={decoded} />
    </RequireAuth>
  );
}
