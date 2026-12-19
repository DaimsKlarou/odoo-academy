"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";

/** Vérification publique d'un certificat (sans connexion) : nom, grade, version, date et mention. */
type Verified = { numero: string; nom: string; grade_titre: string; odoo_version: string; mention: string; date: string };

export default function VerifyPage() {
  const { numero } = useParams<{ numero: string }>();
  const [data, setData] = useState<Verified | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Verified>(`/verifier/${encodeURIComponent(numero)}`).then(setData, (e: ApiError) => setError(e.message));
  }, [numero]);

  return (
    <div className="mx-auto max-w-xl px-4 py-12">
      <p className="label">Vérification d&apos;un certificat</p>
      <h1 className="mt-1 font-mono text-xl font-semibold break-all">{numero}</h1>
      {!data && !error && <p className="mt-6 text-sm text-muted">Vérification…</p>}
      {error && (
        <div className="panel mt-6 border-l-4 border-l-bad p-5">
          <p className="font-medium text-bad">Certificat non reconnu</p>
          <p className="mt-1 text-sm text-muted">{error}</p>
        </div>
      )}
      {data && (
        <div className="panel mt-6 border-l-4 border-l-ok p-5">
          <p className="font-medium text-ok">✓ Certificat authentique délivré par Kairos Académie</p>
          <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
            <dt className="text-muted">Titulaire</dt>
            <dd className="font-medium">{data.nom}</dd>
            <dt className="text-muted">Grade</dt>
            <dd className="font-medium">{data.grade_titre}</dd>
            <dt className="text-muted">Version</dt>
            <dd>Odoo {data.odoo_version}</dd>
            <dt className="text-muted">Mention</dt>
            <dd>{data.mention}</dd>
            <dt className="text-muted">Date</dt>
            <dd>{new Date(data.date).toLocaleDateString("fr-FR", { dateStyle: "long" })}</dd>
          </dl>
        </div>
      )}
    </div>
  );
}
