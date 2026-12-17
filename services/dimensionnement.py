
"""Moteur de dimensionnement technique PV, Onduleur (MPPT/Voc), Régulateur et Stockage Batterie."""
import math
from typing import Any, Dict, List

from config.settings import COEFF_TEMP_VOC, TEMP_STC
from models.projet import ProjetPV
from services.meteo import calculer_poa_mensuel


def _voc_module_a_temperature(voc_stc: float, coeff_temp_voc: float, temp_c: float) -> float:
    """Calcule la tension en circuit ouvert d'un module à une température donnée (°C)."""
    return voc_stc * (1.0 + coeff_temp_voc * (temp_c - TEMP_STC))


def _vmp_module_a_chaud(
    vmp_stc: float,
    coeff_temp_voc: float,
    temp_amb_max: float,
    noct_c: float = 45.0,
    irradiance_wm2: float = 800.0,
) -> float:
    """Estime la tension MPP d'un module à chaud via la température cellule NOCT."""
    t_cell = temp_amb_max + ((noct_c - 20.0) / 800.0) * irradiance_wm2
    return vmp_stc * (1.0 + coeff_temp_voc * (t_cell - TEMP_STC))


def dimensionner_champ_pv(projet: ProjetPV) -> Dict[str, Any]:
    conso_jour_kwh = max(0.0, float(projet.consommation_journaliere_kwh or 0.0))
    poa_mensuel = calculer_poa_mensuel(
        projet.meteo.ghi_mensuel,
        projet.meteo.latitude,
        projet.meteo.inclinaison_deg,
        projet.meteo.azimut_deg,
        projet.meteo.albedo,
    )
    projet.meteo.poa_mensuel = poa_mensuel

    if poa_mensuel:
        irrad_ref = (
            min(poa_mensuel)
            if "Autonome" in (projet.type_installation or "")
            else (sum(poa_mensuel) / len(poa_mensuel))
        )
    else:
        irrad_ref = 4.5

    irrad_ref = max(float(irrad_ref), 1.5)
    pr = max(0.5, min(float(projet.pr_estime or 0.8), 0.98))

    p_crete_requise_kwc = conso_jour_kwh / (irrad_ref * pr)
    p_unitaire_kwc = max(float(projet.panneau.puissance_wc or 0.0) / 1000.0, 0.05)
    nb_panneaux_recommande = max(1, math.ceil(p_crete_requise_kwc / p_unitaire_kwc))

    return {
        "irrad_ref_kwh_m2_j": round(irrad_ref, 2),
        "p_crete_requise_kwc": round(p_crete_requise_kwc, 2),
        "nb_panneaux_recommande": nb_panneaux_recommande,
        "p_crete_installee_kwc": round(nb_panneaux_recommande * p_unitaire_kwc, 2),
    }


def verifier_compatibilite_onduleur(projet: ProjetPV) -> Dict[str, Any]:
    alertes: List[str] = []
    pan = projet.panneau
    ond = projet.onduleur

    nb_serie = max(1, int(pan.nb_serie or 1))
    nb_parallele = max(1, int(pan.nb_parallele or 1))
    t_min = float(projet.meteo.temp_min_record)
    t_max = float(projet.meteo.temp_max_record)
    noct = float(getattr(pan, "noct_c", 45.0) or 45.0)

    voc_max_module = _voc_module_a_temperature(float(pan.voc_v), float(COEFF_TEMP_VOC), t_min)
    vmp_min_module = _vmp_module_a_chaud(float(pan.vmp_v), float(COEFF_TEMP_VOC), t_max, noct_c=noct)

    voc_string = voc_max_module * nb_serie
    vmp_string_chaud = vmp_min_module * nb_serie
    vmp_string_stc = float(pan.vmp_v) * nb_serie
    isc_total = float(pan.isc_a) * nb_parallele

    p_dc_kw = float(pan.puissance_totale_kwc or 0.0)
    p_ac_kw = float(ond.puissance_totale_kw or 0.0)
    ratio_dc_ac = round(p_dc_kw / p_ac_kw, 2) if p_ac_kw > 0 else 0.0

    if voc_string > float(ond.tension_dc_max_v):
        alertes.append(
            f"DANGER : Tension Voc à {t_min}°C ({voc_string:.1f} V) > Tension DC Max onduleur ({ond.tension_dc_max_v} V) !"
        )
    if vmp_string_chaud < float(ond.plage_mppt_min_v):
        alertes.append(
            f"ATTENTION : Tension Vmp à chaud ({vmp_string_chaud:.1f} V) < Plage MPPT min ({ond.plage_mppt_min_v} V)."
        )
    if vmp_string_stc > float(ond.plage_mppt_max_v):
        alertes.append(
            f"ATTENTION : Tension Vmp STC ({vmp_string_stc:.1f} V) > Plage MPPT max ({ond.plage_mppt_max_v} V)."
        )
    if isc_total > float(ond.courant_max_a):
        alertes.append(
            f"DANGER : Courant Isc total ({isc_total:.1f} A) > Courant max admissible ({ond.courant_max_a} A)."
        )
    if ratio_dc_ac > 1.35:
        alertes.append(
            f"INFO : Ratio DC/AC élevé ({ratio_dc_ac}) — risque d'écrêtage (clipping) en plein soleil."
        )
    elif 0.0 < ratio_dc_ac < 0.75 and p_dc_kw > 0:
        alertes.append(f"INFO : Onduleur surdimensionné (ratio DC/AC = {ratio_dc_ac}).")

    if p_ac_kw * 1000.0 < float(projet.puissance_appelee_max_w or 0.0):
        alertes.append(
            f"ALERTE CHARGE : Puissance AC onduleur ({p_ac_kw * 1000:.0f} W) < Puissance max des équipements ({projet.puissance_appelee_max_w:.0f} W)."
        )

    vmp_ref = max(float(pan.vmp_v or 0.0), 1.0)
    mppt_moy = (float(ond.plage_mppt_min_v) + float(ond.plage_mppt_max_v)) / 2.0
    nb_serie_opt = max(1, int(mppt_moy // vmp_ref))
    while nb_serie_opt > 1 and (nb_serie_opt * voc_max_module) >= float(ond.tension_dc_max_v) * 0.95:
        nb_serie_opt -= 1

    return {
        "voc_max_module_v": round(voc_max_module, 2),
        "voc_string_v": round(voc_string, 1),
        "vmp_string_stc_v": round(vmp_string_stc, 1),
        "vmp_string_chaud_v": round(vmp_string_chaud, 1),
        "isc_total_a": round(isc_total, 2),
        "ratio_dc_ac": ratio_dc_ac,
        "nb_serie_suggere": nb_serie_opt,
        "conforme": len([a for a in alertes if "DANGER" in a or "ALERTE" in a]) == 0,
        "alertes": alertes,
    }


def dimensionner_batteries(projet: ProjetPV) -> Dict[str, Any]:
    bat = projet.batterie
    conso_jour_kwh = max(0.0, float(projet.consommation_journaliere_kwh or 0.0))
    rendement_decharge = 0.95
    type_inst = projet.type_installation or ""

    tension_bus = (
        float(projet.onduleur.tension_batterie_v)
        if float(projet.onduleur.tension_batterie_v or 0.0) > 0
        else 48.0
    )

    if ("Réseau" in type_inst or "Sans Batterie" in type_inst) and "Hybride" not in type_inst:
        return {
            "capacite_requise_kwh": 0.0,
            "tension_bus_v": tension_bus,
            "nb_serie_requis": 0,
            "nb_parallele_requis": 0,
            "nb_batteries_total": 0,
            "capacite_installee_kwh": 0.0,
            "capacite_utile_kwh": 0.0,
        }

    dod = max(0.2, min(float(bat.dod_max_pct or 80.0) / 100.0, 1.0))
    jours_auto = max(0.0, float(bat.jours_autonomie or 1.0))
    capacite_requise_kwh = (conso_jour_kwh * jours_auto) / (dod * rendement_decharge)

    tension_bat = max(float(bat.tension_nominale_v or 12.0), 1.0)
    nb_serie = max(1, round(tension_bus / tension_bat))
    energie_wh = max(float(bat.energie_wh or 0.0), 1.0)
    energie_branche_kwh = (energie_wh * nb_serie) / 1000.0
    nb_parallele = max(1, math.ceil(capacite_requise_kwh / max(energie_branche_kwh, 0.1)))
    nb_total = nb_serie * nb_parallele
    capacite_installee_kwh = (energie_wh * nb_total) / 1000.0

    return {
        "capacite_requise_kwh": round(capacite_requise_kwh, 2),
        "tension_bus_v": tension_bus,
        "nb_serie_requis": nb_serie,
        "nb_parallele_requis": nb_parallele,
        "nb_batteries_total": nb_total,
        "capacite_installee_kwh": round(capacite_installee_kwh, 2),
        "capacite_utile_kwh": round(capacite_installee_kwh * dod, 2),
    }


def dimensionner_regulateur(projet: ProjetPV) -> Dict[str, Any]:
    """Calcule le dimensionnement et vérifie la compatibilité du régulateur de charge solaire."""
    pan = projet.panneau
    reg = projet.regulateur
    t_min = float(projet.meteo.temp_min_record)
    nb_serie = max(1, int(pan.nb_serie or 1))

    voc_max_module = _voc_module_a_temperature(float(pan.voc_v), float(COEFF_TEMP_VOC), t_min)
    voc_string = voc_max_module * nb_serie
    p_pv_w = float(pan.puissance_wc or 0.0) * max(1, int(pan.quantite or nb_serie))

    tension_bus = (
        float(projet.onduleur.tension_batterie_v)
        if float(projet.onduleur.tension_batterie_v or 0.0) > 0
        else 48.0
    )
    courant_charge_requis_a = (p_pv_w * 1.15) / max(tension_bus, 12.0)

    courant_max_reg = max(float(reg.courant_max_a or 0.0), 5.0)
    nb_reg_recommande = max(1, math.ceil(courant_charge_requis_a / courant_max_reg))
    courant_installe_a = float(reg.courant_max_a or 0.0) * max(1, int(reg.quantite or 1))

    alertes: List[str] = []
    if reg.actif:
        if voc_string > float(reg.tension_pv_max_v):
            alertes.append(
                f"DANGER : Tension Voc string à {t_min}°C ({voc_string:.1f} V) > Tension PV Max régulateur ({reg.tension_pv_max_v} V) !"
            )
        if courant_charge_requis_a > courant_installe_a:
            alertes.append(
                f"ATTENTION : Courant de charge requis ({courant_charge_requis_a:.1f} A sous {tension_bus:.0f}V) > Capacité installée ({courant_installe_a:.1f} A)."
            )

    return {
        "tension_bus_v": tension_bus,
        "voc_string_v": round(voc_string, 1),
        "courant_charge_requis_a": round(courant_charge_requis_a, 1),
        "courant_installe_a": round(courant_installe_a, 1),
        "nb_regulateurs_recommande": nb_reg_recommande,
        "conforme": len([a for a in alertes if "DANGER" in a or "ATTENTION" in a]) == 0,
        "alertes": alertes,
    }