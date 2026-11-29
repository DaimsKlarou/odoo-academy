"use client";

import { useEffect, useState } from "react";
import { LessonContent } from "@/components/lesson-content";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";

type Note = { id: string; title: string; body: string; updated_at: string };

function download(name: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  link.click();
  URL.revokeObjectURL(url);
}

function Notes() {
  const [notes, setNotes] = useState<Note[]>([]);
  const [current, setCurrent] = useState<Note | null>(null);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [preview, setPreview] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    api<Note[]>("/notes").then(setNotes);
  }, []);

  function open(note: Note | null) {
    setCurrent(note);
    setTitle(note?.title ?? "");
    setBody(note?.body ?? "");
    setPreview(false);
    setMessage(null);
  }

  async function save() {
    try {
      const saved = current
        ? await api<Note>(`/notes/${current.id}`, { method: "PUT", body: { title, body } })
        : await api<Note>("/notes", { method: "POST", body: { title, body } });
      setNotes((all) => [saved, ...all.filter((n) => n.id !== saved.id)]);
      setCurrent(saved);
      setMessage("Enregistrée.");
    } catch (e) {
      setMessage(e instanceof ApiError ? e.message : "Enregistrement impossible.");
    }
  }

  async function remove() {
    if (!current || !window.confirm("Supprimer cette note ?")) return;
    await api(`/notes/${current.id}`, { method: "DELETE" });
    setNotes((all) => all.filter((n) => n.id !== current.id));
    open(null);
  }

  const markdown = notes.map((n) => `# ${n.title}\n\n${n.body}\n`).join("\n---\n\n");
  return (
    <div className="mx-auto grid max-w-6xl gap-6 px-4 py-8 md:grid-cols-[16rem_1fr]">
      <aside>
        <p className="label">Bloc-notes</p>
        <button type="button" className="btn-primary mt-3 w-full" onClick={() => open(null)}>
          Nouvelle note
        </button>
        <ul className="mt-4 space-y-1">
          {notes.map((n) => (
            <li key={n.id}>
              <button
                type="button"
                onClick={() => open(n)}
                className={`w-full truncate rounded-lg px-3 py-2 text-left text-sm ${
                  current?.id === n.id ? "bg-brand/10 text-brand" : "hover:bg-surface"
                }`}
              >
                {n.title}
              </button>
            </li>
          ))}
        </ul>
        {notes.length > 0 && (
          <button
            type="button"
            className="mt-4 text-sm text-brand underline"
            onClick={() => download("notes-odoo-academy.md", markdown, "text/markdown")}
          >
            Exporter en Markdown
          </button>
        )}
      </aside>
      <section className="panel p-5">
        <input
          className="field text-lg font-semibold"
          placeholder="Titre"
          maxLength={120}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <div className="mt-3 flex gap-3 text-sm">
          <button type="button" className={preview ? "text-muted" : "text-brand"} onClick={() => setPreview(false)}>
            Écrire
          </button>
          <button type="button" className={preview ? "text-brand" : "text-muted"} onClick={() => setPreview(true)}>
            Aperçu
          </button>
        </div>
        {preview ? (
          <div className="mt-3 min-h-64">
            <LessonContent source={body} />
          </div>
        ) : (
          <textarea
            className="field mt-3 min-h-64 font-mono text-sm"
            placeholder={"## Titre\n- liste, **gras**, `code`"}
            maxLength={20000}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            aria-label="Contenu de la note"
          />
        )}
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button type="button" className="btn-primary" disabled={!title.trim()} onClick={save}>
            Enregistrer
          </button>
          {current && (
            <button type="button" className="btn-secondary" onClick={remove}>
              Supprimer
            </button>
          )}
          {message && <span className="text-sm text-muted">{message}</span>}
        </div>
      </section>
    </div>
  );
}

export default function NotesPage() {
  return (
    <RequireAuth>
      <Notes />
    </RequireAuth>
  );
}
