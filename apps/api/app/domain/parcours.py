"""Recommandation de parcours à partir du questionnaire d'orientation (docs/produit/orientation.md).

Fonctions pures : testées sans base de données.
"""

from dataclasses import dataclass, field

LATEST_VERSION = "19"

# Programme des modules (docs/programme/modules-fonctionnels.md) : code, libellé, prérequis.
MODULES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("contacts", "Contacts", ()),
    ("crm", "CRM", ("contacts",)),
    ("ventes", "Ventes", ("contacts",)),
    ("ventes-avances", "Ventes 2 : avances et commissions", ("ventes",)),
    ("abonnements", "Abonnements", ("ventes",)),
    ("achats", "Achats", ("contacts",)),
    ("inventaire", "Inventaire", ("ventes", "achats")),
    ("fabrication", "Fabrication", ("inventaire",)),
    ("usine", "Fabrication 2 : piloter une usine", ("fabrication",)),
    ("qualite", "Qualité", ("fabrication",)),
    ("maintenance", "Maintenance", ("fabrication",)),
    ("planification", "Planification", ("employes",)),
    ("plm", "Cycle de vie des produits (PLM)", ("fabrication",)),
    ("compta", "Comptabilité", ("ventes", "achats")),
    ("employes", "Employés", ("contacts",)),
    ("conges", "Congés", ("employes",)),
    ("presence", "Présence", ("employes",)),
    ("recrutement", "Recrutement", ("employes",)),
    ("paie", "Paie", ("employes", "conges", "presence", "compta")),
    ("siteweb", "Site Web", ("ventes", "inventaire")),
    ("pos", "Point de vente", ("ventes", "inventaire")),
    ("donnees", "Données et tableaux de bord", ("contacts", "ventes")),
    ("assurance", "Assurance : contrats et sinistres", ("abonnements", "compta")),
    ("logistique", "Logistique et distribution", ("inventaire",)),
    ("transit", "Transport maritime et transit", ("inventaire", "compta")),
)
MODULE_CODES = tuple(code for code, _, _ in MODULES)
_LABELS = {code: label for code, label, _ in MODULES}
_PREREQUIS = {code: prereq for code, _, prereq in MODULES}

FONDATIONS = {
    "F1": "Architecture d'Odoo",
    "F2": "Python",
    "F3": "HTTP et conception d'API",
    "F4": "ORM",
    "F5": "PostgreSQL",
    "F6": "Enjeux et limites d'Odoo",
}

POSTES = {
    "consultant": ("Consultant fonctionnel", ["F1", "F6", "F2"], 4, "Consultant-développeur confirmé"),
    "developpeur": ("Développeur Odoo", ["F1", "F2", "F4", "F3", "F5"], 5, "Expert technique"),
    "devops": ("Ingénieur DevOps Odoo", ["F1", "F5", "F2", "F3"], 6, "Ingénieur DevOps Odoo"),
    "responsable_si": ("Responsable SI / architecte Odoo", ["F1", "F6", "F3", "F4", "F5"], 7,
                       "Responsable SI / architecte Odoo"),
}  # fmt: skip

# Modules mis en avant par secteur quand l'apprenant n'en a pas choisi.
SECTEURS = {
    "distribution": ["ventes", "achats", "inventaire", "compta"],
    "industrie": ["achats", "inventaire", "fabrication", "compta"],
    "btp": ["ventes", "achats", "compta", "employes"],
    "services": ["crm", "ventes", "compta", "employes"],
    "commerce_en_ligne": ["ventes", "inventaire", "siteweb", "compta"],
    "autre": ["ventes", "achats", "compta"],
}


@dataclass
class ModuleRecommande:
    code: str
    label: str
    raison: str


@dataclass
class Parcours:
    odoo_version: str
    raison_version: str
    poste: str
    grade_cible: int
    grade_cible_titre: str
    modules: list[ModuleRecommande]
    fondations: list[dict]
    conseils: list[str] = field(default_factory=list)


def choisir_version(version_choice: str) -> tuple[str, str]:
    if version_choice in ("17", "18", "19"):
        return version_choice, f"Vous avez choisi Odoo {version_choice} : tous vos labs utiliseront cette version."
    return LATEST_VERSION, (
        f"Sans version imposée, nous vous proposons Odoo {LATEST_VERSION}, la plus récente : c'est celle des "
        "nouveaux projets et des certifications actuelles. Vous pourrez changer de version à tout moment."
    )


def ordonner_modules(prioritaires: list[str]) -> list[ModuleRecommande]:
    """Modules prioritaires d'abord, chacun précédé de ses prérequis ; puis le reste du programme."""
    ordre: list[ModuleRecommande] = []
    vus: set[str] = set()

    def ajouter(code: str, raison: str) -> None:
        if code in vus:
            return
        for prerequis in _PREREQUIS[code]:
            ajouter(prerequis, f"Prérequis de {_LABELS[code]}")
        vus.add(code)
        ordre.append(ModuleRecommande(code, _LABELS[code], raison))

    for code in prioritaires:
        ajouter(code, "Module prioritaire pour vous")
    for code in MODULE_CODES:
        ajouter(code, "Suite du programme")
    return ordre


def recommander(
    version_choice: str, objectif: str, poste: str, niveaux: dict[str, str], prioritaires: list[str], secteur: str
) -> Parcours:
    version, raison_version = choisir_version(version_choice)
    titre_poste, fondations, grade, grade_titre = POSTES[poste]
    choix = [m for m in prioritaires if m in MODULE_CODES] or SECTEURS.get(secteur, SECTEURS["autre"])

    conseils = []
    if niveaux.get("odoo") in ("intermediaire", "avance"):
        conseils.append(
            "Vous connaissez déjà Odoo : passez le test de positionnement de chaque module "
            "pour sauter le niveau débutant."
        )
    if poste in ("developpeur", "devops", "responsable_si") and niveaux.get("python") in ("aucun", "debutant"):
        conseils.append("Commencez par le parcours Python (F2) : il conditionne tout le développement Odoo.")
    if poste in ("devops", "responsable_si") and niveaux.get("linux") in ("aucun", "debutant"):
        conseils.append("Prévoyez les bases de Linux et de Docker avant le palier Infra et DevOps.")
    if objectif == "certification":
        conseils.append(
            f"La certification officielle est délivrée par Odoo S.A. sur une version précise : entraînez-vous sur "
            f"Odoo {version} uniquement, et passez les entretiens de grade dans cette version."
        )

    return Parcours(
        odoo_version=version,
        raison_version=raison_version,
        poste=titre_poste,
        grade_cible=grade,
        grade_cible_titre=grade_titre,
        modules=ordonner_modules(choix),
        fondations=[{"code": code, "titre": FONDATIONS[code]} for code in fondations],
        conseils=conseils,
    )
