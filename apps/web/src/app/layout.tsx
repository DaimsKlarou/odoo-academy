import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import { connection } from "next/server";
import { ServiceWorkerRegister } from "@/components/service-worker-register";
import { UserMenu } from "@/components/user-menu";
import { SessionProvider } from "@/lib/session";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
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
    { media: "(prefers-color-scheme: light)", color: "#0f4c5c" },
    { media: "(prefers-color-scheme: dark)", color: "#0b1f26" },
  ],
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // Rendu à chaque requête : indispensable pour que la CSP à nonce de src/proxy.ts s'applique.
  await connection();

  return (
    <html
      lang="fr"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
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
          <main className="flex-1">{children}</main>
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
