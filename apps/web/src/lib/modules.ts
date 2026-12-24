/** Les 25 modules fonctionnels, dans l'ordre du programme (docs/programme/modules-fonctionnels.md). */
export const MODULES: { code: string; label: string }[] = [
  { code: "contacts", label: "Contacts" },
  { code: "crm", label: "CRM" },
  { code: "ventes", label: "Ventes" },
  { code: "ventes-avances", label: "Ventes 2 : avances et commissions" },
  { code: "abonnements", label: "Abonnements" },
  { code: "achats", label: "Achats" },
  { code: "inventaire", label: "Inventaire" },
  { code: "fabrication", label: "Fabrication" },
  { code: "usine", label: "Fabrication 2 : piloter une usine" },
  { code: "qualite", label: "Qualité" },
  { code: "maintenance", label: "Maintenance" },
  { code: "planification", label: "Planification" },
  { code: "plm", label: "Cycle de vie des produits (PLM)" },
  { code: "compta", label: "Comptabilité" },
  { code: "employes", label: "Employés" },
  { code: "conges", label: "Congés" },
  { code: "presence", label: "Présence" },
  { code: "recrutement", label: "Recrutement" },
  { code: "paie", label: "Paie" },
  { code: "siteweb", label: "Site Web" },
  { code: "pos", label: "Point de vente" },
  { code: "donnees", label: "Données et tableaux de bord" },
  { code: "assurance", label: "Assurance : contrats et sinistres" },
  { code: "logistique", label: "Logistique et distribution" },
  { code: "transit", label: "Transport maritime et transit" },
];

export const NIVEAUX: Record<string, string> = {
  debutant: "Débutant",
  intermediaire: "Intermédiaire",
  avance: "Avancé",
};

/** Modules des parcours techniques (Fondations, développement, DevOps, projet). */
const TECH_MODULES: { code: string; label: string }[] = [
  { code: "architecture", label: "Architecture d'Odoo" },
  { code: "python", label: "Python pour Odoo" },
  { code: "orm", label: "ORM" },
  { code: "postgresql", label: "PostgreSQL" },
  { code: "api-rest", label: "API et intégrations" },
  { code: "modules-sur-mesure", label: "Modules sur mesure" },
  { code: "controleurs", label: "Contrôleurs HTTP" },
  { code: "owl", label: "OWL (front-end)" },
  { code: "debogage", label: "Débogage" },
  { code: "devops", label: "DevOps" },
  { code: "securite", label: "Sécurité" },
  { code: "gestion-projet", label: "Gestion de projet SI" },
  { code: "kpi", label: "Indicateurs et statistiques" },
  { code: "analyse", label: "Analyser et rédiger" },
  { code: "pilotage", label: "Cadrer et piloter un SI" },
];

/** Pistes de l'Académie, dans l'ordre conseillé. */
export const TRACKS: { code: string; label: string; modules: string[] }[] = [
  { code: "fondations", label: "Fondations", modules: ["architecture", "python", "orm", "postgresql", "api-rest"] },
  { code: "fonctionnel", label: "Modules fonctionnels", modules: MODULES.map((m) => m.code) },
  { code: "technique", label: "Développement", modules: ["modules-sur-mesure", "controleurs", "owl", "debogage"] },
  { code: "devops", label: "DevOps et sécurité", modules: ["devops", "securite"] },
  { code: "projet", label: "Projet SI et pilotage", modules: ["gestion-projet", "kpi", "analyse", "pilotage"] },
];

export function moduleLabel(code: string): string {
  return [...MODULES, ...TECH_MODULES].find((module) => module.code === code)?.label ?? code;
}
