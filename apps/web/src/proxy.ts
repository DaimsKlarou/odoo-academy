import { NextRequest, NextResponse } from "next/server";

/**
 * Content-Security-Policy stricte avec nonce (règle 14 de docs/securite/regles-securite.md).
 * Un nonce aléatoire est généré à chaque requête ; Next.js l'applique à ses propres scripts.
 * Toute page doit donc être rendue dynamiquement (voir l'appel à connection() dans le layout).
 */

// Tuiles publiques et gratuites de la carte 3D de l'Aventure (components/aventure/adventure-map.tsx) : fond de carte
// OpenFreeMap et relief AWS Terrain Tiles (ce seul dossier S3, pas tout S3). Seule exception aux appels réservés
// au site (règle 14 de docs/securite/regles-securite.md).
export const MAP_TILE_ORIGINS = [
  "https://tiles.openfreemap.org",
  "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/",
];

export function buildCsp(nonce: string, isDev: boolean, isHttps = true): string {
  const directives = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}`,
    // En développement, Next.js injecte des styles en ligne pour l'affichage des erreurs.
    `style-src 'self' ${isDev ? "'unsafe-inline'" : `'nonce-${nonce}'`}`,
    `img-src 'self' blob: data: ${MAP_TILE_ORIGINS.join(" ")}`,
    "font-src 'self'",
    `connect-src 'self' ${MAP_TILE_ORIGINS.join(" ")}`,
    // Seul l'Odoo des labs peut être intégré (poste de travail Mission).
    `frame-src ${process.env.ACADEMY_LABS_FRAME_SRC ?? "http://*.labs.academy.localhost:8090"}`,
    "worker-src 'self'",
    "manifest-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    // Seulement en HTTPS : servie en HTTP (local), la page ferait passer l'Odoo des labs en https et le bloquerait.
    ...(isDev || !isHttps ? [] : ["upgrade-insecure-requests"]),
  ];
  return directives.join("; ");
}

export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const isHttps = request.nextUrl.protocol === "https:" || request.headers.get("x-forwarded-proto") === "https";
  const csp = buildCsp(nonce, process.env.NODE_ENV === "development", isHttps);

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  matcher: [
    {
      // Tout sauf les routes d'API (dont /backend, réécrit vers l'API FastAPI), les fichiers statiques
      // et le service worker.
      source: "/((?!api|backend|_next/static|_next/image|favicon.ico|sw.js|icons/).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
