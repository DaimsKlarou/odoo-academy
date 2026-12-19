"use client";

/**
 * Lecture d'une publication : contenu en blocs (lecture seule), réactions, enregistrement, modération et
 * commentaires (réponses sur un niveau, @mentions notifiées).
 */

import { BookmarkIcon } from "@heroicons/react/24/outline";
import { BookmarkIcon as BookmarkSolid } from "@heroicons/react/24/solid";
import type { JSONContent } from "@tiptap/react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { EmojiPicker } from "@/components/messagerie/emoji-picker";
import { NoteEditor } from "@/components/notes/note-editor";
import { ReportDialog } from "@/components/report-dialog";
import { MemberAvatar } from "@/components/user-avatar";
import { ApiError, api } from "@/lib/api";
import { type Comment, POST_TYPES, type Post, REACTIONS, mediaUrl, relativeWhen } from "@/lib/communaute";
import { moduleLabel } from "@/lib/modules";

export function PostView({ id }: { id: string }) {
  const router = useRouter();
  const [post, setPost] = useState<Post | null>(null);
  const [missing, setMissing] = useState(false);
  const [reporting, setReporting] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Post>(`/publications/${id}`).then(setPost, (e) => {
      if (e instanceof ApiError && e.status === 404) setMissing(true);
    });
  }, [id]);
  useEffect(load, [load]);

  if (missing) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <p className="text-4xl" aria-hidden>
          🔎
        </p>
        <h1 className="mt-2 text-xl font-semibold">Publication introuvable</h1>
        <p className="mt-1 text-sm text-muted">Elle a peut-être été retirée par son auteur ou masquée par l&apos;équipe.</p>
        <Link href="/fiches" className="btn-secondary mt-4">
          Retour aux publications
        </Link>
      </div>
    );
  }
  if (!post) return <p className="px-4 py-10 text-center text-sm text-muted">Chargement…</p>;

  const kind = POST_TYPES[post.type] ?? POST_TYPES.astuce;

  async function act(path: string, method: "POST" | "DELETE" = "POST", body?: unknown) {
    setError(null);
    try {
      await api(path, { method, body });
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action impossible.");
    }
  }

  async function remove() {
    await api(`/publications/${post!.id}`, { method: "DELETE" });
    router.push("/fiches");
  }

  return (
    <article className="mx-auto max-w-3xl px-4 py-6">
      <Link href="/fiches" className="text-sm text-muted hover:text-brand">
        ← Publications
      </Link>
      {post.couverture && (
        // eslint-disable-next-line @next/next/no-img-element -- image servie avec le cookie de session
        <img src={mediaUrl(post.couverture)} alt="" className="mt-4 max-h-80 w-full rounded-2xl border border-border object-cover" />
      )}
      <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
        <span className="chip">
          {kind.icon} {kind.label}
        </span>
        {post.module && <span className="chip">{moduleLabel(post.module)}</span>}
        {!post.publiee && <span className="chip border-accent/40 text-accent">Brouillon : visible par vous seul</span>}
        {post.masquee && <span className="chip border-bad/40 text-bad">Masquée par l&apos;équipe</span>}
      </div>
      <h1 className="mt-3 font-display text-3xl leading-tight font-bold">{post.titre}</h1>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        {post.auteur && (
          <Link href={`/membres/${encodeURIComponent(post.auteur.pseudo)}`} className="flex items-center gap-2.5">
            <MemberAvatar member={post.auteur} size={40} />
            <span>
              <span className="block text-sm font-semibold">{post.auteur.pseudo}</span>
              <span className="block text-xs text-muted">
                {post.auteur.grade_titre} · {relativeWhen(post.at)} · {post.lecture_min} min
              </span>
            </span>
          </Link>
        )}
        <span className="flex-1" />
        {post.moi ? (
          <>
            <Link href={`/fiches/p/${post.id}/modifier`} className="btn-secondary py-1.5 text-sm">
              Modifier
            </Link>
            <button type="button" className="btn-secondary py-1.5 text-sm text-bad" onClick={() => (confirmDelete ? remove() : setConfirmDelete(true))}>
              {confirmDelete ? "Confirmer la suppression" : "Supprimer"}
            </button>
          </>
        ) : (
          <>
            {post.equipe && (
              <button type="button" className="btn-secondary py-1.5 text-sm" onClick={() => act(`/publications/${post.id}/masquer`)}>
                {post.masquee ? "Rendre visible" : "Masquer"}
              </button>
            )}
            <button type="button" className="btn-secondary py-1.5 text-sm" onClick={() => setReporting(`/publications/${post.id}/signaler`)}>
              Signaler
            </button>
          </>
        )}
      </div>
      {error && <p className="mt-3 rounded-xl bg-bad/10 px-3 py-2 text-sm text-bad">{error}</p>}
      <div className="mt-6">
        <NoteEditor key={post.modifiee} initial={post.content as JSONContent} readOnly ariaLabel="Contenu de la publication" />
      </div>
      {post.publiee && (
        <>
          <div className="mt-8 flex flex-wrap items-center gap-2 border-y border-border py-3">
            {REACTIONS.map((emoji) => {
              const n = post.detail_reactions.find((r) => r.emoji === emoji)?.n ?? 0;
              const mine = post.ma_reaction === emoji;
              return (
                <button
                  key={emoji}
                  type="button"
                  aria-pressed={mine}
                  aria-label={`Réagir ${emoji}${n ? `, ${n}` : ""}`}
                  onClick={() => act(`/publications/${post.id}/reactions`, "POST", { emoji })}
                  className={`rounded-full border px-3 py-1 text-sm transition ${mine ? "border-brand bg-brand/10" : "border-border hover:border-brand/50"}`}
                >
                  {emoji} {n > 0 && <span className="text-xs font-semibold">{n}</span>}
                </button>
              );
            })}
            <span className="flex-1" />
            <button
              type="button"
              className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-brand"
              aria-pressed={post.enregistree}
              onClick={() => act(`/publications/${post.id}/enregistrer`)}
            >
              {post.enregistree ? <BookmarkSolid className="h-5 w-5 text-brand" /> : <BookmarkIcon className="h-5 w-5" />}
              {post.enregistree ? "Enregistrée" : "Enregistrer"}
            </button>
          </div>
          <Comments postId={post.id} staff={post.equipe} onCount={load} onReport={setReporting} />
        </>
      )}
      {reporting && <ReportDialog path={reporting} what={reporting.includes("commentaires") ? "ce commentaire" : "cette publication"} onClose={() => setReporting(null)} />}
    </article>
  );
}

// ---------- Commentaires ----------

function Comments({ postId, staff, onCount, onReport }: { postId: string; staff: boolean; onCount: () => void; onReport: (path: string) => void }) {
  const [items, setItems] = useState<Comment[] | null>(null);
  const [replyTo, setReplyTo] = useState<Comment | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Comment[]>(`/publications/${postId}/commentaires`).then(setItems, () => setItems([]));
  }, [postId]);
  useEffect(load, [load]);

  async function send(body: string, parent: number | null) {
    setError(null);
    try {
      await api(`/publications/${postId}/commentaires`, { method: "POST", body: { body, parent_id: parent } });
      setReplyTo(null);
      load();
      onCount();
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Commentaire refusé.");
      return false;
    }
  }

  async function act(path: string, method: "POST" | "DELETE" = "POST") {
    await api(path, { method });
    load();
  }

  const roots = (items ?? []).filter((c) => c.parent_id === null);
  const replies = (id: number) => (items ?? []).filter((c) => c.parent_id === id);
  const count = (items ?? []).filter((c) => !c.supprime).length;

  const one = (c: Comment, isReply: boolean) => (
    <div className={`flex gap-3 ${isReply ? "mt-3" : ""}`}>
      {c.auteur ? (
        <Link href={`/membres/${encodeURIComponent(c.auteur.pseudo)}`} aria-label={`Profil de ${c.auteur.pseudo}`}>
          <MemberAvatar member={c.auteur} size={isReply ? 28 : 36} />
        </Link>
      ) : (
        <span className={`${isReply ? "h-7 w-7" : "h-9 w-9"} shrink-0 rounded-full bg-border`} />
      )}
      <div className="min-w-0 flex-1">
        <div className={`rounded-2xl px-3.5 py-2 ${c.masque ? "bg-bad/5" : "bg-background"}`}>
          <p className="text-xs">
            <span className="font-semibold">{c.auteur?.pseudo ?? "Membre"}</span>
            {c.auteur?.equipe && <span className="ml-1 rounded bg-teal/10 px-1 text-[10px] text-teal">Équipe</span>}
            <span className="ml-2 text-muted">{relativeWhen(c.at)}</span>
            {c.masque && <span className="ml-2 text-bad">masqué</span>}
          </p>
          {c.supprime ? <p className="text-sm text-muted italic">Commentaire supprimé</p> : <p className="mt-0.5 text-sm break-words whitespace-pre-wrap">{highlight(c.body)}</p>}
        </div>
        {!c.supprime && (
          <div className="mt-1 flex gap-3 pl-3 text-xs text-muted">
            <button type="button" className="font-semibold hover:text-brand" onClick={() => setReplyTo(c)}>
              Répondre
            </button>
            {c.moi && (
              <button type="button" className="hover:text-bad" onClick={() => act(`/commentaires/${c.id}`, "DELETE")}>
                Supprimer
              </button>
            )}
            {!c.moi && staff && (
              <button type="button" className="hover:text-brand" onClick={() => act(`/commentaires/${c.id}/masquer`)}>
                {c.masque ? "Afficher" : "Masquer"}
              </button>
            )}
            {!c.moi && (
              <button type="button" className="hover:text-brand" onClick={() => onReport(`/commentaires/${c.id}/signaler`)}>
                Signaler
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );

  return (
    <section className="mt-6" aria-label="Commentaires">
      <h2 className="font-display text-lg font-semibold">Commentaires {count > 0 && <span className="text-muted">· {count}</span>}</h2>
      <CommentBox onSend={(text) => send(text, null)} placeholder="Ajouter un commentaire… (@pseudo pour mentionner)" />
      {error && <p className="mt-2 text-sm text-bad">{error}</p>}
      {items === null && <p className="mt-4 text-sm text-muted">Chargement…</p>}
      {items?.length === 0 && <p className="mt-4 text-sm text-muted">Soyez la première personne à réagir.</p>}
      <ul className="mt-5 space-y-5">
        {roots.map((c) => (
          <li key={c.id}>
            {one(c, false)}
            <div className="ml-12 border-l-2 border-border pl-3">
              {replies(c.id).map((r) => (
                <div key={r.id}>{one(r, true)}</div>
              ))}
              {replyTo && (replyTo.id === c.id || replyTo.parent_id === c.id) && (
                <div className="mt-3">
                  <CommentBox
                    autoFocus
                    initial={replyTo.auteur && !replyTo.moi ? `@${replyTo.auteur.pseudo} ` : ""}
                    placeholder={`Répondre à ${replyTo.auteur?.pseudo ?? "ce commentaire"}…`}
                    onSend={(text) => send(text, replyTo.id)}
                    onCancel={() => setReplyTo(null)}
                  />
                </div>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Met en valeur les @mentions (texte brut : aucun HTML interprété). */
function highlight(text: string) {
  return text.split(/(@[A-Za-z0-9._-]{3,24})/g).map((part, i) =>
    part.startsWith("@") ? (
      <Link key={i} href={`/membres/${encodeURIComponent(part.slice(1))}`} className="font-semibold text-teal">
        {part}
      </Link>
    ) : (
      part
    ),
  );
}

function CommentBox({ onSend, onCancel, placeholder, initial = "", autoFocus = false }: { onSend: (text: string) => Promise<boolean>; onCancel?: () => void; placeholder: string; initial?: string; autoFocus?: boolean }) {
  const [text, setText] = useState(initial);
  const [busy, setBusy] = useState(false);
  async function submit() {
    if (!text.trim()) return;
    setBusy(true);
    if (await onSend(text.trim())) setText("");
    setBusy(false);
  }
  return (
    <div className="mt-3 flex items-end gap-1 rounded-2xl border border-border bg-surface p-1.5 focus-within:border-brand">
      <EmojiPicker onPick={(e) => setText((t) => t + e)} up={false} />
      <textarea
        rows={1}
        value={text}
        maxLength={2000}
        autoFocus={autoFocus}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit();
          if (e.key === "Escape" && onCancel) onCancel();
        }}
        placeholder={placeholder}
        aria-label={placeholder}
        className="max-h-40 min-h-10 flex-1 resize-y bg-transparent px-2 py-2 text-sm outline-none"
      />
      {onCancel && (
        <button type="button" className="rounded-xl px-3 py-2 text-sm text-muted hover:bg-border/50" onClick={onCancel}>
          Annuler
        </button>
      )}
      <button type="button" className="btn-primary py-2 text-sm" disabled={busy || !text.trim()} onClick={submit}>
        Publier
      </button>
    </div>
  );
}
