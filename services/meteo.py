"""Service météorologique : récupération API Open-Meteo, base Excel et transposition solaire (GHI -> POA)."""
import math
import urllib.request
import urllib.parse
import json
from typing import Dict, Any, List, Tuple
from config.settings import (
    IRRADIATIONS_DB, OPEN_METEO_ARCHIVE_URL, OPEN_METEO_GEOCODING_URL, NOCT_DEFAULT
)
from utils.excel_manager import lire_feuille_excel

JOURS_MILIEU_MOIS = [17, 47, 75, 105, 135, 162, 198, 228, 258, 288, 318, 344]

def charger_villes_locales() -> List[Dict[str, Any]]:
    return lire_feuille_excel(IRRADIATIONS_DB)

def calculer_poa_mensuel(
    ghi_mensuel: List[float],
    latitude: float,
    inclinaison_deg: float,
    azimut_deg: float = 180.0,
    albedo: float = 0.20
) -> List[float]:
    """Transposition GHI -> POA par le modèle isotrope de Liu & Jordan (décomposition d'Erbs)."""
    lat_rad = math.radians(latitude)
    beta_rad = math.radians(inclinaison_deg)

    poa_list = []
    for m_idx, ghi in enumerate(ghi_mensuel):
        if ghi <= 0:
            poa_list.append(0.0)
            continue

        n = JOURS_MILIEU_MOIS[m_idx]
        decl_rad = math.radians(23.45 * math.sin(math.radians(360.0 * (284 + n) / 365.0)))
        e0 = 1.0 + 0.033 * math.cos(math.radians(360.0 * n / 365.0))

        cos_ws = max(-1.0, min(1.0, -math.tan(lat_rad) * math.tan(decl_rad)))
        ws = math.acos(cos_ws)

        g_sc = 1.367
        h0 = max(0.1, (24.0 / math.pi) * g_sc * e0 * (
            math.cos(lat_rad) * math.cos(decl_rad) * math.sin(ws)
            + ws * math.sin(lat_rad) * math.sin(decl_rad)
        ))

        kt = max(0.15, min(0.85, ghi / h0))
        if kt <= 0.22:
            fd = 1.0 - 0.09 * kt
        elif kt <= 0.80:
            fd = 0.9511 - 0.1604 * kt + 4.388 * (kt ** 2) - 16.638 * (kt ** 3) + 12.336 * (kt ** 4)
        else:
            fd = 0.165

        hd = fd * ghi
        hb = max(0.0, ghi - hd)

        lat_eff = lat_rad - beta_rad if latitude >= 0 else lat_rad + beta_rad
        cos_ws_tilt = max(-1.0, min(1.0, -math.tan(lat_eff) * math.tan(decl_rad)))
        ws_tilt = min(ws, math.acos(cos_ws_tilt))

        num = math.cos(lat_eff) * math.cos(decl_rad) * math.sin(ws_tilt) + ws_tilt * math.sin(lat_eff) * math.sin(decl_rad)
        den = math.cos(lat_rad) * math.cos(decl_rad) * math.sin(ws) + ws * math.sin(lat_rad) * math.sin(decl_rad)
        rb = max(0.2, num / max(den, 1e-5))

        opt_azimut = 180.0 if latitude >= 0 else 0.0
        ecart_az = abs(((azimut_deg - opt_azimut + 180) % 360) - 180)
        facteur_azimut = 1.0 - 0.25 * (math.sin(beta_rad)) * (ecart_az / 180.0)

        poa_beam = hb * rb * facteur_azimut
        poa_diff = hd * (1.0 + math.cos(beta_rad)) / 2.0
        poa_refl = ghi * albedo * (1.0 - math.cos(beta_rad)) / 2.0

        poa_list.append(round(max(0.0, poa_beam + poa_diff + poa_refl), 2))

    return poa_list

def calculer_temperature_cellule(temp_amb_c: float, irradiance_wm2: float = 800.0, noct: float = NOCT_DEFAULT) -> float:
    return temp_amb_c + ((noct - 20.0) / 800.0) * irradiance_wm2

def geocoder_ville(nom_ville: str) -> Tuple[bool, Dict[str, Any], str]:
    try:
        q = urllib.parse.quote(nom_ville.strip())
        url = f"{OPEN_METEO_GEOCODING_URL}?name={q}&count=1&language=fr&format=json"
        req = urllib.request.Request(url, headers={"User-Agent": "PVSizerPro/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        results = data.get("results", [])
        if not results:
            return False, {}, f"Ville '{nom_ville}' introuvable via le géocodeur."
        top = results[0]
        return True, {
            "ville": top.get("name", nom_ville),
            "pays": top.get("country", ""),
            "latitude": float(top["latitude"]),
            "longitude": float(top["longitude"]),
        }, ""
    except Exception as exc:
        return False, {}, f"Erreur réseau géocodage : {exc}"

def recuperer_meteo_open_meteo(latitude: float, longitude: float, annee: int = 2024) -> Tuple[bool, Dict[str, Any], str]:
    try:
        params = urllib.parse.urlencode({
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "start_date": f"{annee}-01-01",
            "end_date": f"{annee}-12-31",
            "daily": "shortwave_radiation_sum,temperature_2m_mean,temperature_2m_min,temperature_2m_max,wind_speed_10m_max",
            "timezone": "auto"
        })
        url = f"{OPEN_METEO_ARCHIVE_URL}?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": "PVSizerPro/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        daily = data.get("daily", {})
        dates = daily.get("time", [])
        rad_mj = daily.get("shortwave_radiation_sum", [])
        t_mean = daily.get("temperature_2m_mean", [])
        t_min = daily.get("temperature_2m_min", [])
        t_max = daily.get("temperature_2m_max", [])
        wind = daily.get("wind_speed_10m_max", [])

        if not dates or not rad_mj:
            return False, {}, "Données solaires vides retournées par Open-Meteo."

        ghi_mois = [[] for _ in range(12)]
        temp_mois = [[] for _ in range(12)]
        valid_tmin, valid_tmax, valid_wind = [], [], []

        for idx, d_str in enumerate(dates):
            m_idx = int(d_str.split("-")[1]) - 1
            if rad_mj[idx] is not None:
                ghi_mois[m_idx].append(float(rad_mj[idx]) / 3.6)
            if t_mean[idx] is not None:
                temp_mois[m_idx].append(float(t_mean[idx]))
            if t_min[idx] is not None:
                valid_tmin.append(float(t_min[idx]))
            if t_max[idx] is not None:
                valid_tmax.append(float(t_max[idx]))
            if wind[idx] is not None:
                valid_wind.append(float(wind[idx]) / 3.6)

        return True, {
            "source": f"API Open-Meteo ({annee})",
            "ghi_mensuel": [round(sum(m) / len(m), 2) if m else 4.5 for m in ghi_mois],
            "temp_mensuelle": [round(sum(m) / len(m), 1) if m else 25.0 for m in temp_mois],
            "temp_min_record": round(min(valid_tmin), 1) if valid_tmin else 10.0,
            "temp_max_record": round(max(valid_tmax), 1) if valid_tmax else 38.0,
            "vitesse_vent_ms": round(sum(valid_wind) / len(valid_wind), 1) if valid_wind else 3.0,
        }, ""
    except Exception as exc:
        return False, {}, f"Erreur API Open-Meteo : {exc}"
