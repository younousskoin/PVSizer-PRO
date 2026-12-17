"""Paramètres généraux de l'application PVSizer PRO V9."""

import os
from typing import Dict, Tuple

BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR: str = os.path.join(BASE_DIR, "data")
PROJECTS_DIR: str = os.path.join(BASE_DIR, "projects")
REPORTS_DIR: str = os.path.join(BASE_DIR, "reports")
ASSETS_DIR: str = os.path.join(BASE_DIR, "assets")
TESTS_DIR: str = os.path.join(BASE_DIR, "tests")

PANNEAUX_DB: str = os.path.join(DATA_DIR, "panneaux.xlsx")
ONDULEURS_DB: str = os.path.join(DATA_DIR, "onduleurs.xlsx")
BATTERIES_DB: str = os.path.join(DATA_DIR, "batteries.xlsx")
REGULATEURS_DB: str = os.path.join(DATA_DIR, "regulateurs.xlsx")
IRRADIATIONS_DB: str = os.path.join(DATA_DIR, "irradiations.xlsx")
LOGO_PATH: str = os.path.join(ASSETS_DIR, "logo.png")

APP_TITLE: str = "PVSizer PRO — Ingénierie Photovoltaïque & Météorologie"
APP_VERSION: str = "1.0.0"

PR_DEFAULT: float = 0.80
PERTES_CABLES_DEFAULT: float = 0.03
COEFF_TEMP_PUISSANCE: float = -0.0035
COEFF_TEMP_VOC: float = -0.0028
TEMP_STC: float = 25.0
NOCT_DEFAULT: float = 45.0

DEVISE_DEFAULT: str = "EUR (€)"
TARIF_KWH_DEFAULT: float = 0.18
TARIFS_DEVISE_DEFAUT: Dict[str, float] = {
    "EUR (€)": 0.18,
    "USD ($)": 0.20,
    "GNF (FG)": 1650.0,
    "XOF (FCFA)": 125.0,
}

DUREE_VIE_PROJET_ANS: int = 25
TAUX_ACTUALISATION: float = 0.05
COUT_MAINTENANCE_PCT: float = 0.015

OPEN_METEO_ARCHIVE_URL: str = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_GEOCODING_URL: str = "https://geocoding-api.open-meteo.com/v1/search"

MOIS_NOMS: Tuple[str, ...] = (
    "Jan", "Fev", "Mar", "Avr", "Mai", "Juin",
    "Juil", "Aout", "Sep", "Oct", "Nov", "Dec",
)
JOURS_PAR_MOIS: Tuple[int, ...] = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)