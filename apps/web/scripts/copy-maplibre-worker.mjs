// Copie le worker « CSP » de MapLibre dans public/ (lancé par postinstall, predev et prebuild de package.json).
// La CSP du site interdit les workers créés depuis un blob : la carte 3D de l'Aventure charge donc ce fichier
// servi par le site lui-même (worker-src 'self'), voir src/components/aventure/adventure-map.tsx.
import { copyFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const source = join(root, "node_modules", "maplibre-gl", "dist", "maplibre-gl-csp-worker.js");
const target = join(root, "public", "maplibre-gl-csp-worker.js");

if (!existsSync(source)) {
  console.error("maplibre-gl n'est pas installé : lancez npm install.");
  process.exit(1);
}
copyFileSync(source, target);
