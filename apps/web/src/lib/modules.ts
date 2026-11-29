/** Les 13 modules fonctionnels, dans l'ordre du programme (docs/programme/modules-fonctionnels.md). */
export const MODULES: { code: string; label: string }[] = [
  { code: "contacts", label: "Contacts" },
  { code: "crm", label: "CRM" },
  { code: "ventes", label: "Ventes" },
  { code: "achats", label: "Achats" },
  { code: "inventaire", label: "Inventaire" },
  { code: "fabrication", label: "Fabrication" },
  { code: "compta", label: "Comptabilité" },
  { code: "employes", label: "Employés" },
  { code: "conges", label: "Congés" },
  { code: "presence", label: "Présence" },
  { code: "recrutement", label: "Recrutement" },
  { code: "paie", label: "Paie" },
  { code: "siteweb", label: "Site Web" },
];

export const NIVEAUX: Record<string, string> = {
  debutant: "Débutant",
  intermediaire: "Intermédiaire",
  avance: "Avancé",
};

export function moduleLabel(code: string): string {
  return MODULES.find((module) => module.code === code)?.label ?? code;
}
