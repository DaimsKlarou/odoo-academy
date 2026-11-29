/**
 * Programme de la formation (source : docs/00-vision.md).
 * Données statiques en attendant l'API : la progression réelle viendra du backend.
 */
export type Palier = {
  numero: number;
  slug: string;
  titre: string;
  resume: string;
  themes: string[];
};

export const PALIERS: Palier[] = [
  {
    numero: 0,
    slug: "fondamentaux",
    titre: "Fondamentaux",
    resume: "Prendre en main Odoo comme un administrateur.",
    themes: ["Navigation", "Utilisateurs et droits", "Multi-société", "Import / export"],
  },
  {
    numero: 1,
    slug: "modules-fonctionnels",
    titre: "Modules fonctionnels",
    resume: "Configurer de bout en bout les modules les plus utilisés.",
    themes: ["Ventes et CRM", "Achats", "Inventaire", "Comptabilité (SYSCOHADA)", "Fabrication", "Point de vente", "RH et Paie"],
  },
  {
    numero: 2,
    slug: "flux-bout-en-bout",
    titre: "Flux de bout en bout",
    resume: "Relier les modules et résoudre les problèmes qui les traversent.",
    themes: ["Order-to-Cash", "Procure-to-Pay", "Plan-to-Produce", "Record-to-Report"],
  },
  {
    numero: 3,
    slug: "developpement",
    titre: "Développement sur mesure",
    resume: "Transformer un besoin client en module propre et maintenable.",
    themes: ["ORM et vues", "Sécurité", "Contrôleurs HTTP", "API JSON-2", "JavaScript OWL", "Tests"],
  },
  {
    numero: 4,
    slug: "debogage",
    titre: "Débogage",
    resume: "Trouver et corriger les erreurs, dans le code comme dans la configuration.",
    themes: ["Tracebacks", "Logs", "Configurations cassées", "Droits bloquants", "Données incohérentes"],
  },
  {
    numero: 5,
    slug: "donnees-kpi",
    titre: "Données et KPI",
    resume: "Comprendre les besoins de décision de chaque métier et y répondre.",
    themes: ["Statistique appliquée", "KPI du DAF et du comptable", "Ventes et stock", "Tableaux de bord"],
  },
  {
    numero: 6,
    slug: "infra-devops",
    titre: "Infra et DevOps",
    resume: "Héberger, déployer, superviser et sécuriser Odoo.",
    themes: ["Linux et Docker", "PostgreSQL", "Kubernetes", "Pipelines CI/CD", "Supervision", "Sécurité"],
  },
  {
    numero: 7,
    slug: "pilotage-projet",
    titre: "Pilotage de projet SI",
    resume: "Mener un projet Odoo du cadrage à l'hypercare.",
    themes: ["Cadrage", "Analyse d'écarts", "Recette", "Conduite du changement", "Mise en production"],
  },
  {
    numero: 8,
    slug: "projet-final",
    titre: "Projet final",
    resume: "Un client fictif complet, de bout en bout, avec des incidents imprévus.",
    themes: ["Cadrage", "Paramétrage", "Module sur mesure", "Déploiement", "Supervision", "Sécurité"],
  },
];
