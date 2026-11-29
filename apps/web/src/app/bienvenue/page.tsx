"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { api, ApiError, type Niveau, type Profile } from "@/lib/api";
import { MODULES } from "@/lib/modules";

const VERSIONS: { value: Profile["version"]; label: string; aide: string }[] = [
  { value: "19", label: "Odoo 19", aide: "La plus récente : nouveaux projets et certification actuelle." },
  { value: "18", label: "Odoo 18", aide: "Très répandue dans les entreprises équipées en 2025-2026." },
  { value: "17", label: "Odoo 17", aide: "Encore utilisée par de nombreux clients en production." },
  { value: "inconnue", label: "Je ne sais pas", aide: "Nous vous proposerons la plus récente (19)." },
];

const OBJECTIFS: { value: Profile["objectif"]; label: string }[] = [
  { value: "certification", label: "Me préparer à la certification Odoo" },
  { value: "nouveau_metier", label: "Me reconvertir dans un métier Odoo" },
  { value: "poste_actuel", label: "Monter en compétence dans mon poste actuel" },
  { value: "projet_entreprise", label: "Mener le projet Odoo de mon entreprise" },
];

const POSTES: { value: Profile["poste"]; label: string; aide: string }[] = [
  { value: "consultant", label: "Consultant fonctionnel", aide: "Paramétrer Odoo et accompagner les clients." },
  { value: "developpeur", label: "Développeur Odoo", aide: "Créer des modules sur mesure, API, OWL." },
  { value: "devops", label: "Ingénieur DevOps Odoo", aide: "Héberger, déployer, superviser, sécuriser." },
  { value: "responsable_si", label: "Responsable SI / architecte", aide: "Piloter un projet et un SI de bout en bout." },
];

const NIVEAUX: { value: Niveau; label: string }[] = [
  { value: "aucun", label: "Aucune connaissance" },
  { value: "debutant", label: "Débutant" },
  { value: "intermediaire", label: "Intermédiaire" },
  { value: "avance", label: "Avancé" },
];

const COMPETENCES: { key: keyof Profile["niveaux"]; label: string }[] = [
  { key: "odoo", label: "Odoo" },
  { key: "python", label: "Python" },
  { key: "sql", label: "SQL / PostgreSQL" },
  { key: "linux", label: "Linux / Docker" },
];

const SECTEURS: { value: Profile["secteur"]; label: string }[] = [
  { value: "distribution", label: "Distribution / négoce" },
  { value: "industrie", label: "Industrie / production" },
  { value: "btp", label: "BTP / construction" },
  { value: "services", label: "Services" },
  { value: "commerce_en_ligne", label: "Commerce en ligne" },
  { value: "autre", label: "Autre" },
];

const DEFAULT_PROFILE: Profile = {
  version: "19",
  objectif: "nouveau_metier",
  poste: "consultant",
  niveaux: { odoo: "aucun", python: "aucun", sql: "aucun", linux: "aucun" },
  modules_prioritaires: [],
  secteur: "distribution",
  minutes_par_jour: 30,
};

function Choice<T extends string>({
  name,
  options,
  value,
  onChange,
}: {
  name: string;
  options: { value: T; label: string; aide?: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div className="mt-3 grid gap-2 sm:grid-cols-2">
      {options.map((option) => (
        <label
          key={option.value}
          className={`flex cursor-pointer gap-3 rounded-lg border p-3 ${
            value === option.value ? "border-brand bg-brand/5" : "border-border bg-surface"
          }`}
        >
          <input
            type="radio"
            name={name}
            value={option.value}
            checked={value === option.value}
            onChange={() => onChange(option.value)}
            className="mt-1 accent-brand"
          />
          <span>
            <span className="block text-sm font-medium">{option.label}</span>
            {option.aide && <span className="block text-xs text-muted">{option.aide}</span>}
          </span>
        </label>
      ))}
    </div>
  );
}

function Questionnaire() {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile>(DEFAULT_PROFILE);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const existing = await api<Profile>("/me/profile");
        if (!cancelled) {
          setProfile({ ...existing, odoo_version: undefined });
          setEditing(true);
        }
      } catch {
        // Premier passage : valeurs par défaut.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const update = (patch: Partial<Profile>) => setProfile((current) => ({ ...current, ...patch }));

  function toggleModule(code: string) {
    const selected = profile.modules_prioritaires;
    update({
      modules_prioritaires: selected.includes(code) ? selected.filter((m) => m !== code) : [...selected, code],
    });
  }

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      const body: Profile = { ...profile };
      delete body.odoo_version; // calculée par l'API, jamais envoyée
      await api("/me/profile", { method: "PUT", body });
      router.push("/parcours");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Enregistrement impossible pour l'instant.");
      setPending(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="mx-auto max-w-3xl px-4 py-12">
      <h1 className="text-2xl font-semibold sm:text-3xl">{editing ? "Mon orientation" : "Bienvenue !"}</h1>
      <p className="mt-2 text-muted">
        Quelques questions pour construire votre parcours. Vos réponses se modifient à tout moment.
      </p>

      <fieldset className="mt-10">
        <legend className="font-semibold">Sur quelle version d&apos;Odoo voulez-vous vous former ?</legend>
        <p className="mt-1 text-sm text-muted">
          Tous vos labs utiliseront cette version. Pour une certification, choisissez celle de l&apos;examen ; pour
          un emploi, celle de l&apos;entreprise visée.
        </p>
        <Choice name="version" options={VERSIONS} value={profile.version} onChange={(version) => update({ version })} />
      </fieldset>

      <fieldset className="mt-10">
        <legend className="font-semibold">Quel est votre objectif ?</legend>
        <Choice
          name="objectif"
          options={OBJECTIFS}
          value={profile.objectif}
          onChange={(objectif) => update({ objectif })}
        />
      </fieldset>

      <fieldset className="mt-10">
        <legend className="font-semibold">Quel poste visez-vous ?</legend>
        <Choice name="poste" options={POSTES} value={profile.poste} onChange={(poste) => update({ poste })} />
      </fieldset>

      <fieldset className="mt-10">
        <legend className="font-semibold">Votre niveau actuel</legend>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {COMPETENCES.map((competence) => (
            <label key={competence.key} className="block">
              <span className="text-sm font-medium">{competence.label}</span>
              <select
                className="field"
                value={profile.niveaux[competence.key]}
                onChange={(event) =>
                  update({ niveaux: { ...profile.niveaux, [competence.key]: event.target.value as Niveau } })
                }
              >
                {NIVEAUX.map((niveau) => (
                  <option key={niveau.value} value={niveau.value}>
                    {niveau.label}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="mt-10">
        <legend className="font-semibold">Dans quel secteur travaillez-vous ou voulez-vous travailler ?</legend>
        <select
          className="field sm:max-w-sm"
          value={profile.secteur}
          onChange={(event) => update({ secteur: event.target.value as Profile["secteur"] })}
        >
          {SECTEURS.map((secteur) => (
            <option key={secteur.value} value={secteur.value}>
              {secteur.label}
            </option>
          ))}
        </select>
      </fieldset>

      <fieldset className="mt-10">
        <legend className="font-semibold">Modules prioritaires (facultatif)</legend>
        <p className="mt-1 text-sm text-muted">Sans choix de votre part, nous partons des besoins de votre secteur.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {MODULES.map((module) => {
            const selected = profile.modules_prioritaires.includes(module.code);
            return (
              <button
                key={module.code}
                type="button"
                aria-pressed={selected}
                onClick={() => toggleModule(module.code)}
                className={`rounded-full border px-3 py-1 text-sm ${
                  selected ? "border-brand bg-brand text-white dark:text-background" : "border-border bg-surface"
                }`}
              >
                {module.label}
              </button>
            );
          })}
        </div>
      </fieldset>

      <fieldset className="mt-10">
        <legend className="font-semibold">Combien de temps par jour ?</legend>
        <p className="mt-1 text-sm text-muted">30 minutes minimum : la régularité compte plus que la durée.</p>
        <select
          className="field sm:max-w-xs"
          value={profile.minutes_par_jour}
          onChange={(event) => update({ minutes_par_jour: Number(event.target.value) })}
        >
          {[30, 45, 60, 90, 120].map((minutes) => (
            <option key={minutes} value={minutes}>
              {minutes} minutes
            </option>
          ))}
        </select>
      </fieldset>

      {error && (
        <p role="alert" className="mt-8 text-sm text-red-700 dark:text-red-300">
          {error}
        </p>
      )}
      <button type="submit" className="btn-primary mt-10" disabled={pending}>
        {pending ? "Enregistrement…" : "Voir mon parcours"}
      </button>
    </form>
  );
}

export default function BienvenuePage() {
  return (
    <RequireAuth>
      <Questionnaire />
    </RequireAuth>
  );
}
