import type { Metadata, Viewport } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans, IBM_Plex_Sans_Condensed } from "next/font/google";
import Link from "next/link";
import { connection } from "next/server";
import { Rail } from "@/components/rail";
import { ServiceWorkerRegister } from "@/components/service-worker-register";
import { UserMenu } from "@/components/user-menu";
import { SessionProvider } from "@/lib/session";
import "./globals.css";

// Polices de la charte : texte, titres et libellés, code et terminal.
const plexSans = IBM_Plex_Sans({ variable: "--font-plex-sans", subsets: ["latin"], weight: ["400", "500", "600"] });
const plexCondensed = IBM_Plex_Sans_Condensed({
  variable: "--font-plex-condensed",
  subsets: ["latin"],
  weight: ["500", "600"],
});
const plexMono = IBM_Plex_Mono({ variable: "--font-plex-mono", subsets: ["latin"], weight: ["400", "500"] });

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
    { media: "(prefers-color-scheme: light)", color: "#e6ebf0" },
    { media: "(prefers-color-scheme: dark)", color: "#0d1218" },
  ],
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // Rendu à chaque requête : indispensable pour que la CSP à nonce de src/proxy.ts s'applique.
  await connection();

  return (
    <html
      lang="fr"
      className={`${plexSans.variable} ${plexCondensed.variable} ${plexMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col font-sans">
        <SessionProvider>
          <header className="border-b border-border bg-surface">
            <nav className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
              <Link
                href="/"
                className="flex items-center gap-2 font-semibold text-foreground"
              >
                <span
                  aria-hidden
                  className="inline-flex h-7 w-7 items-end justify-center gap-0.5 rounded-md bg-brand p-1.5"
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
