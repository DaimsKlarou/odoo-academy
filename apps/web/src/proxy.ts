import { NextRequest, NextResponse } from "next/server";

/**
 * Content-Security-Policy stricte avec nonce (règle 14 de docs/securite/regles-securite.md).
 * Un nonce aléatoire est généré à chaque requête ; Next.js l'applique à ses propres scripts.
 * Toute page doit donc être rendue dynamiquement (voir l'appel à connection() dans le layout).
 *
 * À venir avec les labs : ajouter l'origine des labs dans `frame-src`
 * (ex. https://*.labs.<domaine>) pour pouvoir intégrer l'instance Odoo de l'apprenant.
 */
export function buildCsp(nonce: string, isDev: boolean): string {
  const directives = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}`,
    // En développement, Next.js injecte des styles en ligne pour l'affichage des erreurs.
    `style-src 'self' ${isDev ? "'unsafe-inline'" : `'nonce-${nonce}'`}`,
    "img-src 'self' blob: data:",
    "font-src 'self'",
    "connect-src 'self'",
    "frame-src 'none'",
    "worker-src 'self'",
    "manifest-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    ...(isDev ? [] : ["upgrade-insecure-requests"]),
  ];
  return directives.join("; ");
}

export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const csp = buildCsp(nonce, process.env.NODE_ENV === "development");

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
