"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

/**
 * Onglets « Labs | Bac à sable » : le rail n'a plus qu'une entrée Labs, le bac à sable s'ouvre d'ici.
 * Appelé par app/labs/page.tsx et app/bac-a-sable/page.tsx.
 */
const TABS = [
  { href: "/labs", label: "🧪 Labs" },
  { href: "/bac-a-sable", label: "🧰 Bac à sable" },
];

export function LabsTabs({ className = "" }: { className?: string }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Labs et bac à sable" className={`inline-flex rounded-full border border-border bg-surface p-1 text-sm ${className}`}>
      {TABS.map((tab) => {
        const active = pathname === tab.href || pathname.startsWith(`${tab.href}/`);
        return (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={active ? "page" : undefined}
            className={`rounded-full px-4 py-1.5 font-semibold transition ${
              active ? "bg-brand text-white shadow-sm dark:text-background" : "text-muted hover:text-foreground"
            }`}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}
