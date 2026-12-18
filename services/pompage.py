"""Dimensionnement hydraulique et électrique du pompage solaire pour PVSizer PRO."""
import math
from typing import Any, Dict, List
import pandas as pd

GRAVITE = 9.81
MASSE_VOLUMIQUE_EAU = 1000.0


def calculer_besoin_pompage(
    volume_m3_jour: float,
    denivele_m: float,
    pertes_charge_pct: float = 10.0,
    heures_ensoleillement_eq: float = 5.0,
    rendement_pompe: float = 0.60,
    rendement_variateur: float = 0.95,
    facteur_securite_pv: float = 1.20,
) -> Dict[str, Any]:
    vol = max(0.0, float(volume_m3_jour))
    h_geo = max(0.0, float(denivele_m))
    hmt = h_geo * (1.0 + max(0.0, float(pertes_charge_pct)) / 100.0)
    h_eq = max(0.5, float(heures_ensoleillement_eq))

    energie_hyd_kwh_j = (MASSE_VOLUMIQUE_EAU * GRAVITE * vol * hmt) / 3.6e6
    rend_global = max(0.1, float(rendement_pompe) * float(rendement_variateur))
    energie_elec_kwh_j = energie_hyd_kwh_j / rend_global
    puissance_pompe_w = (energie_elec_kwh_j * 1000.0) / h_eq
    debit_moyen_m3h = vol / h_eq
    puissance_pv_recommandee_wc = puissance_pompe_w * float(facteur_securite_pv)

    return {
        "volume_m3_jour": round(vol, 2),
        "hmt_m": round(hmt, 2),
        "debit_moyen_m3h": round(debit_moyen_m3h, 2),
        "energie_hydraulique_kwh_j": round(energie_hyd_kwh_j, 3),
        "energie_electrique_kwh_j": round(energie_elec_kwh_j, 3),
        "puissance_pompe_w": round(puissance_pompe_w, 0),
        "puissance_pv_recommandee_wc": round(puissance_pv_recommandee_wc, 0),
    }


def selectionner_pompes_compatibles(
    chemin_xlsx: str,
    debit_requis_m3h: float,
    hmt_requise_m: float,
    top_n: int = 10,
) -> List[Dict[str, Any]]:
    df = pd.read_excel(chemin_xlsx, sheet_name="Pompes")
    filt = df[
        (df["Debit_Max_m3h"] >= float(debit_requis_m3h))
        & (df["HMT_Max_m"] >= float(hmt_requise_m))
    ].copy()
    if filt.empty:
        return []
    filt["ecart_puissance"] = (filt["Puissance_Nominale_W"] - (debit_requis_m3h * hmt_requise_m * 2.8)).abs()
    filt = filt.sort_values(["ecart_puissance", "Prix_Unitaire"]).head(top_n)
    return filt.to_dict(orient="records")