"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { KairosLogo } from "@/components/kairos-logo";
import { QrCode } from "@/components/qr-code";
import { RequireAuth } from "@/components/require-auth";
import { ApiError, api } from "@/lib/api";

type Certificate = {
  numero: string;
  nom: string;
  grade_titre: string;
  odoo_version: string;
  score: number;
  mention: string;
  date: string;
};

const MENTION_COLORS: Record<string, string> = {
  "Très bien": "text-ok",
  Bien: "text-brand",
  Passable: "text-foreground",
};

function CertificateView({ numero }: { numero: string }) {
  const [certificate, setCertificate] = useState<Certificate | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Certificate>(`/certificats/${encodeURIComponent(numero)}`).then(setCertificate, (e: ApiError) =>
      setError(e.message),
    );
  }, [numero]);

  if (error) return <p className="mx-auto max-w-3xl px-4 py-8 text-bad">{error}</p>;
  if (!certificate) return <p className="mx-auto max-w-3xl px-4 py-8 text-sm text-muted">Chargement…</p>;

  // Page client chargée après la session : window est disponible. Même domaine que la plateforme.
  const verifyUrl = `${window.location.origin}/verifier/${certificate.numero}`;
  const date = new Date(certificate.date).toLocaleDateString("fr-FR", { dateStyle: "long" });
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <div className="no-print mb-4 flex flex-wrap items-center justify-between gap-3">
        <Link href="/entretien" className="text-sm text-muted hover:text-foreground">
          ← Entretien
        </Link>
        <button type="button" className="btn-primary" onClick={() => window.print()}>
          Télécharger en PDF
        </button>
      </div>

      <article className="rounded-lg border-4 border-double border-brand bg-white p-8 text-center text-neutral-900 sm:p-12">
        <div className="flex flex-col items-center gap-3">
          <KairosLogo className="h-14 w-14 [--logo-deep:#3f2a3b]" />
          <p className="font-condensed text-sm tracking-[0.3em] text-neutral-500 uppercase">Kairos Académie</p>
        </div>
        <h1 className="mt-4 text-3xl font-semibold sm:text-4xl">Certificat de grade</h1>
        <p className="mt-8 text-neutral-600">décerné à</p>
        <p className="mt-2 text-3xl font-semibold">{certificate.nom}</p>
        <p className="mt-6 text-neutral-600">pour l&apos;obtention du grade</p>
        <p className="mt-2 text-2xl font-semibold">{certificate.grade_titre}</p>
        <p className="mt-2 text-neutral-600">sur Odoo {certificate.odoo_version}, après un entretien d&apos;embauche</p>
        <p className={`mt-6 text-xl font-semibold ${MENTION_COLORS[certificate.mention] ?? ""}`}>
          Mention {certificate.mention} · {certificate.score} / 100
        </p>
        <div className="mt-10 flex flex-col items-center justify-between gap-6 text-left text-sm sm:flex-row">
          <div>
            <p className="text-neutral-500">Délivré le</p>
            <p className="font-medium">{date}</p>
            <p className="mt-3 text-neutral-500">Numéro</p>
            <p className="font-mono font-medium">{certificate.numero}</p>
          </div>
          <div className="flex flex-col items-center">
            <QrCode value={verifyUrl} size={120} label={`Vérifier le certificat ${certificate.numero}`} />
            <p className="mt-1 text-xs break-all text-neutral-500">{verifyUrl}</p>
          </div>
        </div>
      </article>
      <p className="no-print mt-4 text-sm text-muted">
        Partagez le lien de vérification : il n&apos;affiche que le nom, le grade, la version, la date et la mention.
      </p>
    </div>
  );
}

export default function CertificatePage() {
  const params = useParams<{ numero: string }>();
  return (
    <RequireAuth>
      <CertificateView numero={params.numero} />
    </RequireAuth>
  );
}
