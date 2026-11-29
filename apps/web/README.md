# apps/web — PWA Odoo Academy

Front Next.js (App Router, TypeScript, Tailwind), destiné à Vercel.

```bash
npm install
npm run dev      # http://localhost:3000
npm run lint
npm run build && npm start
```

Points clés :
- `src/proxy.ts` : Content-Security-Policy stricte avec nonce (règle 14 de `docs/securite/regles-securite.md`).
- `next.config.ts` : autres en-têtes de sécurité ; pas de `cacheComponents` (incompatible avec la CSP à nonce).
- `src/app/manifest.ts`, `public/sw.js` : PWA installable ; le service worker ne met en cache que la page hors ligne.
- `src/app/api/health` : sonde utilisée par le pipeline et la supervision.
