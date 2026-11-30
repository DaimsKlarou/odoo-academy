"use client";

import { CityMap, type CityLab } from "@/components/city-map";

/**
 * Visite de démonstration, sans compte : la ville avec des missions d'exemple, en lecture seule.
 * Aucune donnée n'est enregistrée et aucun lab n'est démarré (les labs coûtent des ressources serveur).
 */
const SAMPLE: CityLab[] = [
  { id: "demo-contacts", module: "contacts", titre: "Organiser le carnet d'adresses d'un distributeur", priorite: "P3", xp: 300 },
  { id: "demo-ventes", module: "ventes", titre: "Cycle de vente complet et ses flux inverses", priorite: "P2", xp: 400 },
  { id: "demo-compta", module: "compta", titre: "Un paiement client introuvable", priorite: "P1", xp: 350 },
];

export default function DemoPage() {
  return <CityMap labs={SAMPLE} solved={new Set()} demo />;
}
