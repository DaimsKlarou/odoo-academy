"use client";

/**
 * Rédaction d'une publication : couverture, titre, type, module et contenu en blocs (le même éditeur que le
 * bloc-notes, plus le bloc « Image »). Brouillon ou publication ; l'API revalide tout le contenu.
 */

import type { JSONContent } from "@tiptap/react";
import { useRouter } from "next/navigation";
import { useCallback, useRef, useState } from "react";
import { MODULE_OPTIONS } from "@/components/blog/feed";
import { NoteEditor } from "@/components/notes/note-editor";
import { api } from "@/lib/api";
import { POST_TYPES, type Post, mediaUrl, pickImage, uploadMedia } from "@/lib/communaute";
import { TRACKS } from "@/lib/modules";

const EMPTY: JSONContent = { type: "doc", content: [{ type: "paragraph" }] };

export function PostEditor({ post }: { post?: Post }) {
  const router = useRouter();
  const [titre, setTitre] = useState(post?.titre ?? "");
  const [type, setType] = useState(post?.type ?? "astuce");
  const [module, setModule] = useState(post?.module ?? "");
  const [cover, setCover] = useState<string | null>(post?.couverture ?? null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const content = useRef<JSONContent>((post?.content as JSONContent) ?? EMPTY);
  const onChange = useCallback((doc: JSONContent) => {
    content.current = doc;
  }, []);

  const onImage = useCallback(async () => {
    const file = await pickImage();
    if (!file) return null;
    try {
      const media = await uploadMedia(file, "publication");
      return { src: mediaUrl(media.id), alt: file.name.replace(/\.[a-z0-9]+$/i, "").slice(0, 120) };
    } catch (e) {
      setError(e instanceof Error ? e.message : "Envoi de l'image impossible.");
      return null;
    }
  }, []);

  async function chooseCover() {
    const file = await pickImage();
    if (!file) return;
    setError(null);
    try {
      setCover((await uploadMedia(file, "publication")).id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Envoi de l'image impossible.");
    }
  }

  async function save(publier: boolean) {
    setBusy(true);
    setError(null);
    const body = { titre: titre.trim(), content: content.current, type, module: module || null, couverture_id: cover, publier };
    try {
      if (post) {
        await api(`/publications/${post.id}`, { method: "PUT", body });
        router.push(`/fiches/p/${post.id}`);
      } else {
        const out = await api<{ id: string }>("/publications", { method: "POST", body });
        router.push(`/fiches/p/${out.id}`);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Enregistrement impossible.");
      setBusy(false);
    }
  }

  const published = post?.publiee ?? false;

  return (
    <div className="mx-auto max-w-3xl px-4 py-6">
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <p className="label">{post ? "Modifier la publication" : "Nouvelle publication"}</p>
        <span className="flex-1" />
        {!published && (
          <button type="button" className="btn-secondary py-2 text-sm" disabled={busy || titre.trim().length < 3} onClick={() => save(false)}>
            Enregistrer le brouillon
          </button>
        )}
        <button type="button" className="btn-primary py-2 text-sm" disabled={busy || titre.trim().length < 3} onClick={() => save(true)}>
          {published ? "Enregistrer" : "Publier"}
        </button>
      </div>
      {error && <p className="mb-3 rounded-xl bg-bad/10 px-3 py-2 text-sm text-bad">{error}</p>}
      {cover ? (
        <div className="relative mb-4 overflow-hidden rounded-2xl border border-border">
          {/* eslint-disable-next-line @next/next/no-img-element -- image servie avec le cookie de session */}
          <img src={mediaUrl(cover)} alt="Couverture" className="h-56 w-full object-cover" />
          <div className="absolute right-3 bottom-3 flex gap-2">
            <button type="button" className="btn-secondary py-1.5 text-sm" onClick={chooseCover}>
              Changer
            </button>
            {!post && (
              <button type="button" className="btn-secondary py-1.5 text-sm" onClick={() => setCover(null)}>
                Retirer
              </button>
            )}
          </div>
        </div>
      ) : (
        <button type="button" onClick={chooseCover} className="mb-4 w-full rounded-2xl border-2 border-dashed border-border py-6 text-sm text-muted hover:border-brand hover:text-brand">
          🖼 Ajouter une image de couverture (facultatif, 5 Mo)
        </button>
      )}
      <textarea
        rows={1}
        value={titre}
        maxLength={140}
        onChange={(e) => setTitre(e.target.value.replace(/\n/g, " "))}
        placeholder="Titre de votre publication"
        aria-label="Titre"
        className="field-sizing-content w-full resize-none bg-transparent font-display text-3xl font-bold outline-none placeholder:text-muted/50"
      />
      <div className="mt-3 mb-5 flex flex-wrap items-center gap-2">
        {Object.entries(POST_TYPES).map(([id, t]) => (
          <button
            key={id}
            type="button"
            aria-pressed={type === id}
            onClick={() => setType(id)}
            className={`rounded-full border px-3 py-1 text-sm ${type === id ? "border-brand bg-brand/10 font-semibold text-brand" : "border-border text-muted"}`}
          >
            {t.icon} {t.label}
          </button>
        ))}
        <select className="rounded-full border border-border bg-surface px-3 py-1 text-sm" value={module} onChange={(e) => setModule(e.target.value)} aria-label="Module concerné">
          <option value="">Module (facultatif)</option>
          {TRACKS.map((t) => (
            <optgroup key={t.code} label={t.label}>
              {MODULE_OPTIONS.filter((m) => m.track === t.label).map((m) => (
                <option key={m.code} value={m.code}>
                  {m.label}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      </div>
      <NoteEditor initial={(post?.content as JSONContent) ?? EMPTY} onChange={onChange} onImage={onImage} ariaLabel="Contenu de la publication" placeholder="Racontez, expliquez, montrez… (tapez « / » pour un titre, une liste, une image)" />
    </div>
  );
}
