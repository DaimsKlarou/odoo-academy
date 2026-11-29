"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSession } from "@/lib/session";

/** Rail de navigation du « plan de travail » (à gauche ; barre en bas sur mobile). */
const ITEMS: { href: string; label: string; icon: string; soon?: boolean; desktop?: boolean }[] = [
  { href: "/campus", label: "Campus", icon: "◎" },
  { href: "/parcours", label: "Parcours", icon: "≡" },
  { href: "/academie", label: "Cours", icon: "✐" },
  { href: "/labs", label: "Labs", icon: "▣" },
  { href: "/aventure", label: "Aventure", icon: "⛰" },
  { href: "/fiches", label: "Fiches", icon: "❐", desktop: true },
  { href: "/entrainement", label: "Entraîn.", icon: "◇", desktop: true },
  { href: "/notes", label: "Notes", icon: "✎", desktop: true },
  { href: "/ville", label: "Ville", icon: "⌂", desktop: true },
  { href: "/vitrine", label: "Vitrine", icon: "✦" },
  { href: "/classement", label: "Classement", icon: "▤", desktop: true },
  { href: "/discussion", label: "Discussion", icon: "☏", desktop: true },
  { href: "/reglages", label: "Réglages", icon: "⚙" },
];

export function Rail() {
  const { user } = useSession();
  const pathname = usePathname();
  if (!user) return null;

  return (
    <nav
      aria-label="Navigation principale"
      className="fixed inset-x-0 bottom-0 z-30 flex justify-around border-t border-border bg-surface md:static md:w-24 md:flex-col md:justify-start md:gap-1 md:border-t-0 md:border-r md:py-3"
    >
      {ITEMS.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        const className = `flex-col items-center gap-0.5 px-1 py-2 text-[11px] font-condensed md:mx-2 md:rounded-lg ${
          active ? "text-brand md:bg-brand/10" : "text-muted hover:text-foreground"
        } ${item.soon || item.desktop ? "hidden md:flex" : "flex"}`;
        if (item.soon) {
          return (
            <span key={item.href} className={`${className} cursor-not-allowed opacity-50`} title="Bientôt disponible">
              <span aria-hidden className="text-lg leading-none">
                {item.icon}
              </span>
              {item.label}
            </span>
          );
        }
        return (
          <Link key={item.href} href={item.href} className={className} aria-current={active ? "page" : undefined}>
            <span aria-hidden className="text-lg leading-none">
              {item.icon}
            </span>
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
