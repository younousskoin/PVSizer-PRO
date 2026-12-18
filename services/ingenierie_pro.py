"""Module d'ingénierie électrique DC/AC, protections, bilan énergétique et finance avancée (V9)."""
import math
from typing import Any, Dict, List, Optional

from models.projet import ProjetPV

JOURS_PAR_MOIS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
SECTIONS_NORMALES_MM2 = [
    1.5, 2.5, 4.0, 6.0, 10.0, 16.0, 25.0, 35.0, 50.0, 70.0, 95.0, 120.0, 150.0, 185.0, 240.0
]
CALIBRES_DISJONCTEURS_A = [
    6, 10, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160, 200, 250, 320, 400, 500, 630
]
# Courants admissibles indicatifs (cuivre, pose usuelle) pour éviter les sections trop fines à fort courant
COURANT_ADMISSIBLE_CU_A = {
    1.5: 15.0,
    2.5: 21.0,
    4.0: 27.0,
    6.0: 36.0,
    10.0: 50.0,
    16.0: 68.0,
    25.0: 89.0,
    35.0: 110.0,
    50.0: 134.0,
    70.0: 171.0,
    95.0: 207.0,
    120.0: 239.0,
    150.0: 275.0,
    185.0: 314.0,
    240.0: 370.0,
}


def _choisir_section_normalisee(section_min_mm2: float, courant_a: float = 0.0, est_cuivre: bool = True) -> float:
    # Facteur indicatif Iz aluminium/cuivre (~0.78) pour éviter le sous-dimensionnement thermique
    facteur_iz = 1.0 if est_cuivre else 0.78
    for s in SECTIONS_NORMALES_MM2:
        iz = COURANT_ADMISSIBLE_CU_A.get(s, 370.0) * facteur_iz
        if s >= section_min_mm2 and iz >= courant_a:
            return s
    return SECTIONS_NORMALES_MM2[-1]


def _choisir_calibre_normalise(courant_min_a: float) -> int:
    for c in CALIBRES_DISJONCTEURS_A:
        if c >= courant_min_a:
            return c
    return CALIBRES_DISJONCTEURS_A[-1]


def _calculer_tri_annuel(capex_total: float, flux_annuels: List[float]) -> Optional[float]:
    """Calcule le TRI (%) par dichotomie si un changement de signe de VAN existe sur [-50%, +300%]."""
    if capex_total <= 0 or not flux_annuels:
        return None

    def npv(rate: float) -> float:
        if rate <= -0.99:
            return float("inf")
        return -capex_total + sum(cf / ((1.0 + rate) ** (idx + 1)) for idx, cf in enumerate(flux_annuels))

    low, high = -0.50, 3.00
    npv_low = npv(low)
    npv_high = npv(high)
    if math.isnan(npv_low) or math.isnan(npv_high) or npv_low < 0 or npv_high > 0:
        return None

    for _ in range(80):
        mid = (low + high) / 2.0
        if npv(mid) > 0:
            low = mid
        else:
            high = mid
    return round(((low + high) / 2.0) * 100.0, 1)


def calculer_cables_et_chutes_tension(
    projet: ProjetPV,
    longueur_dc_m: float = 15.0,
    longueur_ac_m: float = 20.0,
    chute_max_dc_pct: float = 1.5,
    chute_max_ac_pct: float = 3.0,
    materiau: str = "Cuivre",
) -> Dict[str, Any]:
    """Calcule sections recommandées, chutes de tension réelles et protections DC/AC (V9)."""
    est_cuivre = "cuivre" in (materiau or "").lower()
    rho = 0.01724 if est_cuivre else 0.02826

    pan = projet.panneau
    ond = projet.onduleur
    nb_s = max(1, int(pan.nb_serie or 1))
    nb_p = max(1, int(pan.nb_parallele or 1))
    l_dc = max(0.5, float(longueur_dc_m or 0.5))
    l_ac = max(0.5, float(longueur_ac_m or 0.5))

    i_dc = max(0.5, float(pan.imp_a or 0.0) * nb_p)
    isc_string = max(0.5, float(pan.isc_a or 0.0) * nb_p)
    v_dc_calc = float(pan.vmp_v or 0.0) * nb_s
    v_dc = v_dc_calc if v_dc_calc >= 12.0 else max(12.0, float(getattr(projet, "tension_systeme_v", 0.0) or 12.0))
    voc_string = float(pan.voc_v or 0.0) * nb_s

    dv_dc_max = v_dc * (max(0.1, float(chute_max_dc_pct)) / 100.0)
    s_dc_min = (2.0 * rho * l_dc * i_dc) / max(dv_dc_max, 0.05)
    section_dc_mm2 = _choisir_section_normalisee(s_dc_min, courant_a=isc_string * 1.25, est_cuivre=est_cuivre)
    chute_dc_arr = round(((2.0 * rho * l_dc * i_dc) / section_dc_mm2) / v_dc * 100.0, 2)

    calibre_fusible_dc_a = _choisir_calibre_normalise(isc_string * 1.25)
    tension_spd_dc_v = 1000 if voc_string > 600 else (600 if voc_string > 250 else 250)

    p_ac_w = max(500.0, float(ond.puissance_nominale_w or 0.0) * max(1, int(ond.quantite or 1)))
    triphase = p_ac_w >= 8000.0
    dv_ac_pct = max(0.1, float(chute_max_ac_pct))

    if triphase:
        v_ac = 400.0
        i_ac = p_ac_w / (math.sqrt(3.0) * v_ac * 0.95)
        dv_ac_max = v_ac * (dv_ac_pct / 100.0)
        s_ac_min = (math.sqrt(3.0) * rho * l_ac * i_ac) / max(dv_ac_max, 0.05)
        section_ac_mm2 = _choisir_section_normalisee(s_ac_min, courant_a=i_ac * 1.25, est_cuivre=est_cuivre)
        chute_ac_arr = round(((math.sqrt(3.0) * rho * l_ac * i_ac) / section_ac_mm2) / v_ac * 100.0, 2)
    else:
        v_ac = 230.0
        i_ac = p_ac_w / (v_ac * 0.95)
        dv_ac_max = v_ac * (dv_ac_pct / 100.0)
        s_ac_min = (2.0 * rho * l_ac * i_ac) / max(dv_ac_max, 0.05)
        section_ac_mm2 = _choisir_section_normalisee(s_ac_min, courant_a=i_ac * 1.25, est_cuivre=est_cuivre)
        chute_ac_arr = round(((2.0 * rho * l_ac * i_ac) / section_ac_mm2) / v_ac * 100.0, 2)

    calibre_disjoncteur_ac_a = _choisir_calibre_normalise(i_ac * 1.25)
    puissance_crete_w = float(projet.puissance_crete_demar_w or 0.0)
    capacite_pointe_w = p_ac_w * 2.0
    pointe_ok = capacite_pointe_w >= puissance_crete_w

    return {
        "materiau": materiau,
        "longueur_dc_m": round(l_dc, 1),
        "courant_dc_a": round(i_dc, 2),
        "tension_dc_v": round(v_dc, 1),
        "voc_string_v": round(voc_string, 1),
        "section_dc_mm2": section_dc_mm2,
        "chute_dc_pct": chute_dc_arr,
        "dc_conforme": chute_dc_arr <= round(float(chute_max_dc_pct), 2),
        "fusible_dc_a": calibre_fusible_dc_a,
        "spd_dc_v": tension_spd_dc_v,
        "longueur_ac_m": round(l_ac, 1),
        "regime_ac": "Triphasé 400V" if triphase else "Monophasé 230V",
        "courant_ac_a": round(i_ac, 2),
        "section_ac_mm2": section_ac_mm2,
        "chute_ac_pct": chute_ac_arr,
        "ac_conforme": chute_ac_arr <= round(float(chute_max_ac_pct), 2),
        "disjoncteur_ac_a": calibre_disjoncteur_ac_a,
        "puissance_pointe_appel_w": round(puissance_crete_w, 0),
        "capacite_pointe_onduleur_w": round(capacite_pointe_w, 0),
        "pointe_conforme": pointe_ok,
    }


def construire_nomenclature_bom(projet: ProjetPV) -> List[Dict[str, Any]]:
    """Génère une nomenclature matérielle (BOM) structurée avec quantités, prix unitaires et totaux."""
    pan = projet.panneau
    ond = projet.onduleur
    bat = projet.batterie
    reg = getattr(projet, "regulateur", None)
    bom: List[Dict[str, Any]] = []

    if int(pan.quantite or 0) > 0:
        bom.append({
            "poste": "Champ PV",
            "designation": f"{pan.marque} {pan.modele} ({float(pan.puissance_wc or 0.0):.0f} Wc)",
            "unite": "unité",
            "quantite": int(pan.quantite),
            "prix_unitaire": round(float(pan.prix_unitaire or 0.0), 2),
            "total": round(float(pan.cout_total or 0.0), 2),
        })

    if int(ond.quantite or 0) > 0:
        bom.append({
            "poste": "Conversion",
            "designation": f"{ond.marque} {ond.modele} ({ond.type_onduleur}, {float(ond.puissance_nominale_w or 0.0):.0f} W)",
            "unite": "unité",
            "quantite": int(ond.quantite),
            "prix_unitaire": round(float(ond.prix_unitaire or 0.0), 2),
            "total": round(float(ond.cout_total or 0.0), 2),
        })

    if reg and getattr(reg, "actif", False) and int(reg.quantite or 0) > 0:
        bom.append({
            "poste": "Régulation Charge",
            "designation": f"{reg.marque} {reg.modele} ({reg.type_regulation}, {float(reg.courant_max_a or 0.0):.0f}A / {float(reg.tension_pv_max_v or 0.0):.0f}V)",
            "unite": "unité",
            "quantite": int(reg.quantite),
            "prix_unitaire": round(float(reg.prix_unitaire or 0.0), 2),
            "total": round(float(reg.cout_total or 0.0), 2),
        })

    if int(bat.quantite or 0) > 0:
        bom.append({
            "poste": "Stockage",
            "designation": f"{bat.marque} {bat.modele} ({bat.technologie}, {float(bat.energie_wh or 0.0):.0f} Wh)",
            "unite": "unité",
            "quantite": int(bat.quantite),
            "prix_unitaire": round(float(bat.prix_unitaire or 0.0), 2),
            "total": round(float(bat.cout_total or 0.0), 2),
        })

    cout_divers = float(projet.cout_installation_divers or 0.0)
    bom.append({
        "poste": "BOS & Génie Civil",
        "designation": "Structures de montage, coffrets DC/AC, protections foudre/SPD, câblage & pose",
        "unite": "forfait",
        "quantite": 1,
        "prix_unitaire": round(cout_divers, 2),
        "total": round(cout_divers, 2),
    })

    return bom


def analyser_rentabilite_avancee(
    projet: ProjetPV,
    prod_annuelle_kwh: float,
    taux_actualisation: float = 0.05,
    inflation_tarif_pct: float = 2.5,
    opex_annuel_pct: float = 1.5,
    remplacement_bat_an: int = 8,
    facteur_rachat_surplus: float = 0.60,
    indexer_remplacement_inflation: bool = True,
) -> Dict[str, Any]:
    """Calcule CAPEX, OPEX, remplacements périodiques, cash-flows cumulés, VAN, ROI, TRI et LCOE."""
    bom = construire_nomenclature_bom(projet)
    capex_total = sum(item["total"] for item in bom)
    opex_annuel = capex_total * (float(opex_annuel_pct) / 100.0)

    reg = getattr(projet, "regulateur", None)
    cout_regulateurs = (
        float(reg.cout_total or 0.0) if (reg and getattr(reg, "actif", False) and int(reg.quantite or 0) > 0) else 0.0
    )
    cout_remplacement_bat = float(projet.batterie.cout_total or 0.0)

    conso_annuelle_kwh = max(0.0, float(projet.consommation_journaliere_kwh or 0.0)) * 365.0
    prod_base = max(0.0, float(prod_annuelle_kwh or 0.0))
    tarif_base = max(0.01, float(projet.tarif_kwh or 0.01))
    degradation_annuelle = 0.005
    rachat_surplus = max(0.0, float(facteur_rachat_surplus))

    flux_annuels: List[float] = []
    flux_cumules: List[float] = [-round(capex_total, 2)]
    cout_sans_pv_cumule: List[float] = [0.0]
    cout_avec_pv_cumule: List[float] = [round(capex_total, 2)]

    cumul = -capex_total
    sans_pv_cum = 0.0
    avec_pv_cum = capex_total
    van = -capex_total
    energie_actualisee = 0.0
    cout_actualise = capex_total
    roi_annees = None

    for an in range(1, 26):
        fact_deg = (1.0 - degradation_annuelle) ** (an - 1)
        fact_inf = (1.0 + float(inflation_tarif_pct) / 100.0) ** (an - 1)
        fact_act = (1.0 + float(taux_actualisation)) ** an

        prod_an = prod_base * fact_deg
        autocons_an = min(prod_an, conso_annuelle_kwh)
        surplus_an = max(0.0, prod_an - autocons_an)
        tarif_an = tarif_base * fact_inf

        facture_sans_pv = conso_annuelle_kwh * tarif_an
        fact_remp = fact_inf if indexer_remplacement_inflation else 1.0
        remplacement_an = (
            cout_remplacement_bat * fact_remp
            if (remplacement_bat_an > 0 and an % remplacement_bat_an == 0 and an < 25)
            else 0.0
        )
        economie_an = autocons_an * tarif_an + surplus_an * (tarif_an * rachat_surplus)
        flux_net = economie_an - opex_annuel - remplacement_an
        facture_avec_pv = max(0.0, facture_sans_pv - economie_an) + opex_annuel + remplacement_an

        prev_cumul = cumul
        cumul += flux_net
        sans_pv_cum += facture_sans_pv
        avec_pv_cum += facture_avec_pv

        if roi_annees is None and cumul >= 0 and flux_net > 0:
            roi_annees = round((an - 1) + ((-prev_cumul) / flux_net), 1)

        van += flux_net / fact_act
        energie_actualisee += prod_an / fact_act
        cout_actualise += (opex_annuel + remplacement_an) / fact_act

        flux_annuels.append(round(flux_net, 2))
        flux_cumules.append(round(cumul, 2))
        cout_sans_pv_cumule.append(round(sans_pv_cum, 2))
        cout_avec_pv_cumule.append(round(avec_pv_cum, 2))

    tri_pct = _calculer_tri_annuel(capex_total, flux_annuels)
    lcoe = (cout_actualise / energie_actualisee) if energie_actualisee > 0 else 0.0
    co2_evite_t_an = (prod_base * 0.45) / 1000.0

    scenarios = [
        ("bas", 1.15, 0.85),
        ("base", 1.00, 1.00),
        ("haut", 0.90, 1.15),
    ]
    comparaison_financiere: Dict[str, Any] = {}
    for cle, ratio_cap, ratio_prod in scenarios:
        cap_s = capex_total * ratio_cap
        opex_s = cap_s * (float(opex_annuel_pct) / 100.0)
        remp_s_unitaire = cout_remplacement_bat * ratio_cap
        cum_s = -cap_s
        van_s = -cap_s
        fc_s = [-round(cap_s, 2)]
        roi_s = None
        for an in range(1, 26):
            prod_s = (prod_base * ratio_prod) * ((1.0 - degradation_annuelle) ** (an - 1))
            fact_inf_s = (1.0 + float(inflation_tarif_pct) / 100.0) ** (an - 1)
            tarif_s = tarif_base * fact_inf_s
            auto_s = min(prod_s, conso_annuelle_kwh)
            surp_s = max(0.0, prod_s - auto_s)
            econ_s = auto_s * tarif_s + surp_s * (tarif_s * rachat_surplus)
            fact_remp_s = fact_inf_s if indexer_remplacement_inflation else 1.0
            remp_s = (
                remp_s_unitaire * fact_remp_s
                if (remplacement_bat_an > 0 and an % remplacement_bat_an == 0 and an < 25)
                else 0.0
            )
            cf_s = econ_s - opex_s - remp_s
            prev_s = cum_s
            cum_s += cf_s
            if roi_s is None and cum_s >= 0 and cf_s > 0:
                roi_s = round((an - 1) + ((-prev_s) / cf_s), 1)
            van_s += cf_s / ((1.0 + float(taux_actualisation)) ** an)
            fc_s.append(round(cum_s, 2))
        comparaison_financiere[cle] = {
            "capex": round(cap_s, 2),
            "van": round(van_s, 2),
            "roi": roi_s if roi_s is not None else "> 25",
            "flux_cumules": fc_s,
        }

    return {
        "bom": bom,
        "cout_pv": round(float(projet.panneau.cout_total or 0.0), 2),
        "cout_onduleur": round(float(projet.onduleur.cout_total or 0.0), 2),
        "cout_regulateurs": round(cout_regulateurs, 2),
        "cout_batteries": round(cout_remplacement_bat, 2),
        "cout_annexes": round(float(projet.cout_installation_divers or 0.0), 2),
        "capex_total": round(capex_total, 2),
        "opex_annuel": round(opex_annuel, 2),
        "roi_annees": roi_annees if roi_annees is not None else "> 25",
        "van_25_ans": round(van, 2),
        "tri_pct": tri_pct,
        "lcoe": round(lcoe, 4),
        "flux_annuels": flux_annuels,
        "flux_cumules": flux_cumules,
        "cout_sans_pv_cumule": cout_sans_pv_cumule,
        "cout_avec_pv_cumule": cout_avec_pv_cumule,
        "comparaison_financiere": comparaison_financiere,
        "co2_evite_tonnes_an": round(co2_evite_t_an, 2),
        "co2_evite_25_ans": round(co2_evite_t_an * 25.0, 1),
    }