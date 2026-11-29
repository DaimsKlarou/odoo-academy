"use client";

import { useEffect, useState } from "react";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";

type Suivi = {
  totaux: { apprenants: number; actifs_7_jours: number; certificats: number; labs_en_cours: number };
  apprenants: {
    id: string;
    nom: string;
    email: string;
    grade: string;
    xp: number;
    serie: number;
    derniere_activite: string | null;
    labs_resolus: number;
    entretiens: number;
    actif: boolean;
  }[];
};

function Admin() {
  const [data, setData] = useState<Suivi | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    api<Suivi>("/admin/suivi").then(setData, (e: ApiError) =>
      setError(e.status === 403 ? "Accès réservé à l'équipe pédagogique." : e.message),
    );
  }, []);

  if (error) return <p className="px-4 py-8 text-bad">{error}</p>;
  if (!data) return <p className="px-4 py-8 text-sm text-muted">Chargement…</p>;
  const rows = data.apprenants.filter((a) => `${a.nom} ${a.email}`.toLowerCase().includes(filter.toLowerCase()));
  const stats: [string, number][] = [
    ["Apprenants", data.totaux.apprenants],
    ["Actifs sur 7 jours", data.totaux.actifs_7_jours],
    ["Certificats délivrés", data.totaux.certificats],
    ["Labs en cours", data.totaux.labs_en_cours],
  ];
  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <p className="label">Console d&apos;administration</p>
      <h1 className="mt-1 text-2xl font-semibold">Suivi des apprenants</h1>
      <div className="mt-6 grid gap-4 sm:grid-cols-4">
        {stats.map(([label, value]) => (
          <div key={label} className="panel p-4">
            <p className="label">{label}</p>
            <p className="mt-1 text-2xl font-semibold">{value}</p>
          </div>
        ))}
      </div>
      <input
        className="field mt-6 max-w-sm"
        placeholder="Rechercher un nom ou un e-mail"
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
        aria-label="Rechercher"
      />
      <div className="panel mt-4 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-muted">
            <tr>
              {["Apprenant", "Grade", "XP", "Série", "Labs", "Entretiens", "Dernière activité"].map((h) => (
                <th key={h} className="p-3 font-medium">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {rows.map((a) => (
              <tr key={a.id} className={a.actif ? "" : "opacity-50"}>
                <td className="p-3">
                  <span className="block font-medium">{a.nom}</span>
                  <span className="text-xs text-muted">{a.email}</span>
                </td>
                <td className="p-3">{a.grade}</td>
                <td className="p-3 font-mono">{a.xp}</td>
                <td className="p-3 font-mono">{a.serie} j</td>
                <td className="p-3 font-mono">{a.labs_resolus}</td>
                <td className="p-3 font-mono">{a.entretiens}</td>
                <td className="p-3 text-muted">
                  {a.derniere_activite ? new Date(a.derniere_activite).toLocaleString("fr-FR") : "jamais"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function AdminPage() {
  return (
    <RequireAuth>
      <Admin />
    </RequireAuth>
  );
}
