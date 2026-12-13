"""Moteur de dimensionnement technique PV, Onduleur (MPPT/Voc) et Stockage Batterie."""
import math
from typing import Dict, Any, List
from models.projet import ProjetPV
from config.settings import COEFF_TEMP_VOC, TEMP_STC
from services.meteo import calculer_poa_mensuel

def dimensionner_champ_pv(projet: ProjetPV) -> Dict[str, Any]:
    conso_jour_kwh = projet.consommation_journaliere_kwh
    poa_mensuel = calculer_poa_mensuel(
        projet.meteo.ghi_mensuel,
        projet.meteo.latitude,
        projet.meteo.inclinaison_deg,
        projet.meteo.azimut_deg,
        projet.meteo.albedo
    )
    projet.meteo.poa_mensuel = poa_mensuel

    irrad_ref = min(poa_mensuel) if "Autonome" in projet.type_installation else (sum(poa_mensuel) / 12.0)
    irrad_ref = max(irrad_ref, 1.5)
    pr = max(0.5, projet.pr_estime)

    p_crete_requise_kwc = conso_jour_kwh / (irrad_ref * pr)
    p_unitaire_kwc = projet.panneau.puissance_wc / 1000.0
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

    t_min = projet.meteo.temp_min_record
    voc_max_module = pan.voc_v * (1.0 + COEFF_TEMP_VOC * (t_min - TEMP_STC))
    vmp_min_module = pan.vmp_v * (1.0 + COEFF_TEMP_VOC * (projet.meteo.temp_max_record + 25.0 - TEMP_STC))

    voc_string = voc_max_module * pan.nb_serie
    vmp_string_chaud = vmp_min_module * pan.nb_serie
    vmp_string_stc = pan.vmp_v * pan.nb_serie
    isc_total = pan.isc_a * pan.nb_parallele

    p_dc_kw = pan.puissance_totale_kwc
    p_ac_kw = ond.puissance_totale_kw
    ratio_dc_ac = round(p_dc_kw / p_ac_kw, 2) if p_ac_kw > 0 else 0.0

    if voc_string > ond.tension_dc_max_v:
        alertes.append(f"DANGER : Tension Voc à {t_min}°C ({voc_string:.1f} V) > Tension DC Max onduleur ({ond.tension_dc_max_v} V) !")
    if vmp_string_chaud < ond.plage_mppt_min_v:
        alertes.append(f"ATTENTION : Tension Vmp à chaud ({vmp_string_chaud:.1f} V) < Plage MPPT min ({ond.plage_mppt_min_v} V).")
    if vmp_string_stc > ond.plage_mppt_max_v:
        alertes.append(f"ATTENTION : Tension Vmp STC ({vmp_string_stc:.1f} V) > Plage MPPT max ({ond.plage_mppt_max_v} V).")
    if isc_total > ond.courant_max_a:
        alertes.append(f"DANGER : Courant Isc total ({isc_total:.1f} A) > Courant max admissible ({ond.courant_max_a} A).")
    if ratio_dc_ac > 1.35:
        alertes.append(f"INFO : Ratio DC/AC élevé ({ratio_dc_ac}) — risque d'écrêtage (clipping) en plein soleil.")
    elif ratio_dc_ac < 0.75 and p_dc_kw > 0:
        alertes.append(f"INFO : Onduleur surdimensionné (ratio DC/AC = {ratio_dc_ac}).")

    if p_ac_kw * 1000.0 < projet.puissance_appelee_max_w:
        alertes.append(f"ALERTE CHARGE : Puissance AC onduleur ({p_ac_kw*1000:.0f} W) < Puissance max des équipements ({projet.puissance_appelee_max_w:.0f} W).")

    nb_serie_opt = max(1, int((ond.plage_mppt_min_v + ond.plage_mppt_max_v) / 2.0 // max(pan.vmp_v, 1.0)))
    while nb_serie_opt > 1 and (nb_serie_opt * voc_max_module) >= ond.tension_dc_max_v * 0.95:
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
    conso_jour_kwh = projet.consommation_journaliere_kwh
    rendement_decharge = 0.95

    if ("Réseau" in projet.type_installation or "Sans Batterie" in projet.type_installation) and "Hybride" not in projet.type_installation:
        return {
            "capacite_requise_kwh": 0.0,
            "tension_bus_v": projet.onduleur.tension_batterie_v if projet.onduleur.tension_batterie_v > 0 else 48.0,
            "nb_serie_requis": 0,
            "nb_parallele_requis": 0,
            "nb_batteries_total": 0,
            "capacite_installee_kwh": 0.0,
            "capacite_utile_kwh": 0.0,
        }

    dod = max(0.2, bat.dod_max_pct / 100.0)
    capacite_requise_kwh = (conso_jour_kwh * bat.jours_autonomie) / (dod * rendement_decharge)

    tension_bus = projet.onduleur.tension_batterie_v if projet.onduleur.tension_batterie_v > 0 else 48.0
    nb_serie = max(1, round(tension_bus / max(bat.tension_nominale_v, 1.0)))
    energie_branche_kwh = (bat.energie_wh * nb_serie) / 1000.0
    nb_parallele = max(1, math.ceil(capacite_requise_kwh / max(energie_branche_kwh, 0.1)))
    nb_total = nb_serie * nb_parallele

    return {
        "capacite_requise_kwh": round(capacite_requise_kwh, 2),
        "tension_bus_v": tension_bus,
        "nb_serie_requis": nb_serie,
        "nb_parallele_requis": nb_parallele,
        "nb_batteries_total": nb_total,
        "capacite_installee_kwh": round((bat.energie_wh * nb_total) / 1000.0, 2),
        "capacite_utile_kwh": round(((bat.energie_wh * nb_total) / 1000.0) * dod, 2),
    }


def dimensionner_regulateur(projet: ProjetPV) -> Dict[str, Any]:
    """Calcule le dimensionnement et vérifie la compatibilité du régulateur de charge solaire."""
    pan = projet.panneau
    reg = projet.regulateur
    t_min = projet.meteo.temp_min_record

    voc_max_module = pan.voc_v * (1.0 + COEFF_TEMP_VOC * (t_min - TEMP_STC))
    voc_string = voc_max_module * pan.nb_serie
    p_pv_w = pan.puissance_wc * pan.quantite

    tension_bus = projet.onduleur.tension_batterie_v if projet.onduleur.tension_batterie_v > 0 else 48.0
    # Courant de charge côté batterie : I_charge = (P_pv * 1.15 marge) / V_bat
    courant_charge_requis_a = (p_pv_w * 1.15) / max(tension_bus, 12.0)

    nb_reg_recommande = max(1, math.ceil(courant_charge_requis_a / max(reg.courant_max_a, 5.0)))
    courant_installe_a = reg.courant_max_a * max(1, reg.quantite)

    alertes: List[str] = []
    if reg.actif:
        if voc_string > reg.tension_pv_max_v:
            alertes.append(
                f"DANGER : Tension Voc string à {t_min}°C ({voc_string:.1f} V) > Tension PV Max régulateur ({reg.tension_pv_max_v} V) !"
            )
        if courant_charge_requis_a > courant_installe_a:
            alertes.append(
                f"ATTENTION : Courant de charge requis ({courant_charge_requis_a:.1f} A sous {tension_bus:.0f}V) > Capacité installée ({courant_installe_a:.1f} A)."
            )
        if str(int(tension_bus)) not in str(reg.tension_batterie_v):
            alertes.append(
                f"INFO : Vérifiez la compatibilité de tension batterie ({reg.tension_batterie_v}) avec le bus DC ({tension_bus:.0f} V)."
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
