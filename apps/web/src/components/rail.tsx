"use client";

import {
  AcademicCapIcon,
  BeakerIcon,
  BoltIcon,
  BuildingOffice2Icon,
  ChartBarIcon,
  ChatBubbleLeftRightIcon,
  Cog6ToothIcon,
  DocumentTextIcon,
  FlagIcon,
  HomeIcon,
  MapIcon,
  PencilSquareIcon,
  TrophyIcon,
} from "@heroicons/react/24/outline";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ComponentType, SVGProps } from "react";
import { useSession } from "@/lib/session";

type Icon = ComponentType<SVGProps<SVGSVGElement>>;

/** Rail de navigation du « plan de travail » (à gauche ; barre en bas sur mobile). */
const ITEMS: { href: string; label: string; icon: Icon; desktop?: boolean }[] = [
  { href: "/campus", label: "Campus", icon: HomeIcon },
  { href: "/parcours", label: "Parcours", icon: MapIcon },
  { href: "/academie", label: "Cours", icon: AcademicCapIcon },
  { href: "/labs", label: "Labs", icon: BeakerIcon },
  { href: "/aventure", label: "Aventure", icon: FlagIcon },
  { href: "/fiches", label: "Fiches", icon: DocumentTextIcon, desktop: true },
  { href: "/entrainement", label: "Entraîn.", icon: BoltIcon, desktop: true },
  { href: "/notes", label: "Notes", icon: PencilSquareIcon, desktop: true },
  { href: "/ville", label: "Ville", icon: BuildingOffice2Icon, desktop: true },
  { href: "/vitrine", label: "Vitrine", icon: TrophyIcon },
  { href: "/classement", label: "Classement", icon: ChartBarIcon, desktop: true },
  { href: "/discussion", label: "Discussion", icon: ChatBubbleLeftRightIcon, desktop: true },
  { href: "/reglages", label: "Réglages", icon: Cog6ToothIcon },
];

export function Rail() {
  const { user } = useSession();
  const pathname = usePathname();
  if (!user) return null;

  return (
    <nav
      aria-label="Navigation principale"
      className="fixed inset-x-0 bottom-0 z-30 flex justify-around border-t border-border bg-surface/90 backdrop-blur-md md:sticky md:top-[57px] md:h-[calc(100vh-57px)] md:w-24 md:shrink-0 md:flex-col md:justify-start md:gap-1 md:overflow-y-auto md:border-t-0 md:border-r md:py-3"
    >
      {ITEMS.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        const Icon = item.icon;
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={`group flex-col items-center gap-1 px-1 py-2 text-[11px] font-semibold transition md:mx-2 md:rounded-xl md:py-2.5 ${
              item.desktop ? "hidden md:flex" : "flex"
            } ${
              active
                ? "text-brand md:bg-gradient-to-br md:from-brand/15 md:to-teal/10 md:shadow-sm md:ring-1 md:ring-brand/25"
                : "text-muted hover:text-foreground md:hover:bg-border/40"
            }`}
          >
            <Icon
              aria-hidden
              className={`h-6 w-6 transition ${active ? "" : "group-hover:scale-110"}`}
              strokeWidth={active ? 2 : 1.6}
            />
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
