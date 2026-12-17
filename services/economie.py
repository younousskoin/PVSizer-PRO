
"""Analyse technico-économique et comparaison de scénarios financiers sur 25 ans."""

import math
from typing import Any, Dict

from models.projet import ProjetPV
from services.ingenierie_pro import analyser_rentabilite_avancee


def analyser_rentabilite(projet: ProjetPV, prod_annuelle_kwh: float) -> Dict[str, Any]:
    """Calcule CAPEX, OPEX, ROI, VAN, TRI, LCOE, impact CO2 et trajectoires comparatives."""
    if not isinstance(projet, ProjetPV):
        raise TypeError("projet doit être une instance de ProjetPV.")

    prod_val = float(prod_annuelle_kwh)
    if not math.isfinite(prod_val) or prod_val < 0:
        raise ValueError("prod_annuelle_kwh doit être un nombre fini >= 0.")

    return analyser_rentabilite_avancee(projet=projet, prod_annuelle_kwh=prod_val)