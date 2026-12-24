"""Scénario transit-deb-1 (injecté par l'API) : six dossiers, trois clients qui appellent. Tout est fictif."""


def _creer(odoo, model, *valeurs):
    return odoo.call(model, "create", vals_list=list(valeurs))


def _conteneur(numero, sorte, plomb, colis, poids, volume, decharge=False, sortie=False, retour=False, franchise=10):
    return (0, 0, {
        "x_name": numero, "x_type": sorte, "x_plomb": plomb, "x_colis": colis, "x_poids": poids, "x_volume": volume,
        "x_date_dechargement": decharge, "x_date_sortie": sortie, "x_date_retour": retour,
        "x_jours_franchise": franchise,
    })  # fmt: skip


def _document(sorte, reference, etat="recu", date=False, remarque=False):
    return (0, 0, {
        "x_type": sorte, "x_name": reference, "x_etat": etat, "x_date_reception": date, "x_remarque": remarque,
    })  # fmt: skip


def seed(odoo):
    noms = ("Papeterie du Banian", "Froid et Cuisines Kpalezo", "Meubles Calebasse", "Optique Belle Vue du Lac")
    papeterie, froid, meubles, optique = _creer(
        odoo, "res.partner", *({"name": nom, "is_company": True, "city": "Abidjan"} for nom in noms)
    )
    contacts = (("Wilfried Tanoh", papeterie), ("Aïcha Doumbia", froid), ("Romaric Lobé", meubles))
    _creer(odoo, "res.partner", *({"name": nom, "parent_id": societe} for nom, societe in contacts))
    [compagnie] = odoo.search_read("res.partner", [("name", "=", "Compagnie Maritime du Golfe")], ["id"], limit=1)

    def dossier(numero, client, marchandise, navire, connaissement, etat, conteneurs, documents, **dates):
        return {
            "x_name": numero,
            "x_client_id": client,
            "x_marchandise": marchandise,
            "x_armateur_id": compagnie["id"],
            "x_navire": navire,
            "x_connaissement": connaissement,
            "x_etat": etat,
            "x_conteneur_ids": conteneurs,
            "x_document_ids": documents,
            **{f"x_date_{cle}": jour for cle, jour in dates.items()},
        }

    _creer(
        odoo,
        "x_dossier",
        dossier(
            "IMP-2026-031", papeterie, "Papier en rames", "Étoile du Sud", "CMG-ABJ-60412", "clos",
            [_conteneur("LGNU4102731", "20", "PL-20418", 420, 18900, 24, "2026-09-14", "2026-09-19", "2026-09-22")],
            [
                _document("connaissement", "CMG-ABJ-60412", date="2026-08-25"),
                _document("bae", "BAE-31877", date="2026-09-18"),
            ],
            depart="2026-08-21", arrivee_prevue="2026-09-13", arrivee="2026-09-14", bae="2026-09-18",
            livraison="2026-09-19",
        ),
        dossier(
            "IMP-2026-044", papeterie, "Papier en rames et enveloppes", "Vent d'Assinie", "CMG-ABJ-61877", "mer",
            [_conteneur("LGNU5203161", "20", "PL-22907", 390, 17550, 25)],
            [
                _document("facture", "FC-8841", date="2026-11-27"),
                _document("colisage", "LC-8841", date="2026-11-27"),
                _document("connaissement", "CMG-ABJ-61877", date="2026-12-02"),
                _document("fdi", "FDI-70231", date="2026-11-12"),
                _document("bsc", "BSC-50118", date="2026-12-04"),
                _document("rfcv", "RFCV à demander", "attendu"),
            ],
            depart="2026-11-28", arrivee_prevue="2026-12-22",
        ),
        dossier(
            "IMP-2026-041", froid, "Cuisinières à gaz", "Étoile du Sud", "CMG-ABJ-61544", "livre",
            [_conteneur("LGNU5209473", "40", "PL-22114", 160, 9600, 58, "2026-11-20", "2026-11-26", "2026-11-28")],
            [
                _document("rfcv", "RFCV-41190", date="2026-11-17"),
                _document("bae", "BAE-33025", date="2026-11-25"),
            ],
            depart="2026-10-28", arrivee_prevue="2026-11-20", arrivee="2026-11-20", bae="2026-11-25",
            livraison="2026-11-26",
        ),
        dossier(
            "IMP-2026-046", froid, "Réfrigérateurs", "Cap Lahou", "CMG-ABJ-61902", "arrive",
            [
                _conteneur("LGNU6304259", "40hc", "PL-23051", 96, 7200, 62, "2026-12-11"),
                _conteneur("LGNU6311900", "40hc", "PL-23052", 96, 7200, 62, "2026-12-11"),
            ],
            [
                _document("facture", "FC-2207", date="2026-11-20"),
                _document("colisage", "LC-2207", date="2026-11-20"),
                _document("connaissement", "CMG-ABJ-61902", date="2026-11-26"),
                _document("fdi", "FDI-70105", date="2026-11-05"),
                _document("bsc", "BSC-50077", date="2026-11-28"),
                _document("rfcv", "RFCV demandé le 08/12", "corriger",
                          remarque="Refusé : 192 colis au connaissement, 186 sur la liste de colisage"),
                _document("declaration", "Après le RFCV", "attendu"),
                _document("bae", "Après la déclaration", "attendu"),
            ],
            depart="2026-11-19", arrivee_prevue="2026-12-10", arrivee="2026-12-11",
        ),
        dossier(
            "IMP-2026-043", meubles, "Chaises et tables en kit", "Cap Lahou", "CMG-ABJ-61760", "livre",
            [
                _conteneur("LGNU7182535", "40", "PL-22871", 240, 11200, 60, "2026-12-04", "2026-12-09", "2026-12-12"),
                _conteneur("LGNU7028469", "40", "PL-22872", 236, 10900, 59, "2026-12-08", "2026-12-11"),
            ],
            [
                _document("connaissement", "CMG-ABJ-61760", date="2026-11-18"),
                _document("rfcv", "RFCV-41533", date="2026-12-01"),
                _document("bae", "BAE-33410", date="2026-12-09"),
            ],
            depart="2026-11-12", arrivee_prevue="2026-12-04", arrivee="2026-12-04", bae="2026-12-09",
            livraison="2026-12-11",
        ),
        dossier(
            "IMP-2026-047", optique, "Présentoirs", "Vent d'Assinie", "CMG-ABJ-61880", "mer",
            [_conteneur("LGNU8150640", "20", "PL-22911", 75, 4100, 21)],
            [_document("connaissement", "CMG-ABJ-61880", date="2026-12-02")],
            depart="2026-11-28", arrivee_prevue="2026-12-22",
        ),
    )  # fmt: skip
