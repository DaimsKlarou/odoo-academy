"use client";

/**
 * Sélecteur d'emoji léger (aucune bibliothèque) : quelques catégories utiles en formation, recherche par mot-clé.
 * Utilisé par la zone de saisie de la messagerie et par les commentaires des publications.
 */

import { useCallback, useMemo, useState } from "react";
import { useDismiss } from "@/components/notes/blocks";

const SETS: { label: string; icon: string; items: string }[] = [
  { label: "Visages", icon: "😀", items: "😀 😃 😄 😁 😆 😅 🤣 😂 🙂 😉 😊 😇 🥰 😍 🤩 😘 😋 😜 🤪 🤗 🤭 🤫 🤔 🤐 😐 😏 😬 😌 😴 🤓 😎 🥳 😮 😲 🥺 😢 😭 😤 😡 🤯 😳 🥶 😱 🙄 😪 🤒 🤠" },
  { label: "Gestes", icon: "👍", items: "👍 👎 👏 🙌 🙏 🤝 💪 👊 ✊ ✌️ 🤞 🤟 👌 🤙 👋 ✋ 👀 🧠 🫶 ❤️ 🧡 💛 💚 💙 💜 🤍 💯 💥 ✨ 🔥 ⭐ 🌟" },
  { label: "Travail", icon: "💼", items: "💼 📈 📉 📊 🧾 💰 💳 🏦 🏭 🚚 📦 🛒 🏷️ 🧮 🗂️ 📁 📌 📎 📝 ✅ ☑️ ❌ ⚠️ ❓ ❗ 💡 🔍 🔧 ⚙️ 🛠️ 🐞 💻 🖥️ ⌨️ 🐍 🗄️ 🔐 🚀" },
  { label: "Fête", icon: "🎉", items: "🎉 🎊 🎈 🎁 🏆 🥇 🥈 🥉 🏅 🎓 📚 🎯 🏁 ⚔️ 🧩 🎮 ☕ 🍵 🥤 🍕 🍔 🍟 🍫 🍰 🌍 🌴 ☀️ 🌙 ⚡ 🌈" },
];

const WORDS: Record<string, string> = {
  "👍": "ok pouce bien oui", "😂": "rire mdr lol", "🙏": "merci svp", "👏": "bravo applaudir", "🎉": "fete bravo",
  "🔥": "feu top", "❤️": "coeur amour", "✅": "valide fait ok", "❌": "non erreur", "💡": "idee astuce",
  "🚀": "fusee lancement", "🏆": "coupe trophee victoire", "🎓": "diplome certificat", "💼": "travail offre emploi",
  "🐞": "bug erreur", "⚔️": "defi", "🏁": "challenge depart", "❓": "question", "☕": "cafe pause", "🤔": "reflechir",
}; // prettier-ignore

type Props = { onPick: (emoji: string) => void; label?: string; className?: string; up?: boolean };

export function EmojiPicker({ onPick, label = "Insérer un emoji", className = "", up = true }: Props) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState(0);
  const [query, setQuery] = useState("");
  const close = useCallback(() => setOpen(false), []);
  const ref = useDismiss(open, close);
  const list = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return SETS[tab].items.split(" ");
    return Object.entries(WORDS)
      .filter(([, words]) => words.includes(q))
      .map(([emoji]) => emoji);
  }, [tab, query]);

  return (
    <div ref={ref as React.RefObject<HTMLDivElement>} className={`relative ${className}`}>
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        title={label}
        onClick={() => setOpen((v) => !v)}
        className="grid h-10 w-10 place-items-center rounded-full text-xl text-muted transition hover:bg-brand/10 hover:text-brand"
      >
        <span aria-hidden>😊</span>
      </button>
      {open && (
        <div className={`panel absolute left-0 z-40 w-72 p-2 shadow-2xl ${up ? "bottom-12" : "top-12"}`} role="dialog" aria-label="Emoji">
          <input
            className="field mb-2 h-9 text-sm"
            placeholder="Rechercher (merci, bravo, bug…)"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Rechercher un emoji"
          />
          {!query && (
            <div className="mb-1 flex gap-1" role="tablist">
              {SETS.map((set, i) => (
                <button
                  key={set.label}
                  type="button"
                  role="tab"
                  aria-selected={tab === i}
                  title={set.label}
                  onClick={() => setTab(i)}
                  className={`flex-1 rounded-lg py-1 text-lg ${tab === i ? "bg-brand/15" : "hover:bg-brand/5"}`}
                >
                  {set.icon}
                </button>
              ))}
            </div>
          )}
          <div className="grid max-h-48 grid-cols-8 gap-0.5 overflow-y-auto">
            {list.map((emoji) => (
              <button
                key={emoji}
                type="button"
                className="grid h-8 w-8 place-items-center rounded-lg text-xl hover:bg-brand/10"
                onClick={() => {
                  onPick(emoji);
                  setOpen(false);
                }}
              >
                {emoji}
              </button>
            ))}
            {!list.length && <p className="col-span-8 p-2 text-xs text-muted">Aucun emoji pour « {query} ».</p>}
          </div>
        </div>
      )}
    </div>
  );
}
