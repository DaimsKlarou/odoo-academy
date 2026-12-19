"use client";

/**
 * Messagerie façon WhatsApp : liste des discussions à gauche, conversation à droite (une seule colonne sur mobile).
 * `?c=<id>` ouvre directement une conversation (liens des notifications et des e-mails).
 */

import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { Sidebar } from "@/components/messagerie/sidebar";
import { Thread } from "@/components/messagerie/thread";
import { PseudoGate } from "@/components/pseudo-gate";
import { RequireAuth } from "@/components/require-auth";
import { api } from "@/lib/api";
import { type ConversationSummary, isStaff } from "@/lib/communaute";
import { useSession } from "@/lib/session";

const LIST_FAST_MS = 10_000;
const LIST_SLOW_MS = 30_000;

/** Change `?c=` sans recharger : Next relie l'historique natif à useSearchParams. Une entrée par conversation
 * ouverte, pour que le bouton retour du téléphone ramène à la liste. */
function setParam(id: number | null) {
  const url = new URL(window.location.href);
  if (id) url.searchParams.set("c", String(id));
  else url.searchParams.delete("c");
  if (id) window.history.pushState(null, "", url);
  else window.history.replaceState(null, "", url);
}

function Messenger() {
  const { user } = useSession();
  const [items, setItems] = useState<ConversationSummary[] | null>(null);
  const [requests, setRequests] = useState(0);
  // La conversation ouverte suit l'adresse (`?c=`) : liens des notifications et des e-mails, bouton retour.
  const selected = Number(useSearchParams().get("c")) || null;

  const refresh = useCallback(async () => {
    try {
      const [list, unread] = await Promise.all([
        api<ConversationSummary[]>("/messagerie/conversations"),
        api<{ messages: number; demandes: number }>("/messagerie/non-lus"),
      ]);
      setItems(list);
      setRequests(unread.demandes);
      window.dispatchEvent(new CustomEvent("messagerie:non-lus", { detail: unread }));
    } catch {
      setItems((current) => current ?? []);
    }
  }, []);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    const tick = async () => {
      await refresh();
      if (!stopped) timer = setTimeout(tick, document.visibilityState === "visible" ? LIST_FAST_MS : LIST_SLOW_MS);
    };
    tick();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [refresh]);

  const open = useCallback((id: number | null) => setParam(id), []);

  return (
    // Ancrée à l'écran (entre l'en-tête de 57 px, le rail de 96 px et la barre du bas sur mobile), comme une messagerie :
    // la page ne défile jamais, seule la conversation défile.
    <div className="fixed inset-x-0 top-[57px] bottom-0 z-20 grid min-h-0 grid-cols-1 grid-rows-1 bg-background pb-16 md:left-24 md:pb-0 md:grid-cols-[minmax(300px,380px)_1fr]">
      <div className={`min-h-0 ${selected ? "hidden md:block" : "block"}`}>
        <Sidebar items={items} selected={selected} onSelect={open} staff={isStaff(user?.role)} requests={requests} onChanged={refresh} />
      </div>
      <div className={`min-h-0 ${selected ? "block" : "hidden md:block"}`}>
        {selected ? (
          <Thread key={selected} convId={selected} onBack={() => open(null)} onActivity={refresh} />
        ) : (
          <div className="chat-bg-kairos grid h-full place-items-center p-8">
            <div className="max-w-sm rounded-2xl bg-surface/95 p-6 text-center shadow-sm">
              <p className="text-4xl" aria-hidden>
                💬
              </p>
              <h2 className="mt-2 font-display text-lg font-semibold">Vos échanges Kairos</h2>
              <p className="mt-1 text-sm text-muted">
                Écrivez à vos connexions, retrouvez l&apos;espace de votre grade et les groupes de challenges, d&apos;offres et de défis.
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default function MessageriePage() {
  return (
    <RequireAuth>
      <PseudoGate>
        <Suspense>
          <Messenger />
        </Suspense>
      </PseudoGate>
    </RequireAuth>
  );
}
