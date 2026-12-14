import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { headers } from "next/headers";
import Link from "next/link";
import { connection } from "next/server";
import { Rail } from "@/components/rail";
import { ServiceWorkerRegister } from "@/components/service-worker-register";
import { UserMenu } from "@/components/user-menu";
import { SessionProvider } from "@/lib/session";
import "./globals.css";

// Polices hébergées dans le projet (src/fonts) : aucun appel externe, chargées une fois puis mises en cache.
const inter = localFont({
  src: "../fonts/Inter-latin-variable.woff2",
  variable: "--font-inter",
  weight: "100 900",
  display: "swap",
});
const jetbrains = localFont({
  src: "../fonts/JetBrainsMono-latin-variable.woff2",
  variable: "--font-jetbrains",
  weight: "100 800",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Odoo Academy", template: "%s · Odoo Academy" },
  description:
    "Devenez expert Odoo : configuration de bout en bout, développement sur mesure, données, hébergement et pilotage de projet.",
  applicationName: "Odoo Academy",
  appleWebApp: { capable: true, title: "Academy", statusBarStyle: "default" },
  icons: { apple: "/icons/apple-touch-icon.png" },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f8fafc" },
    { media: "(prefers-color-scheme: dark)", color: "#020617" },
  ],
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // Rendu à chaque requête : indispensable pour que la CSP à nonce de src/proxy.ts s'applique.
  await connection();
  // Nonce de la requête (posé par src/proxy.ts) : l'éditeur de code l'applique à ses feuilles de style créées à
  // l'exécution, sans quoi la CSP les bloquerait. Il n'est lisible que dans cette page, jamais stocké.
  const nonce = (await headers()).get("x-nonce") ?? "";

  return (
    <html
      lang="fr"
      className={`${inter.variable} ${jetbrains.variable} h-full antialiased`}
    >
      <head>
        <meta name="csp-nonce" content={nonce} />
      </head>
      <body className="flex min-h-full flex-col font-sans">
        <SessionProvider>
          {/* Hauteur fixe de 57 px : le rail latéral, la carte de la ville et les labs s'y calent (calc(100vh-57px)). Pleine largeur, comme le rail. */}
          <header className="sticky top-0 z-40 h-[57px] border-b border-border bg-surface/80 backdrop-blur-md">
            <nav className="flex h-full items-center justify-between px-4 md:px-6">
              <Link
                href="/"
                className="flex items-center gap-2 font-semibold text-foreground"
              >
                <span
                  aria-hidden
                  className="inline-flex h-8 w-8 items-end justify-center gap-0.5 rounded-xl bg-gradient-to-br from-[#714b67] to-[#017e84] p-1.5"
                >
                  <span className="h-1.5 w-1 rounded-sm bg-white" />
                  <span className="h-2.5 w-1 rounded-sm bg-white" />
                  <span className="h-3.5 w-1 rounded-sm bg-accent" />
                </span>
                Odoo Academy
              </Link>
              <div className="flex items-center gap-4 text-sm">
                <Link
                  href="/parcours"
                  className="text-muted hover:text-foreground"
                >
                  Parcours
                </Link>
                <Link href="/labs" className="text-muted hover:text-foreground">
                  Labs
                </Link>
                <UserMenu />
              </div>
            </nav>
          </header>
          <div className="flex flex-1">
            <Rail />
            <main className="min-w-0 flex-1 pb-16 md:pb-0">{children}</main>
          </div>
          <footer className="border-t border-border px-4 py-6 text-center text-xs text-muted">
            Odoo Academy · plateforme de formation indépendante, non affiliée à
            Odoo S.A.
          </footer>
          <ServiceWorkerRegister />
        </SessionProvider>
      </body>
    </html>
  );
}
