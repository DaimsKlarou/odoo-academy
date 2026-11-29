import { NextResponse } from "next/server";

/**
 * Sonde de santé, utilisée par le test de fumée du pipeline et par la supervision.
 * Ne renvoie aucune information sensible (ni configuration, ni variables d'environnement).
 */
export function GET() {
  return NextResponse.json(
    {
      status: "ok",
      service: "web",
      version: process.env.VERCEL_GIT_COMMIT_SHA?.slice(0, 7) ?? "local",
    },
    { headers: { "Cache-Control": "no-store" } },
  );
}
