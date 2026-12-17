
"""Simulation mensuelle, thermique, 24h et comparative de production photovoltaïque."""

import math
from typing import Any, Dict, List

from config.settings import (
    COEFF_TEMP_PUISSANCE,
    JOURS_PAR_MOIS,
    MOIS_NOMS,
    NOCT_DEFAULT,
    TEMP_STC,
)
from models.projet import ProjetPV


def _calculer_facteur_temp_mensuel(
    poa_kwh_m2_j: float,
    temp_amb: float,
    vent_ms: float = 3.0,
) -> tuple[float, float]:
    """Retourne (facteur_rendement_temp, t_cellule_c)."""
    poa_safe = max(0.0, float(poa_kwh_m2_j))
    amb_safe = float(temp_amb)
    vent_safe = max(0.0, float(vent_ms))

    facteur_vent = max(0.80, 1.0 - 0.02 * max(0.0, vent_safe - 1.5))
    irradiance_equiv_wm2 = (poa_safe * 1000.0) / 6.0
    t_cell = amb_safe + (((NOCT_DEFAULT - 20.0) / 800.0) * irradiance_equiv_wm2) * facteur_vent
    delta_t = t_cell - TEMP_STC

    coeff_temp = COEFF_TEMP_PUISSANCE if COEFF_TEMP_PUISSANCE <= 0 else -abs(COEFF_TEMP_PUISSANCE)
    f_temp = max(0.72, 1.0 + coeff_temp * delta_t)
    return f_temp, t_cell


def _simuler_pour_puissance(
    projet: ProjetPV,
    kwc: float,
    inclinaison: float | None = None,
    ratio_pertes: float | None = None,
) -> Dict[str, Any]:
    meteo = projet.meteo
    fallback_irrad = [4.5] * 12

    if len(meteo.poa_mensuel) == 12:
        poa_list = [max(0.0, float(x)) for x in meteo.poa_mensuel]
    elif len(meteo.ghi_mensuel) == 12:
        poa_list = [max(0.0, float(x)) for x in meteo.ghi_mensuel]
    else:
        poa_list = fallback_irrad

    if len(meteo.ghi_mensuel) == 12:
        ghi_list = [max(0.0, float(x)) for x in meteo.ghi_mensuel]
    else:
        ghi_list = list(poa_list)

    temp_list = (
        [float(t) for t in meteo.temp_mensuelle]
        if len(meteo.temp_mensuelle) == 12
        else [27.0] * 12
    )
    vent_ms = float(getattr(meteo, "vitesse_vent_ms", 3.0) or 3.0)

    kwc_val = max(0.0, float(kwc))
    conso_jour_kwh = max(0.0, float(projet.consommation_journaliere_kwh))
    pr_source = float(projet.pr_estime) if ratio_pertes is None else float(ratio_pertes)
    pr_base = max(0.50, min(0.98, pr_source))

    facteur_geom = 1.0
    if inclinaison is not None:
        inc_ref = float(getattr(meteo, "inclinaison_deg", 0.0) or 0.0)
        delta_inc = abs(float(inclinaison) - inc_ref)
        facteur_geom = max(0.75, 1.0 - 0.00045 * (delta_inc ** 1.4))

    prod_mensuelle: List[float] = []
    conso_mensuelle: List[float] = []
    surplus_mensuel: List[float] = []
    deficit_mensuel: List[float] = []
    autocons_mensuelle: List[float] = []
    pr_mensuel: List[float] = []
    t_cell_mensuelle: List[float] = []

    for i in range(12):
        jours = JOURS_PAR_MOIS[i]
        poa_j = poa_list[i] * facteur_geom
        temp_amb = temp_list[i]
        f_temp, t_cell = _calculer_facteur_temp_mensuel(poa_j, temp_amb, vent_ms)
        pr_mois = min(0.95, pr_base * f_temp)

        t_cell_mensuelle.append(round(t_cell, 1))
        pr_mensuel.append(round(pr_mois * 100.0, 1))

        prod_m = kwc_val * poa_j * jours * pr_mois
        conso_m = conso_jour_kwh * jours
        surplus_m = max(0.0, prod_m - conso_m)
        deficit_m = max(0.0, conso_m - prod_m)
        auto_m = min(prod_m, conso_m)

        prod_mensuelle.append(round(prod_m, 1))
        conso_mensuelle.append(round(conso_m, 1))
        surplus_mensuel.append(round(surplus_m, 1))
        deficit_mensuel.append(round(deficit_m, 1))
        autocons_mensuelle.append(round(auto_m, 1))

    prod_annuelle = sum(prod_mensuelle)
    conso_annuelle = sum(conso_mensuelle)
    surplus_annuel = sum(surplus_mensuel)
    deficit_annuel = sum(deficit_mensuel)
    autocons_annuelle = sum(autocons_mensuelle)

    taux_couv = (autocons_annuelle / conso_annuelle * 100.0) if conso_annuelle > 0 else 0.0
    taux_autocons = (autocons_annuelle / prod_annuelle * 100.0) if prod_annuelle > 0 else 0.0

    # Profil journalier moyen 24h (PV, Consommation, Batterie SoC, Appoint réseau)
    heures = list(range(24))
    courbe_pv_24h: List[float] = []
    courbe_conso_24h: List[float] = []
    courbe_batterie_24h: List[float] = []
    courbe_appoint_24h: List[float] = []

    soc = 75.0
    cap_utile = float(getattr(projet.batterie, "capacite_utile_kwh", 0.0) or 0.0)
    cap_kwh = max(1.0, cap_utile if cap_utile > 0 else conso_jour_kwh)
    poa_moy_j = (sum(poa_list) / 12.0) * facteur_geom
    pr_moy = (sum(pr_mensuel) / 1200.0) if pr_mensuel else 0.78

    for h in heures:
        if 6 <= h <= 19:
            sol = math.exp(-((h - 12.5) ** 2) / (2 * 2.35 ** 2))
            pv_kw = kwc_val * sol * (poa_moy_j / 4.5) * pr_moy
        else:
            pv_kw = 0.0

        base_load = (conso_jour_kwh / 24.0) * 0.60
        matin = (conso_jour_kwh * 0.07) * math.exp(-((h - 8.0) ** 2) / (2 * 1.5 ** 2))
        soir = (conso_jour_kwh * 0.12) * math.exp(-((h - 20.0) ** 2) / (2 * 2.1 ** 2))
        conso_kw = base_load + matin + soir

        bilan_kwh = pv_kw - conso_kw
        soc_avant = soc
        soc = max(20.0, min(100.0, soc + (bilan_kwh / cap_kwh) * 100.0))
        manque_kwh = max(0.0, -bilan_kwh - ((soc_avant - 20.0) / 100.0) * cap_kwh)

        courbe_pv_24h.append(round(pv_kw, 2))
        courbe_conso_24h.append(round(conso_kw, 2))
        courbe_batterie_24h.append(round(soc, 1))
        courbe_appoint_24h.append(round(manque_kwh, 2))

    return {
        "kwc": round(kwc_val, 2),
        "mois": MOIS_NOMS,
        "ghi_journalier_kwh_m2": [round(g, 2) for g in ghi_list],
        "poa_journalier_kwh_m2": [round(p * facteur_geom, 2) for p in poa_list],
        "ghi_mensuelle_kwh_m2": [round(g * JOURS_PAR_MOIS[i], 1) for i, g in enumerate(ghi_list)],
        "poa_mensuelle_kwh_m2": [round(p * JOURS_PAR_MOIS[i] * facteur_geom, 1) for i, p in enumerate(poa_list)],
        "temp_ambiante_c": [round(t, 1) for t in temp_list],
        "temp_cellule_c": t_cell_mensuelle,
        "pr_mensuel_pct": pr_mensuel,
        "prod_mensuelle_kwh": prod_mensuelle,
        "conso_mensuelle_kwh": conso_mensuelle,
        "surplus_mensuel_kwh": surplus_mensuel,
        "deficit_mensuel_kwh": deficit_mensuel,
        "autocons_mensuelle_kwh": autocons_mensuelle,
        "prod_annuelle_kwh": round(prod_annuelle, 1),
        "conso_annuelle_kwh": round(conso_annuelle, 1),
        "surplus_annuel_kwh": round(surplus_annuel, 1),
        "deficit_annuel_kwh": round(deficit_annuel, 1),
        "autocons_annuelle_kwh": round(autocons_annuelle, 1),
        "taux_couverture_pct": round(taux_couv, 1),
        "taux_autoconsommation_pct": round(taux_autocons, 1),
        "heures_24h": heures,
        "courbe_pv_24h": courbe_pv_24h,
        "courbe_conso_24h": courbe_conso_24h,
        "courbe_batterie_24h": courbe_batterie_24h,
        "courbe_appoint_24h": courbe_appoint_24h,
    }


def simuler_production_annuelle(projet: ProjetPV) -> Dict[str, Any]:
    """Simule la production annuelle du projet et génère les scénarios kWc et inclinaisons."""
    kwc_base = max(0.1, float(projet.panneau.puissance_totale_kwc))
    sim_base = _simuler_pour_puissance(projet, kwc_base)

    kwc_bas = round(kwc_base * 0.75, 2)
    kwc_haut = round(kwc_base * 1.25, 2)
    sim_bas = _simuler_pour_puissance(projet, kwc_bas)
    sim_haut = _simuler_pour_puissance(projet, kwc_haut)

    lat_val = getattr(projet.meteo, "latitude", None)
    inc_opt = round(abs(float(lat_val)), 1) if lat_val is not None else 15.0
    sim_inc_opt = _simuler_pour_puissance(projet, kwc_base, inclinaison=inc_opt)
    sim_inc_plat = _simuler_pour_puissance(projet, kwc_base, inclinaison=0.0)

    sim_base["comparaison_scenarios"] = [
        {
            "scenario": f"Sous-dimensionné ({kwc_bas} kWc)",
            "kwc": kwc_bas,
            "prod_kwh_an": sim_bas["prod_annuelle_kwh"],
            "couverture_pct": sim_bas["taux_couverture_pct"],
            "surplus_kwh_an": sim_bas["surplus_annuel_kwh"],
            "deficit_kwh_an": sim_bas["deficit_annuel_kwh"],
            "prod_mensuelle_kwh": sim_bas["prod_mensuelle_kwh"],
        },
        {
            "scenario": f"Projet Actuel ({kwc_base} kWc)",
            "kwc": kwc_base,
            "prod_kwh_an": sim_base["prod_annuelle_kwh"],
            "couverture_pct": sim_base["taux_couverture_pct"],
            "surplus_kwh_an": sim_base["surplus_annuel_kwh"],
            "deficit_kwh_an": sim_base["deficit_annuel_kwh"],
            "prod_mensuelle_kwh": sim_base["prod_mensuelle_kwh"],
        },
        {
            "scenario": f"Surdimensionné ({kwc_haut} kWc)",
            "kwc": kwc_haut,
            "prod_kwh_an": sim_haut["prod_annuelle_kwh"],
            "couverture_pct": sim_haut["taux_couverture_pct"],
            "surplus_kwh_an": sim_haut["surplus_annuel_kwh"],
            "deficit_kwh_an": sim_haut["deficit_annuel_kwh"],
            "prod_mensuelle_kwh": sim_haut["prod_mensuelle_kwh"],
        },
    ]

    sim_base["comparaison_inclinaisons"] = [
        {
            "label": "Toit plat (0°)",
            "inclinaison": 0.0,
            "prod_kwh_an": sim_inc_plat["prod_annuelle_kwh"],
            "prod_mensuelle_kwh": sim_inc_plat["prod_mensuelle_kwh"],
        },
        {
            "label": f"Inclinaison projet ({projet.meteo.inclinaison_deg}°)",
            "inclinaison": projet.meteo.inclinaison_deg,
            "prod_kwh_an": sim_base["prod_annuelle_kwh"],
            "prod_mensuelle_kwh": sim_base["prod_mensuelle_kwh"],
        },
        {
            "label": f"Inclinaison latitude ({inc_opt}°)",
            "inclinaison": inc_opt,
            "prod_kwh_an": sim_inc_opt["prod_annuelle_kwh"],
            "prod_mensuelle_kwh": sim_inc_opt["prod_mensuelle_kwh"],
        },
    ]
    return sim_base