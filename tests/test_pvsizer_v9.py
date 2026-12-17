"""Tests de validation technique et économique pour PVSizer PRO V9."""

import unittest

from models.projet import ProjetPV
from services.dimensionnement import (
    dimensionner_batteries,
    dimensionner_champ_pv,
    dimensionner_regulateur,
    verifier_compatibilite_onduleur,
)
from services.ingenierie_pro import (
    analyser_rentabilite_avancee,
    calculer_cables_et_chutes_tension,
)
from services.production import simuler_production_annuelle


class TestPVSizerV9(unittest.TestCase):
    def setUp(self):
        self.projet = ProjetPV(nom_projet="Test V9 Conakry", client="MKA Test")
        self.projet.panneau.quantite = 12
        self.projet.panneau.nb_serie = 6
        self.projet.panneau.nb_parallele = 2
        self.projet.batterie.quantite = 2

    def test_dimensionnement_et_protections(self):
        pv_res = dimensionner_champ_pv(self.projet)
        self.assertIsInstance(pv_res, dict)
        self.assertGreater(pv_res.get("nb_panneaux_recommande", 0), 0)

        ond_res = verifier_compatibilite_onduleur(self.projet)
        self.assertIsInstance(ond_res, dict)
        self.assertIn("voc_string_v", ond_res)
        self.assertGreater(ond_res["voc_string_v"], 0)

        bat_res = dimensionner_batteries(self.projet)
        self.assertIsInstance(bat_res, dict)
        self.assertGreater(bat_res.get("capacite_requise_kwh", 0), 0)

        reg_res = dimensionner_regulateur(self.projet)
        self.assertIsInstance(reg_res, dict)
        self.assertIn("courant_charge_requis_a", reg_res)
        self.assertGreaterEqual(reg_res["courant_charge_requis_a"], 0)

        cables = calculer_cables_et_chutes_tension(self.projet)
        self.assertIsInstance(cables, dict)
        self.assertIn("fusible_dc_a", cables)
        self.assertIn("disjoncteur_ac_a", cables)
        self.assertGreater(cables.get("section_dc_mm2", 0), 0)
        self.assertGreater(cables.get("section_ac_mm2", 0), 0)

    def test_production_et_finance(self):
        prod = simuler_production_annuelle(self.projet)
        self.assertIsInstance(prod, dict)
        self.assertGreater(prod.get("prod_annuelle_kwh", 0), 0)

        eco = analyser_rentabilite_avancee(self.projet, prod["prod_annuelle_kwh"])
        self.assertIsInstance(eco, dict)
        self.assertGreater(eco.get("capex_total", 0), 0)
        self.assertIn("flux_annuels", eco)
        self.assertEqual(len(eco["flux_annuels"]), 25)

    def test_installation_reseau_sans_batterie(self):
        self.projet.type_installation = "Autoconsommation Réseau (Sans Batterie)"
        self.projet.batterie.quantite = 0
        self.projet.batterie.nb_serie = 0
        self.projet.batterie.nb_parallele = 0

        bat_res = dimensionner_batteries(self.projet)
        self.assertEqual(bat_res.get("capacite_requise_kwh"), 0.0)
        self.assertEqual(bat_res.get("nb_batteries_total"), 0)

        prod = simuler_production_annuelle(self.projet)
        eco = analyser_rentabilite_avancee(self.projet, prod["prod_annuelle_kwh"])
        self.assertEqual(eco.get("cout_batteries"), 0.0)

    def test_alerte_voc_et_pointe_demarrage(self):
        # 1. Dépassement de tension DC max / fenêtre MPPT par string long
        self.projet.panneau.nb_serie = 15
        self.projet.panneau.quantite = 15 * self.projet.panneau.nb_parallele
        self.projet.onduleur.tension_dc_max_v = 450.0
        ond_res = verifier_compatibilite_onduleur(self.projet)
        self.assertIn("conforme", ond_res)
        self.assertFalse(ond_res["conforme"])
        self.assertTrue(
            any("DANGER" in str(a).upper() for a in ond_res.get("alertes", [])),
            f"Alerte DANGER attendue dans {ond_res.get('alertes')}",
        )

        # 2. Pointe de démarrage supérieure à la puissance nominale onduleur
        self.projet.panneau.nb_serie = 6
        self.projet.panneau.quantite = 12
        self.projet.onduleur.tension_dc_max_v = 1000.0
        self.projet.onduleur.puissance_nominale_w = 500.0
        self.projet.equipements = [
            {
                "nom": "Pompe lourde",
                "puissance_w": 1000.0,
                "quantite": 1,
                "heures_jour": 2.0,
                "facteur_demarrage": 4.0,
            }
        ]
        self.assertGreater(self.projet.puissance_crete_demar_w, self.projet.onduleur.puissance_nominale_w)


if __name__ == "__main__":
    unittest.main()