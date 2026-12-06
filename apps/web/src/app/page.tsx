import {
  AcademicCapIcon,
  ArrowRightIcon,
  BeakerIcon,
  BuildingOffice2Icon,
  CheckBadgeIcon,
  FlagIcon,
  PresentationChartLineIcon,
  ShieldCheckIcon,
} from "@heroicons/react/24/outline";
import Link from "next/link";
import { PALIERS } from "@/lib/paliers";

const ATOUTS = [
  {
    icon: PresentationChartLineIcon,
    titre: "Des cours qui expliquent le métier",
    texte:
      "Chaque module est enseigné comme un consultant le présente à son client : le concept, la configuration pas à pas, les bonnes pratiques et les erreurs à éviter.",
  },
  {
    icon: BeakerIcon,
    titre: "De vraies instances Odoo",
    texte: "Vous configurez, dépannez et corrigez sur votre propre base, vérifiée automatiquement par le serveur.",
  },
  {
    icon: FlagIcon,
    titre: "Une montagne d'aventure",
    texte: "Dix villes, des clients en difficulté, des énoncés de moins en moins guidés, jusqu'au dossier complet.",
  },
  {
    icon: CheckBadgeIcon,
    titre: "Des grades et des certificats",
    texte: "Montez de stagiaire à responsable SI. Chaque entretien réussi délivre un certificat vérifiable.",
  },
];

const CHIFFRES: [string, string][] = [
  ["13", "modules Odoo"],
  ["100+", "leçons et exercices"],
  ["13", "labs sur de vraies instances"],
  ["10", "villes d'aventure"],
];

export default function Home() {
  return (
    <div>
      <section className="relative overflow-hidden bg-gradient-to-br from-[#020617] via-[#1b1330] to-[#0b3b40] text-slate-100">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-25 [background-image:radial-gradient(#94a3b8_1px,transparent_1px)] [background-size:24px_24px]"
        />
        <div className="relative mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:py-24 lg:grid-cols-[1.3fr_1fr] lg:items-center">
          <div>
            <p className="inline-flex items-center gap-2 rounded-full bg-white/10 px-4 py-1.5 font-mono text-xs tracking-[0.2em] text-[#c4a1ba]">
              <AcademicCapIcon aria-hidden className="h-4 w-4" /> FORMATION ODOO COMPLÈTE
            </p>
            <h1 className="mt-6 text-4xl leading-[1.08] font-extrabold sm:text-6xl">
              De la première configuration au poste de{" "}
              <span className="bg-gradient-to-r from-[#e3cbdc] to-[#2dd4bf] bg-clip-text text-transparent">
                responsable SI
              </span>
              .
            </h1>
            <p className="mt-6 max-w-2xl text-lg text-slate-300">
              Devenez capable de configurer chaque module de bout en bout, d&apos;en expliquer les mécanismes au client
              sans détour, et de dépanner une vraie instance Odoo. Cours en diaporama, labs réels, mode aventure et
              entretiens d&apos;embauche.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                href="/inscription"
                className="inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 text-base font-semibold text-[#1b1330] shadow-lg transition hover:-translate-y-px hover:bg-slate-100"
              >
                Commencer gratuitement <ArrowRightIcon aria-hidden className="h-5 w-5" />
              </Link>
              <Link
                href="/demo"
                className="inline-flex items-center gap-2 rounded-xl border border-white/30 px-6 py-3 text-base font-semibold transition hover:bg-white/10"
              >
                <BuildingOffice2Icon aria-hidden className="h-5 w-5" /> Visiter la ville
              </Link>
            </div>
          </div>
          <dl className="grid grid-cols-2 gap-4">
            {CHIFFRES.map(([valeur, libelle]) => (
              <div key={libelle} className="rounded-2xl border border-white/10 bg-white/5 p-5 backdrop-blur">
                <dt className="text-4xl font-extrabold">{valeur}</dt>
                <dd className="mt-1 text-sm text-slate-300">{libelle}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <div className="mx-auto max-w-6xl px-4">
        <section className="grid gap-4 py-14 sm:grid-cols-2 lg:grid-cols-4">
          {ATOUTS.map(({ icon: Icon, titre, texte }) => (
            <div key={titre} className="panel p-6">
              <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-brand/15 to-teal/15 text-brand">
                <Icon aria-hidden className="h-6 w-6" />
              </span>
              <h2 className="mt-4 text-lg font-bold">{titre}</h2>
              <p className="mt-2 text-sm leading-relaxed text-muted">{texte}</p>
            </div>
          ))}
        </section>

        <section className="pb-20">
          <div className="flex items-center gap-3">
            <ShieldCheckIcon aria-hidden className="h-7 w-7 text-teal" />
            <h2 className="text-2xl font-extrabold">{PALIERS.length} paliers progressifs</h2>
          </div>
          <ol className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {PALIERS.map((palier) => (
              <li key={palier.slug} className="panel flex gap-4 p-5">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand to-teal font-mono text-sm font-bold text-white">
                  {palier.numero}
                </span>
                <div>
                  <h3 className="font-bold">{palier.titre}</h3>
                  <p className="mt-1 text-sm leading-relaxed text-muted">{palier.resume}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}
