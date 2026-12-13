"""Tests de validation technique et économique pour PVSizer PRO V9."""
import unittest
from models.projet import ProjetPV
from services.dimensionnement import (
    dimensionner_champ_pv,
    verifier_compatibilite_onduleur,
    dimensionner_batteries,
    dimensionner_regulateur,
)
from services.production import simuler_production_annuelle
from services.ingenierie_pro import calculer_cables_et_chutes_tension, analyser_rentabilite_avancee


class TestPVSizerV9(unittest.TestCase):
    def setUp(self):
        self.projet = ProjetPV(nom_projet="Test V9 Conakry", client="MKA Test")
        self.projet.panneau.quantite = 12
        self.projet.panneau.nb_serie = 6
        self.projet.panneau.nb_parallele = 2
        self.projet.batterie.quantite = 2

    def test_dimensionnement_et_protections(self):
        pv_res = dimensionner_champ_pv(self.projet)
        self.assertGreater(pv_res["nb_panneaux_recommande"], 0)

        ond_res = verifier_compatibilite_onduleur(self.projet)
        self.assertIn("voc_string_v", ond_res)

        bat_res = dimensionner_batteries(self.projet)
        self.assertGreater(bat_res["capacite_requise_kwh"], 0)

        reg_res = dimensionner_regulateur(self.projet)
        self.assertIn("courant_charge_requis_a", reg_res)

        cables = calculer_cables_et_chutes_tension(self.projet)
        self.assertIn("fusible_dc_a", cables)
        self.assertIn("disjoncteur_ac_a", cables)
        self.assertGreater(cables["section_dc_mm2"], 0)
        self.assertGreater(cables["section_ac_mm2"], 0)

    def test_production_et_finance(self):
        prod = simuler_production_annuelle(self.projet)
        self.assertGreater(prod["prod_annuelle_kwh"], 0)
        eco = analyser_rentabilite_avancee(self.projet, prod["prod_annuelle_kwh"])
        self.assertGreater(eco["capex_total"], 0)
        self.assertEqual(len(eco["flux_annuels"]), 25)



    def test_installation_reseau_sans_batterie(self):
        self.projet.type_installation = "Autoconsommation Réseau (Sans Batterie)"
        self.projet.batterie.quantite = 0
        bat_res = dimensionner_batteries(self.projet)
        self.assertEqual(bat_res["capacite_requise_kwh"], 0.0)
        self.assertEqual(bat_res["nb_batteries_total"], 0)
        prod = simuler_production_annuelle(self.projet)
        eco = analyser_rentabilite_avancee(self.projet, prod["prod_annuelle_kwh"])
        self.assertEqual(eco["cout_batteries"], 0.0)

    def test_alerte_voc_et_pointe_demarrage(self):
        self.projet.panneau.nb_serie = 15
        self.projet.onduleur.tension_dc_max_v = 450.0
        ond_res = verifier_compatibilite_onduleur(self.projet)
        self.assertFalse(ond_res["conforme"])
        self.assertTrue(any("DANGER" in a for a in ond_res["alertes"]))


if __name__ == "__main__":
    unittest.main()
