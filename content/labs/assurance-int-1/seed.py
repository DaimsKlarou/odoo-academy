"""État initial d'assurance-int-1 (exécuté par l'API). Données fictives, aucune information médicale."""


def _creer(odoo, modele, lignes):
    return odoo.call(modele, "create", vals_list=lignes)


def seed(odoo):
    noms = ["Imprimerie de la Baie", "Estelle Kacou", "Serge Kacou", "Nadège Tiémélé", "Rémi Gbané"]
    societe, estelle, serge, nadege, remi = _creer(
        odoo, "res.partner", [{"name": nom, "is_company": nom == noms[0], "city": "Abidjan"} for nom in noms]
    )
    sante, habitation = _creer(
        odoo,
        "x_produit",
        [
            {
                "x_name": "Santé Entreprise",
                "x_branche": "sante",
                "x_conditions": "Ordre du calcul : 1) facture moins part du régime de base ; 2) moins la franchise ; "
                "3) multiplié par le taux ; 4) dans la limite du plafond.\n"
                "La franchise s'applique à chaque sinistre. Le plafond vaut par assuré, par garantie et par année "
                "d'assurance (1er janvier - 31 décembre), selon la date de survenance.",
            },
            {
                "x_name": "Multirisque Habitation",
                "x_branche": "habitation",
                "x_conditions": "Ordre du calcul : 1) si la valeur réelle dépasse la valeur assurée, dommage multiplié "
                "par valeur assurée / valeur réelle ; 2) moins la franchise ; 3) dans la limite du plafond.\n"
                "La franchise et le plafond s'appliquent à chaque sinistre.",
            },
        ],
    )
    colonnes = ("x_produit_id", "x_name", "x_taux", "x_franchise", "x_plafond", "x_carence_jours")
    hospitalisation, consultations, *_ = _creer(
        odoo,
        "x_garantie",
        [
            dict(zip(colonnes, ligne, strict=True))
            for ligne in (
                (sante, "Hospitalisation", 80, 25_000, 1_500_000, 90),
                (sante, "Consultations et pharmacie", 70, 0, 300_000, 30),
                (habitation, "Incendie", 100, 150_000, 0, 0),
                (habitation, "Dégât des eaux", 100, 100_000, 5_000_000, 0),
                (habitation, "Vol", 100, 200_000, 2_000_000, 0),
            )
        ],
    )
    police_sante, police_habitation = _creer(
        odoo,
        "x_police",
        [
            {
                "x_name": "SAN-2025-0042",
                "x_produit_id": sante,
                "x_souscripteur_id": societe,
                "x_assure_ids": [[6, 0, [estelle, serge, nadege]]],
                "x_date_effet": "2025-01-01",
                "x_date_echeance": "2026-12-31",
                "x_prime_annuelle": 2_400_000,
                "x_etat": "vigueur",
            },
            {
                "x_name": "HAB-2026-0107",
                "x_produit_id": habitation,
                "x_souscripteur_id": remi,
                "x_assure_ids": [[6, 0, [remi]]],
                "x_date_effet": "2026-03-01",
                "x_date_echeance": "2027-02-28",
                "x_capital": 15_000_000,
                "x_prime_annuelle": 180_000,
                "x_etat": "vigueur",
            },
        ],
    )
    # Historique : (numéro, garantie, assuré, date, facture, indemnité réglée).
    anciens = [
        ("SIN-2025-0280", hospitalisation, nadege, "2025-10-14", 775_000, 600_000),
        ("SIN-2026-0102", hospitalisation, nadege, "2026-03-09", 1_462_500, 1_150_000),
        ("SIN-2026-0150", consultations, nadege, "2026-05-18", 60_000, 42_000),
        ("SIN-2026-0201", hospitalisation, serge, "2026-07-02", 400_000, 300_000),
    ]
    lignes = [
        {
            "x_name": numero,
            "x_police_id": police_sante,
            "x_garantie_id": garantie,
            "x_assure_id": assure,
            "x_date_survenance": jour,
            "x_montant_dommage": facture,
            "x_indemnite": indemnite,
            "x_etat": "regle",
        }
        for numero, garantie, assure, jour, facture, indemnite in anciens
    ]
    sejour = "Séjour à la Clinique des Lauriers. Facture, attestation du régime de base et accord de la clinique reçus."
    lignes += [
        {
            "x_name": "SIN-2026-0311",
            "x_police_id": police_sante,
            "x_assure_id": estelle,
            "x_date_survenance": "2026-10-20",
            "x_circonstances": sejour,
            "x_montant_dommage": 900_000,
            "x_autre_prise_en_charge": 350_000,
            "x_etat": "instruction",
        },
        {
            "x_name": "SIN-2026-0318",
            "x_police_id": police_sante,
            "x_assure_id": nadege,
            "x_date_survenance": "2026-11-05",
            "x_circonstances": sejour + " Aucune part du régime de base pour ce séjour.",
            "x_montant_dommage": 800_000,
            "x_etat": "instruction",
        },
        {
            "x_name": "SIN-2026-0325",
            "x_police_id": police_habitation,
            "x_assure_id": remi,
            "x_date_survenance": "2026-11-12",
            "x_circonstances": "Rupture d'une canalisation dans la cuisine : meubles et plafond abîmés par l'eau. "
            "Rapport de l'expert reçu : dommage et valeur réelle du bien au jour du sinistre.",
            "x_montant_dommage": 4_000_000,
            "x_valeur_reelle": 20_000_000,
            "x_etat": "instruction",
        },
    ]
    _creer(odoo, "x_sinistre", lignes)
