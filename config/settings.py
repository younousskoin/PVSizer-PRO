"""Paramètres généraux de l'application PVSizer PRO V9."""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
PROJECTS_DIR = os.path.join(BASE_DIR, "projects")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
TESTS_DIR = os.path.join(BASE_DIR, "tests")

PANNEAUX_DB = os.path.join(DATA_DIR, "panneaux.xlsx")
ONDULEURS_DB = os.path.join(DATA_DIR, "onduleurs.xlsx")
BATTERIES_DB = os.path.join(DATA_DIR, "batteries.xlsx")
REGULATEURS_DB = os.path.join(DATA_DIR, "regulateurs.xlsx")
IRRADIATIONS_DB = os.path.join(DATA_DIR, "irradiations.xlsx")
LOGO_PATH = os.path.join(ASSETS_DIR, "logo.png")

APP_TITLE = "PVSizer PRO V9 — Suite d'Ingénierie Photovoltaïque & Météorologie"
APP_VERSION = "9.0.0"

PR_DEFAULT = 0.80
PERTES_CABLES_DEFAULT = 0.03
COEFF_TEMP_PUISSANCE = -0.0035
COEFF_TEMP_VOC = -0.0028
TEMP_STC = 25.0
NOCT_DEFAULT = 45.0

DEVISE_DEFAULT = "EUR (€)"
TARIF_KWH_DEFAULT = 0.18
TARIFS_DEVISE_DEFAUT = {
    "EUR (€)": 0.18,
    "USD ($)": 0.20,
    "GNF (FG)": 1650.0,
    "XOF (FCFA)": 125.0,
}

DUREE_VIE_PROJET_ANS = 25
TAUX_ACTUALISATION = 0.05
COUT_MAINTENANCE_PCT = 0.015

OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"

MOIS_NOMS = ["Jan", "Fev", "Mar", "Avr", "Mai", "Juin", "Juil", "Aout", "Sep", "Oct", "Nov", "Dec"]
JOURS_PAR_MOIS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
