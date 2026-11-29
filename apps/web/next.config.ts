import type { NextConfig } from "next";

/**
 * En-têtes de sécurité statiques (règles 13, 14 et 21 de docs/securite/regles-securite.md).
 * La Content-Security-Policy est posée par src/proxy.ts, car elle porte un nonce différent à chaque requête.
 *
 * Choix : pas de `cacheComponents` (pré-rendu partiel). Il est incompatible avec une CSP à nonce,
 * et la plateforme est presque entièrement authentifiée, donc rendue à chaque requête de toute façon.
 */
const securityHeaders = [
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains; preload" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()",
  },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      {
        // Le service worker ne doit jamais être mis en cache, sinon les mises à jour ne passent pas.
        source: "/sw.js",
        headers: [
          { key: "Content-Type", value: "application/javascript; charset=utf-8" },
          { key: "Cache-Control", value: "no-cache, no-store, must-revalidate" },
          { key: "Content-Security-Policy", value: "default-src 'self'; script-src 'self'" },
        ],
      },
    ];
  },
  async rewrites() {
    // L'API est servie sous /backend, sur la même origine que le front : les cookies de session
    // (SameSite=Lax, HttpOnly) fonctionnent sans configuration entre domaines.
    const api = process.env.ACADEMY_API_URL ?? "http://localhost:8100";
    return [{ source: "/backend/:path*", destination: `${api}/:path*` }];
  },
};

export default nextConfig;
