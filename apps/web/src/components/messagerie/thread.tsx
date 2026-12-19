"use client";

/**
 * Conversation ouverte, façon WhatsApp : bulles, réponses citées, réactions, « vu » (✓✓), images, cartes de
 * challenge / offre / défi, fond personnalisé. Relève toutes les 4 s quand l'onglet est visible, 30 s sinon.
 */

import { ArrowLeftIcon, EllipsisVerticalIcon, PaperAirplaneIcon, PhotoIcon, XMarkIcon } from "@heroicons/react/24/outline";
import Link from "next/link";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { EmojiPicker } from "@/components/messagerie/emoji-picker";
import { useDismiss } from "@/components/notes/blocks";
import { ReportDialog } from "@/components/report-dialog";
import { MemberAvatar } from "@/components/user-avatar";
import { ApiError, api } from "@/lib/api";
import {
  CARD_TYPES,
  type Card,
  type ChatMessage,
  type ConversationData,
  type ConversationHeader,
  REACTIONS,
  dayLabel,
  mediaUrl,
  pickImage,
  timeOf,
  uploadMedia,
} from "@/lib/communaute";

export const BACKGROUNDS: { id: string; label: string }[] = [
  { id: "kairos", label: "Kairos" },
  { id: "uni", label: "Uni" },
  { id: "prune", label: "Prune" },
  { id: "sarcelle", label: "Sarcelle" },
  { id: "ambre", label: "Ambre" },
  { id: "menthe", label: "Menthe" },
  { id: "sable", label: "Sable" },
  { id: "aurore", label: "Aurore" },
  { id: "nuit", label: "Nuit" },
];

const FAST_MS = 4_000;
const SLOW_MS = 30_000;

function merge(current: ChatMessage[], incoming: ChatMessage[]): ChatMessage[] {
  const byId = new Map(current.map((m) => [m.id, m]));
  for (const m of incoming) byId.set(m.id, m);
  return [...byId.values()].sort((a, b) => a.id - b.id);
}

type Props = { convId: number; onBack: () => void; onActivity: () => void };

export function Thread({ convId, onBack, onActivity }: Props) {
  const [conv, setConv] = useState<ConversationHeader | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [older, setOlder] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [replyTo, setReplyTo] = useState<ChatMessage | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const [reporting, setReporting] = useState<number | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const stick = useRef(true);
  const lastSeen = useRef(0);

  const load = useCallback(async () => {
    try {
      const data = await api<ConversationData>(`/messagerie/conversations/${convId}`);
      setConv(data.conversation);
      setMessages((prev) => merge(prev, data.messages));
      setOlder((o) => o || data.plus_anciens);
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError && e.status === 404 ? "Cette conversation n'est plus disponible." : "Connexion perdue, nouvelle tentative…");
    }
  }, [convId]);

  // Ouverture et relève régulière.
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    const tick = async () => {
      await load();
      if (!stopped) timer = setTimeout(tick, document.visibilityState === "visible" ? FAST_MS : SLOW_MS);
    };
    tick();
    const onVisible = () => {
      if (document.visibilityState === "visible") {
        clearTimeout(timer);
        tick();
      }
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      stopped = true;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [load]);

  // Marque comme lu le dernier message reçu, quand la conversation est à l'écran.
  const newest = messages.length ? messages[messages.length - 1].id : 0;
  useEffect(() => {
    if (!conv || !newest || newest <= conv.dernier_lu || newest <= lastSeen.current) return;
    if (document.visibilityState !== "visible") return;
    lastSeen.current = newest;
    api(`/messagerie/conversations/${convId}/lu`, { method: "POST", body: { message_id: newest } })
      .then(onActivity)
      .catch(() => undefined);
  }, [conv, newest, convId, onActivity]);

  // Reste en bas quand on y est déjà (nouveaux messages), comme une messagerie.
  useLayoutEffect(() => {
    const el = scroller.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [messages]);

  async function loadOlder() {
    const first = messages[0]?.id;
    if (!first) return;
    const el = scroller.current;
    const before = el ? el.scrollHeight - el.scrollTop : 0;
    const data = await api<ConversationData>(`/messagerie/conversations/${convId}?before=${first}`);
    stick.current = false;
    setMessages((prev) => merge(prev, data.messages));
    setOlder(data.plus_anciens);
    requestAnimationFrame(() => {
      if (el) el.scrollTop = el.scrollHeight - before;
    });
  }

  async function act(path: string, body?: unknown, method: "POST" | "DELETE" = "POST") {
    try {
      await api(path, { method, body });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action impossible.");
    }
  }

  async function changeBackground(fond: string) {
    const out = await api<{ fond: string | null }>(`/messagerie/conversations/${convId}/fond`, { method: "PUT", body: { fond } });
    setConv((c) => (c ? { ...c, fond: out.fond } : c));
    onActivity();
  }

  const background = `chat-bg-${conv?.fond ?? "kairos"}`;
  const nightText = conv?.fond === "nuit";

  return (
    <section className="flex h-full min-h-0 flex-col" aria-label={conv ? `Conversation ${conv.titre}` : "Conversation"}>
      <ThreadHeader conv={conv} onBack={onBack} onBackground={changeBackground} onLeft={onBack} onActivity={onActivity} />
      <div
        ref={scroller}
        className={`min-h-0 flex-1 overflow-y-auto px-3 py-4 sm:px-6 ${background}`}
        onScroll={(e) => {
          const el = e.currentTarget;
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}
      >
        {older && (
          <div className="mb-3 text-center">
            <button type="button" className="chip bg-surface" onClick={loadOlder}>
              Messages précédents
            </button>
          </div>
        )}
        {!messages.length && conv && (
          <p className={`mx-auto mt-10 max-w-xs rounded-xl bg-surface/90 p-4 text-center text-sm ${nightText ? "" : "text-muted"}`}>
            {conv.type === "prive" ? `Dites bonjour à ${conv.titre} 👋` : "Aucun message pour l'instant. Lancez la discussion !"}
          </p>
        )}
        <ol className="space-y-1.5">
          {messages.map((m, i) => {
            const prev = messages[i - 1];
            const newDay = !prev || new Date(prev.at).toDateString() !== new Date(m.at).toDateString();
            const grouped = !newDay && prev && prev.auteur?.pseudo === m.auteur?.pseudo && !prev.carte;
            return (
              <li key={m.id}>
                {newDay && (
                  <div className="my-3 text-center">
                    <span className="rounded-lg bg-surface/95 px-3 py-1 text-xs font-medium text-muted shadow-sm">{dayLabel(m.at)}</span>
                  </div>
                )}
                <Bubble
                  m={m}
                  conv={conv}
                  onMedia={() => {
                    const el = scroller.current;
                    if (el && stick.current) el.scrollTop = el.scrollHeight;
                  }}
                  grouped={Boolean(grouped)}
                  open={active === m.id}
                  onToggle={() => setActive((a) => (a === m.id ? null : m.id))}
                  onReply={() => setReplyTo(m)}
                  onReact={(emoji) => act(`/messagerie/messages/${m.id}/reactions`, { emoji })}
                  onJoin={() => act(`/messagerie/messages/${m.id}/participer`)}
                  onDelete={() => act(`/messagerie/messages/${m.id}`, undefined, "DELETE")}
                  onHide={() => act(`/messagerie/messages/${m.id}/masquer`)}
                  onReport={() => setReporting(m.id)}
                />
              </li>
            );
          })}
        </ol>
      </div>
      {error && <p className="bg-bad/10 px-4 py-1.5 text-center text-xs text-bad">{error}</p>}
      {conv &&
        (conv.ecriture_bloquee ? (
          <p className="border-t border-border bg-surface px-4 py-3 text-center text-sm text-muted">{conv.ecriture_bloquee}</p>
        ) : (
          <Composer
            conv={conv}
            replyTo={replyTo}
            onCancelReply={() => setReplyTo(null)}
            onSent={async () => {
              setReplyTo(null);
              stick.current = true;
              await load();
              onActivity();
            }}
          />
        ))}
      {reporting !== null && <ReportDialog path={`/messagerie/messages/${reporting}/signaler`} what="ce message" onClose={() => setReporting(null)} />}
    </section>
  );
}

// ---------- En-tête ----------

function ThreadHeader({
  conv,
  onBack,
  onBackground,
  onLeft,
  onActivity,
}: {
  conv: ConversationHeader | null;
  onBack: () => void;
  onBackground: (fond: string) => void;
  onLeft: () => void;
  onActivity: () => void;
}) {
  const [menu, setMenu] = useState(false);
  const [members, setMembers] = useState<{ pseudo: string; avatar_version: number; grade_titre: string; role: string }[] | null>(null);
  const close = useCallback(() => setMenu(false), []);
  const ref = useDismiss(menu, close);
  if (!conv) return <header className="h-16 border-b border-border bg-surface" />;

  async function showMembers() {
    setMembers(await api(`/messagerie/conversations/${conv!.id}/membres`));
    setMenu(false);
  }

  async function leave() {
    if (conv?.type !== "groupe") return;
    const me = await api<{ pseudo: string | null }>("/me");
    if (!me.pseudo) return;
    await api(`/messagerie/groupes/${conv.id}/membres/${encodeURIComponent(me.pseudo)}`, { method: "DELETE" });
    onActivity();
    onLeft();
  }

  const subtitle =
    conv.type === "prive"
      ? conv.autre?.grade_titre
      : `${conv.membres} membre${conv.membres > 1 ? "s" : ""}${conv.annonce ? " · annonces de l'équipe" : ""}`;

  return (
    <header className="relative flex h-16 shrink-0 items-center gap-3 border-b border-border bg-surface px-3 sm:px-4">
      <button type="button" className="grid h-9 w-9 place-items-center rounded-full hover:bg-brand/10 md:hidden" aria-label="Retour aux discussions" onClick={onBack}>
        <ArrowLeftIcon className="h-5 w-5" />
      </button>
      {conv.autre ? (
        <Link href={`/membres/${encodeURIComponent(conv.autre.pseudo)}`} className="flex min-w-0 items-center gap-3">
          <MemberAvatar member={conv.autre} size={40} />
          <span className="min-w-0">
            <span className="block truncate font-semibold">{conv.titre}</span>
            <span className="block truncate text-xs text-muted">{subtitle}</span>
          </span>
        </Link>
      ) : (
        <button type="button" className="flex min-w-0 items-center gap-3 text-left" onClick={showMembers}>
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand/10 text-xl" aria-hidden>
            {conv.icone ?? "💬"}
          </span>
          <span className="min-w-0">
            <span className="block truncate font-semibold">{conv.titre}</span>
            <span className="block truncate text-xs text-muted">{subtitle}</span>
          </span>
        </button>
      )}
      <span className="flex-1" />
      <div ref={ref as React.RefObject<HTMLDivElement>} className="relative">
        <button type="button" className="grid h-9 w-9 place-items-center rounded-full hover:bg-brand/10" aria-label="Options de la conversation" aria-expanded={menu} onClick={() => setMenu((v) => !v)}>
          <EllipsisVerticalIcon className="h-5 w-5" />
        </button>
        {menu && (
          <div className="panel absolute right-0 top-11 z-30 w-64 p-2 shadow-2xl">
            <p className="label px-2 pb-1.5">Fond de la conversation</p>
            <div className="grid grid-cols-3 gap-1.5 px-1">
              {BACKGROUNDS.map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => onBackground(b.id)}
                  aria-pressed={(conv.fond ?? "kairos") === b.id}
                  className={`chat-bg-${b.id} h-12 rounded-lg border-2 text-[11px] font-semibold ${b.id === "nuit" ? "text-white" : ""} ${(conv.fond ?? "kairos") === b.id ? "border-brand" : "border-border"}`}
                >
                  {b.label}
                </button>
              ))}
            </div>
            <hr className="my-2 border-border" />
            {conv.type !== "prive" && (
              <button type="button" className="block w-full rounded-lg px-2 py-1.5 text-left text-sm hover:bg-brand/10" onClick={showMembers}>
                Voir les membres
              </button>
            )}
            {conv.autre && (
              <Link className="block rounded-lg px-2 py-1.5 text-sm hover:bg-brand/10" href={`/membres/${encodeURIComponent(conv.autre.pseudo)}`}>
                Voir le profil
              </Link>
            )}
            {conv.type === "groupe" && (
              <button type="button" className="block w-full rounded-lg px-2 py-1.5 text-left text-sm text-bad hover:bg-bad/10" onClick={leave}>
                Quitter le groupe
              </button>
            )}
          </div>
        )}
      </div>
      {members && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label="Membres">
          <div className="panel max-h-[80vh] w-full max-w-sm overflow-hidden shadow-2xl">
            <div className="flex items-center justify-between border-b border-border px-4 py-3">
              <h2 className="font-semibold">
                {conv.titre} · {members.length} membre{members.length > 1 ? "s" : ""}
              </h2>
              <button type="button" aria-label="Fermer" onClick={() => setMembers(null)} className="grid h-8 w-8 place-items-center rounded-full hover:bg-brand/10">
                <XMarkIcon className="h-5 w-5" />
              </button>
            </div>
            {conv.description && <p className="border-b border-border px-4 py-2 text-sm text-muted">{conv.description}</p>}
            <ul className="max-h-[60vh] overflow-y-auto p-2">
              {members.map((m) => (
                <li key={m.pseudo}>
                  <Link href={`/membres/${encodeURIComponent(m.pseudo)}`} className="flex items-center gap-3 rounded-xl px-2 py-2 hover:bg-brand/5">
                    <MemberAvatar member={m} size={36} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold">{m.pseudo}</span>
                      <span className="block truncate text-xs text-muted">{m.grade_titre}</span>
                    </span>
                    {m.role === "admin" && <span className="chip">Animateur</span>}
                  </Link>
                </li>
              ))}
              {!members.length && <li className="p-3 text-sm text-muted">Les membres apparaissent ici dès leur première visite.</li>}
            </ul>
          </div>
        </div>
      )}
    </header>
  );
}

// ---------- Bulle ----------

type BubbleProps = {
  m: ChatMessage;
  /** Une image vient de s'afficher : la conversation reste collée en bas si elle l'était. */
  onMedia: () => void;
  conv: ConversationHeader | null;
  grouped: boolean;
  open: boolean;
  onToggle: () => void;
  onReply: () => void;
  onReact: (emoji: string) => void;
  onJoin: () => void;
  onDelete: () => void;
  onHide: () => void;
  onReport: () => void;
};

function Bubble({ m, conv, onMedia, grouped, open, onToggle, onReply, onReact, onJoin, onDelete, onHide, onReport }: BubbleProps) {
  const [confirm, setConfirm] = useState(false);
  const showAuthor = conv?.type !== "prive" && !m.moi && !grouped;
  const seen = conv?.type === "prive" && m.moi && conv.lu_par_autre !== null && conv.lu_par_autre >= m.id;

  if (m.carte) return <CardBubble m={m} card={m.carte} onJoin={onJoin} />;

  return (
    <div id={`m-${m.id}`} className={`group flex scroll-mt-24 items-end gap-2 ${m.moi ? "justify-end" : "justify-start"} ${grouped ? "" : "mt-2"}`}>
      {!m.moi && conv?.type !== "prive" && (
        <span className="w-8 shrink-0">
          {!grouped && m.auteur && (
            <Link href={`/membres/${encodeURIComponent(m.auteur.pseudo)}`} aria-label={`Profil de ${m.auteur.pseudo}`}>
              <MemberAvatar member={m.auteur} size={32} />
            </Link>
          )}
        </span>
      )}
      <div className={`relative max-w-[82%] sm:max-w-[68%] ${m.moi ? "items-end" : "items-start"} flex flex-col`}>
        <div
          onClick={onToggle}
          className={`rounded-2xl px-3 py-2 text-[15px] shadow-sm ${m.moi ? "rounded-br-md bg-[color-mix(in_oklab,var(--brand)_18%,var(--surface))]" : "rounded-bl-md bg-surface"} ${m.masque ? "opacity-60" : ""}`}
        >
          {showAuthor && m.auteur && (
            <Link href={`/membres/${encodeURIComponent(m.auteur.pseudo)}`} className="mb-0.5 block text-xs font-semibold text-teal" onClick={(e) => e.stopPropagation()}>
              {m.auteur.pseudo}
              {m.auteur.equipe && <span className="ml-1 rounded bg-teal/10 px-1 text-[10px]">Équipe</span>}
            </Link>
          )}
          {m.reponse && (
            <a
              href={`#m-${m.reponse.id}`}
              onClick={(e) => e.stopPropagation()}
              className="mb-1 block rounded-lg border-l-4 border-teal bg-black/5 px-2 py-1 text-xs dark:bg-white/5"
            >
              <span className="block font-semibold text-teal">{m.reponse.auteur ?? "Message"}</span>
              <span className="line-clamp-2 text-muted">{m.reponse.extrait}</span>
            </a>
          )}
          {m.supprime ? (
            <p className="text-sm text-muted italic">🚫 Message supprimé</p>
          ) : (
            <>
              {m.image && (
                // eslint-disable-next-line @next/next/no-img-element -- image privée servie avec le cookie de session
                <img
                  src={mediaUrl(m.image.id)}
                  width={m.image.largeur}
                  height={m.image.hauteur}
                  alt="Image envoyée"
                  loading="lazy"
                  onLoad={onMedia}
                  className="mb-1 max-h-80 w-auto max-w-full rounded-xl object-contain"
                />
              )}
              {m.body && (
                <p className="break-words whitespace-pre-wrap">
                  {m.body}
                </p>
              )}
            </>
          )}
          <span className="mt-0.5 flex items-center justify-end gap-1 text-[11px] text-muted">
            {m.masque && <span>masqué ·</span>}
            {timeOf(m.at)}
            {m.moi && conv?.type === "prive" && (
              <span aria-label={seen ? "Vu" : "Envoyé"} className={seen ? "font-bold text-teal" : ""}>
                {seen ? "✓✓" : "✓"}
              </span>
            )}
          </span>
        </div>
        {m.reactions.length > 0 && (
          <div className={`-mt-1.5 flex gap-1 ${m.moi ? "mr-2" : "ml-2"}`}>
            {m.reactions.map((r) => (
              <button
                key={r.emoji}
                type="button"
                onClick={() => onReact(r.emoji)}
                className={`rounded-full border px-1.5 text-xs shadow-sm ${r.moi ? "border-brand bg-brand/10" : "border-border bg-surface"}`}
                aria-label={`${r.emoji} ${r.n}`}
              >
                {r.emoji} {r.n > 1 && r.n}
              </button>
            ))}
          </div>
        )}
        {!m.supprime && (
          <div
            className={`absolute -top-9 z-10 items-center gap-0.5 rounded-full border border-border bg-surface px-1 py-0.5 shadow-lg ${m.moi ? "right-0" : "left-0"} ${open ? "flex" : "hidden group-hover:flex"}`}
          >
            {REACTIONS.map((emoji) => (
              <button key={emoji} type="button" className="grid h-7 w-7 place-items-center rounded-full text-base hover:bg-brand/10" onClick={() => onReact(emoji)} aria-label={`Réagir ${emoji}`}>
                {emoji}
              </button>
            ))}
            <span className="mx-0.5 h-5 w-px bg-border" />
            <button type="button" className="rounded-full px-2 py-1 text-xs font-medium hover:bg-brand/10" onClick={onReply}>
              Répondre
            </button>
            {m.moi ? (
              <button type="button" className="rounded-full px-2 py-1 text-xs font-medium text-bad hover:bg-bad/10" onClick={() => (confirm ? onDelete() : setConfirm(true))}>
                {confirm ? "Confirmer" : "Supprimer"}
              </button>
            ) : (
              <>
                {conv?.animateur && (
                  <button type="button" className="rounded-full px-2 py-1 text-xs font-medium hover:bg-brand/10" onClick={onHide}>
                    {m.masque ? "Afficher" : "Masquer"}
                  </button>
                )}
                <button type="button" className="rounded-full px-2 py-1 text-xs font-medium hover:bg-brand/10" onClick={onReport}>
                  Signaler
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function CardBubble({ m, card, onJoin }: { m: ChatMessage; card: Card; onJoin: () => void }) {
  const meta = CARD_TYPES[card.type];
  const due = card.echeance ? new Date(card.echeance) : null;
  return (
    <div className="my-3 flex justify-center">
      <article className="panel w-full max-w-md overflow-hidden">
        <div className="flex items-center gap-2 bg-gradient-to-r from-brand to-teal px-4 py-2 text-white">
          <span aria-hidden className="text-lg">
            {meta.icon}
          </span>
          <span className="text-xs font-bold tracking-wide uppercase">{meta.label}</span>
          <span className="ml-auto text-[11px] opacity-90">{m.auteur ? `par ${m.auteur.pseudo}` : ""}</span>
        </div>
        <div className="p-4">
          <h3 className="font-display text-lg font-semibold">{card.titre}</h3>
          {card.description && <p className="mt-1 text-sm whitespace-pre-wrap text-muted">{card.description}</p>}
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted">
            {due && <span className="chip">⏳ jusqu&apos;au {due.toLocaleDateString("fr-FR", { day: "numeric", month: "long" })}</span>}
            <span className="chip">
              👥 {card.participants} participant{card.participants > 1 ? "s" : ""}
            </span>
            {card.lien && (
              <a className="chip text-brand hover:border-brand" href={card.lien} target="_blank" rel="noopener noreferrer nofollow">
                Ouvrir le lien ↗
              </a>
            )}
          </div>
          <button type="button" className={`mt-4 w-full ${card.moi_participe ? "btn-secondary" : "btn-primary"}`} onClick={onJoin} aria-pressed={card.moi_participe}>
            {card.moi_participe ? "✓ Inscrit · se retirer" : meta.action}
          </button>
        </div>
      </article>
    </div>
  );
}

// ---------- Saisie ----------

function Composer({ conv, replyTo, onCancelReply, onSent }: { conv: ConversationHeader; replyTo: ChatMessage | null; onCancelReply: () => void; onSent: () => Promise<void> }) {
  const [body, setBody] = useState("");
  const [image, setImage] = useState<{ id: string; preview: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cardOpen, setCardOpen] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (replyTo) area.current?.focus();
  }, [replyTo]);

  async function attach() {
    const file = await pickImage();
    if (!file) return;
    setError(null);
    setBusy(true);
    try {
      const media = await uploadMedia(file, "message");
      setImage({ id: media.id, preview: URL.createObjectURL(file) });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Envoi de l'image impossible.");
    } finally {
      setBusy(false);
    }
  }

  async function send(extra?: { carte: Record<string, unknown> }) {
    const text = body.trim();
    if (!extra && !text && !image) return;
    setBusy(true);
    setError(null);
    try {
      await api(`/messagerie/conversations/${conv.id}/messages`, {
        method: "POST",
        body: extra ?? { body: text, image_id: image?.id ?? null, reply_to: replyTo?.id ?? null },
      });
      if (!extra) {
        setBody("");
        if (image) URL.revokeObjectURL(image.preview);
        setImage(null);
      }
      setCardOpen(false);
      await onSent();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Envoi impossible.");
    } finally {
      setBusy(false);
      area.current?.focus();
    }
  }

  const canCard = conv.animateur && conv.type !== "prive";

  return (
    <div className="shrink-0 border-t border-border bg-surface px-2 py-2 sm:px-4">
      {replyTo && (
        <div className="mb-2 flex items-start gap-2 rounded-xl border-l-4 border-teal bg-background px-3 py-1.5 text-xs">
          <span className="min-w-0 flex-1">
            <span className="block font-semibold text-teal">Répondre à {replyTo.moi ? "vous-même" : (replyTo.auteur?.pseudo ?? "ce message")}</span>
            <span className="line-clamp-1 text-muted">{replyTo.body || "📷 Photo"}</span>
          </span>
          <button type="button" aria-label="Annuler la réponse" onClick={onCancelReply}>
            <XMarkIcon className="h-4 w-4" />
          </button>
        </div>
      )}
      {image && (
        <div className="relative mb-2 inline-block">
          {/* eslint-disable-next-line @next/next/no-img-element -- aperçu local (blob:) avant envoi */}
          <img src={image.preview} alt="Image à envoyer" className="h-24 rounded-xl border border-border object-cover" />
          <button type="button" aria-label="Retirer l'image" onClick={() => setImage(null)} className="absolute -top-2 -right-2 grid h-6 w-6 place-items-center rounded-full bg-foreground text-background">
            <XMarkIcon className="h-4 w-4" />
          </button>
        </div>
      )}
      {cardOpen && <CardForm busy={busy} onCancel={() => setCardOpen(false)} onSubmit={(carte) => send({ carte })} />}
      {error && <p className="mb-1 text-xs text-bad">{error}</p>}
      <div className="flex items-end gap-1">
        <EmojiPicker onPick={(e) => setBody((b) => b + e)} />
        <button type="button" onClick={attach} disabled={busy} aria-label="Joindre une image" title="Joindre une image (5 Mo)" className="grid h-10 w-10 place-items-center rounded-full text-muted hover:bg-brand/10 hover:text-brand">
          <PhotoIcon className="h-6 w-6" />
        </button>
        {canCard && (
          <button type="button" onClick={() => setCardOpen((v) => !v)} aria-label="Publier une carte challenge, offre ou défi" title="Carte challenge / offre / défi" className="grid h-10 w-10 place-items-center rounded-full text-lg hover:bg-brand/10">
            📌
          </button>
        )}
        <textarea
          ref={area}
          rows={1}
          value={body}
          maxLength={2000}
          onChange={(e) => setBody(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              send();
            }
          }}
          placeholder="Écrire un message"
          aria-label="Votre message"
          className="max-h-36 min-h-10 flex-1 resize-none rounded-2xl border border-border bg-background px-4 py-2 text-[15px] outline-none focus:border-brand"
        />
        <button
          type="button"
          onClick={() => send()}
          disabled={busy || (!body.trim() && !image)}
          aria-label="Envoyer"
          className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-gradient-to-br from-brand to-teal text-white shadow-md disabled:opacity-50"
        >
          <PaperAirplaneIcon className="h-5 w-5" />
        </button>
      </div>
    </div>
  );
}

function CardForm({ busy, onCancel, onSubmit }: { busy: boolean; onCancel: () => void; onSubmit: (card: Record<string, unknown>) => void }) {
  const [type, setType] = useState<Card["type"]>("challenge");
  const [titre, setTitre] = useState("");
  const [description, setDescription] = useState("");
  const [echeance, setEcheance] = useState("");
  const [lien, setLien] = useState("");
  return (
    <form
      className="mb-2 rounded-xl border border-border bg-background p-3"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({
          type,
          titre: titre.trim(),
          description: description.trim(),
          echeance: echeance ? new Date(`${echeance}T23:59:00`).toISOString() : null,
          lien: lien.trim() || null,
        });
      }}
    >
      <div className="flex gap-1.5" role="radiogroup" aria-label="Type de carte">
        {(Object.keys(CARD_TYPES) as Card["type"][]).map((t) => (
          <button key={t} type="button" role="radio" aria-checked={type === t} onClick={() => setType(t)} className={`chip ${type === t ? "border-brand bg-brand/10 text-brand" : ""}`}>
            {CARD_TYPES[t].icon} {CARD_TYPES[t].label}
          </button>
        ))}
      </div>
      <input className="field text-sm" placeholder="Titre (ex. Cycle achat complet en 30 min)" value={titre} onChange={(e) => setTitre(e.target.value)} maxLength={100} required minLength={3} />
      <textarea className="field min-h-16 text-sm" placeholder="Consignes, conditions, récompense…" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={1000} />
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="text-xs text-muted">
          Échéance (facultatif)
          <input type="date" className="field text-sm" value={echeance} onChange={(e) => setEcheance(e.target.value)} />
        </label>
        <label className="text-xs text-muted">
          Lien (facultatif)
          <input type="url" className="field text-sm" placeholder="https://…" value={lien} onChange={(e) => setLien(e.target.value)} />
        </label>
      </div>
      <div className="mt-2 flex justify-end gap-2">
        <button type="button" className="btn-secondary py-1.5 text-sm" onClick={onCancel}>
          Annuler
        </button>
        <button type="submit" className="btn-primary py-1.5 text-sm" disabled={busy || titre.trim().length < 3}>
          Publier la carte
        </button>
      </div>
    </form>
  );
}
