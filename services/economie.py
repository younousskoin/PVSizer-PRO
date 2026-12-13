"""Analyse technico-économique et comparaison de scénarios financiers sur 25 ans."""
from typing import Dict, Any
from models.projet import ProjetPV
from services.ingenierie_pro import analyser_rentabilite_avancee


def analyser_rentabilite(projet: ProjetPV, prod_annuelle_kwh: float) -> Dict[str, Any]:
    """Calcule CAPEX, OPEX, ROI, VAN, TRI, LCOE, impact CO2 et trajectoires comparatives."""
    return analyser_rentabilite_avancee(projet=projet, prod_annuelle_kwh=prod_annuelle_kwh)
