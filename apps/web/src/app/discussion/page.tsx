"use client";

import { useCallback, useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";
import { useSession } from "@/lib/session";

type Room = {
  room: number;
  titre: string;
  moderateur: boolean;
  messages: { id: number; auteur: string; moi: boolean; body: string; at: string; masque: boolean }[];
};
const GRADES = ["Étudiant", "Stagiaire Odoo", "Consultant fonctionnel junior", "Développeur Odoo junior",
  "Consultant-développeur confirmé", "Expert technique", "Ingénieur DevOps Odoo", "Responsable SI"]; // prettier-ignore

function Chat() {
  const { user } = useSession();
  const [room, setRoom] = useState(user?.grade_level ?? 0);
  const [data, setData] = useState<Room | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Room>(`/chat/${room}`).then(setData, (e: ApiError) => setError(e.message));
  }, [room]);

  useEffect(() => {
    load();
    const timer = setInterval(load, 5000); // nouvelles toutes les 5 secondes
    return () => clearInterval(timer);
  }, [load]);

  async function send() {
    setError(null);
    try {
      await api(`/chat/${room}`, { method: "POST", body: { body: text } });
      setText("");
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Envoi impossible.");
    }
  }

  async function toggle(id: number) {
    await api(`/chat/messages/${id}/masquer`, { method: "POST" });
    load();
  }

  return (
    <div className="mx-auto flex max-w-3xl flex-col px-4 py-8">
      <p className="label">Discussion · espace par grade, modéré</p>
      <div className="mt-2 flex flex-wrap gap-2">
        {GRADES.slice(0, (user?.grade_level ?? 0) + 1).map((g, i) => (
          <button
            key={g}
            type="button"
            onClick={() => setRoom(i)}
            className={`rounded-full border px-3 py-1 text-xs ${room === i ? "border-brand bg-brand/10 text-brand" : "border-border"}`}
          >
            {g}
          </button>
        ))}
      </div>
      <ol className="panel mt-4 max-h-[60vh] min-h-64 space-y-3 overflow-y-auto p-4" aria-live="polite">
        {data?.messages.length === 0 && <li className="text-sm text-muted">Aucun message. Lancez la discussion !</li>}
        {data?.messages.map((m) => (
          <li key={m.id} className={`text-sm ${m.masque ? "opacity-40" : ""}`}>
            <span className={`font-medium ${m.moi ? "text-brand" : ""}`}>{m.auteur}</span>{" "}
            <span className="text-xs text-muted">
              {new Date(m.at).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}
            </span>
            {data.moderateur && (
              <button type="button" className="ml-2 text-xs text-muted underline" onClick={() => toggle(m.id)}>
                {m.masque ? "rétablir" : "masquer"}
              </button>
            )}
            <p className="whitespace-pre-line">{m.body}</p>
          </li>
        ))}
      </ol>
      {error && <p className="mt-2 text-sm text-bad">{error}</p>}
      <form
        className="mt-3 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim()) void send();
        }}
      >
        <input
          className="field"
          maxLength={1000}
          value={text}
          placeholder="Votre message (restez courtois, pas de données client réelles)"
          onChange={(e) => setText(e.target.value)}
          aria-label="Message"
        />
        <button type="submit" className="btn-primary" disabled={!text.trim()}>
          Envoyer
        </button>
      </form>
    </div>
  );
}

export default function DiscussionPage() {
  return (
    <RequireAuth>
      <Chat />
    </RequireAuth>
  );
}
