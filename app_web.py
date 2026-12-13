"""Interface web locale (Streamlit) complète pour PVSizer PRO."""

import base64
import csv
from datetime import datetime
import io
import json
import os
import re
import sys
import tempfile
import uuid
import zipfile
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
import streamlit as st

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config.settings import (
    APP_TITLE,
    APP_VERSION,
    BATTERIES_DB,
    DATA_DIR,
    DEVISE_DEFAULT,
    JOURS_PAR_MOIS,
    LOGO_PATH,
    MOIS_NOMS,
    ONDULEURS_DB,
    PANNEAUX_DB,
    PROJECTS_DIR,
    PR_DEFAULT,
    REGULATEURS_DB,
    REPORTS_DIR,
    TARIFS_DEVISE_DEFAUT,
)
from models.projet import ProjetPV
from utils.excel_manager import lire_feuille_excel
from utils.file_manager import charger_projet, lister_projets, sauvegarder_projet
from services.session_auth import (
    charger_etat_session,
    connecter_utilisateur,
    deconnecter_utilisateur,
    mettre_a_jour_preferences,
)
from services.meteo import (
    calculer_poa_mensuel,
    charger_villes_locales,
    geocoder_ville,
    recuperer_meteo_open_meteo,
)
from services.dimensionnement import (
    dimensionner_batteries,
    dimensionner_champ_pv,
    dimensionner_regulateur,
    verifier_compatibilite_onduleur,
)
from services.production import simuler_production_annuelle
from services.economie import analyser_rentabilite
from services.ingenierie_pro import calculer_cables_et_chutes_tension
from services.export_pdf import generer_rapport_pdf


THEMES_DISPONIBLES = [
    "Clair",
    "Bleu Acier",
    "Sombre",
    "Solaire Ambre",
    "Émeraude Énergie",
    "Ardoise Pro",
]

EQUIPEMENTS_PAR_DEFAUT = [
    {"nom": "Éclairage LED intérieur", "puissance_w": 15.0, "quantite": 6, "heures_jour": 5.0, "facteur_demarrage": 1.0},
    {"nom": "Réfrigérateur / Congélateur solaire", "puissance_w": 120.0, "quantite": 1, "heures_jour": 10.0, "facteur_demarrage": 3.0},
    {"nom": "Téléviseur & Box / Routeur", "puissance_w": 85.0, "quantite": 1, "heures_jour": 5.0, "facteur_demarrage": 1.0},
    {"nom": "Ordinateur portable & Chargeurs", "puissance_w": 65.0, "quantite": 2, "heures_jour": 4.0, "facteur_demarrage": 1.0},
    {"nom": "Pompe / Ventilateur / Divers", "puissance_w": 250.0, "quantite": 1, "heures_jour": 2.0, "facteur_demarrage": 2.5},
]

VUES_RESULTATS = [
    "Production, Conso & Cash-Flow",
    "Irradiation, Température & PR",
    "Scénarios kWc & Inclinaisons",
    "Profil 24h (PV, Conso & Batterie)",
    "Surplus, Déficit & Répartition CAPEX",
    "Coûts Cumulés & Comparatif",
]


def _appliquer_equipements_par_defaut(proj: ProjetPV):
    if not getattr(proj, "equipements", None):
        proj.equipements = [dict(item) for item in EQUIPEMENTS_PAR_DEFAUT]


def _logo_svg_data_uri(accent: str = "#38BDF8", sun: str = "#F59E0B", bg: str = "#0F172A") -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96">'
        f'<defs><linearGradient id="pvsGrad" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" stop-color="{accent}"/><stop offset="100%" stop-color="#2563EB"/>'
        f'</linearGradient></defs>'
        f'<rect x="4" y="4" width="88" height="88" rx="22" fill="{bg}" stroke="{accent}" stroke-width="2.5"/>'
        f'<circle cx="66" cy="28" r="10" fill="{sun}"/>'
        f'<line x1="66" y1="11" x2="66" y2="15" stroke="{sun}" stroke-width="2.5" stroke-linecap="round"/>'
        f'<line x1="66" y1="41" x2="66" y2="45" stroke="{sun}" stroke-width="2.5" stroke-linecap="round"/>'
        f'<line x1="49" y1="28" x2="53" y2="28" stroke="{sun}" stroke-width="2.5" stroke-linecap="round"/>'
        f'<line x1="79" y1="28" x2="83" y2="28" stroke="{sun}" stroke-width="2.5" stroke-linecap="round"/>'
        f'<polygon points="22,52 54,44 68,66 36,74" fill="url(#pvsGrad)" stroke="#E2E8F0" stroke-width="1.5"/>'
        f'<line x1="38" y1="48" x2="52" y2="70" stroke="#E2E8F0" stroke-width="1.2"/>'
        f'<line x1="29" y1="63" x2="61" y2="55" stroke="#E2E8F0" stroke-width="1.2"/>'
        f'<polyline points="18,80 34,80 40,75 46,85 52,80 78,80" fill="none" stroke="{sun}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


st.set_page_config(
    page_title="PVSizer PRO — Ingénierie Solaire & Météo",
    page_icon=LOGO_PATH if LOGO_PATH and os.path.exists(LOGO_PATH) else _logo_svg_data_uri(),
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _palette(theme: str) -> dict:
    if theme == "Sombre":
        return {
            "dark": True,
            "bg_page": "radial-gradient(circle at 15% 0%, #1E293B 0%, #0B1120 55%, #050811 100%)",
            "bg_card": "#111827",
            "bg_soft": "#0F172A",
            "txt_main": "#F8FAFC",
            "txt_muted": "#94A3B8",
            "border_col": "#1F2937",
            "accent": "#38BDF8",
            "accent_2": "#FBBF24",
            "badge_bg": "rgba(56, 189, 248, 0.14)",
            "btn_bg": "linear-gradient(135deg, #0284C7 0%, #2563EB 100%)",
            "btn_txt": "#FFFFFF",
            "shadow": "0 10px 24px -6px rgba(0, 0, 0, 0.50)",
            "plot_bg": "#111827",
            "grid_col": "#334155",
        }
    if theme == "Solaire Ambre":
        return {
            "dark": True,
            "bg_page": "radial-gradient(circle at 85% 0%, #291D0B 0%, #111827 55%, #090D16 100%)",
            "bg_card": "#171F2E",
            "bg_soft": "#101622",
            "txt_main": "#FFFBEB",
            "txt_muted": "#CBD5E1",
            "border_col": "#2B364B",
            "accent": "#F59E0B",
            "accent_2": "#38BDF8",
            "badge_bg": "rgba(245, 158, 11, 0.16)",
            "btn_bg": "linear-gradient(135deg, #D97706 0%, #EA580C 100%)",
            "btn_txt": "#FFFFFF",
            "shadow": "0 10px 24px -6px rgba(0, 0, 0, 0.50)",
            "plot_bg": "#171F2E",
            "grid_col": "#334155",
        }
    if theme == "Émeraude Énergie":
        return {
            "dark": False,
            "bg_page": "linear-gradient(180deg, #ECFDF5 0%, #F8FAFC 50%, #E6F4F1 100%)",
            "bg_card": "#FFFFFF",
            "bg_soft": "#F4FBF8",
            "txt_main": "#064E3B",
            "txt_muted": "#475569",
            "border_col": "#A7F3D0",
            "accent": "#059669",
            "accent_2": "#D97706",
            "badge_bg": "rgba(5, 150, 105, 0.12)",
            "btn_bg": "linear-gradient(135deg, #059669 0%, #0D9488 100%)",
            "btn_txt": "#FFFFFF",
            "shadow": "0 8px 20px -6px rgba(6, 78, 59, 0.10)",
            "plot_bg": "#FFFFFF",
            "grid_col": "#CBD5E1",
        }
    if theme == "Ardoise Pro":
        return {
            "dark": False,
            "bg_page": "linear-gradient(180deg, #E2E8F0 0%, #F8FAFC 55%, #E2E8F0 100%)",
            "bg_card": "#FFFFFF",
            "bg_soft": "#F1F5F9",
            "txt_main": "#1E293B",
            "txt_muted": "#475569",
            "border_col": "#94A3B8",
            "accent": "#0284C7",
            "accent_2": "#EAB308",
            "badge_bg": "rgba(2, 132, 199, 0.12)",
            "btn_bg": "linear-gradient(135deg, #334155 0%, #0284C7 100%)",
            "btn_txt": "#FFFFFF",
            "shadow": "0 8px 20px -6px rgba(30, 41, 59, 0.10)",
            "plot_bg": "#FFFFFF",
            "grid_col": "#CBD5E1",
        }
    if theme == "Clair":
        return {
            "dark": False,
            "bg_page": "linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 55%, #F1F5F9 100%)",
            "bg_card": "#FFFFFF",
            "bg_soft": "#F8FAFC",
            "txt_main": "#0F172A",
            "txt_muted": "#64748B",
            "border_col": "#E2E8F0",
            "accent": "#0F766E",
            "accent_2": "#EA580C",
            "badge_bg": "rgba(15, 118, 110, 0.10)",
            "btn_bg": "linear-gradient(135deg, #0F766E 0%, #0284C7 100%)",
            "btn_txt": "#FFFFFF",
            "shadow": "0 8px 20px -6px rgba(15, 23, 42, 0.08)",
            "plot_bg": "#FFFFFF",
            "grid_col": "#CBD5E1",
        }
    return {
        "dark": False,
        "bg_page": "linear-gradient(180deg, #E2E8F0 0%, #F1F5F9 45%, #E9EFF6 100%)",
        "bg_card": "#FFFFFF",
        "bg_soft": "#F8FAFC",
        "txt_main": "#0F2642",
        "txt_muted": "#475569",
        "border_col": "#CBD5E1",
        "accent": "#1D4ED8",
        "accent_2": "#D97706",
        "badge_bg": "rgba(29, 78, 216, 0.10)",
        "btn_bg": "linear-gradient(135deg, #1E40AF 0%, #2563EB 100%)",
        "btn_txt": "#FFFFFF",
        "shadow": "0 8px 22px -6px rgba(15, 38, 66, 0.10)",
        "plot_bg": "#FFFFFF",
        "grid_col": "#CBD5E1",
    }


def _render_logo(pal: dict, size_px: int = 72):
    if LOGO_PATH and os.path.exists(LOGO_PATH):
        st.image(LOGO_PATH, width=size_px)
    else:
        uri = _logo_svg_data_uri(
            accent=pal["accent"],
            sun=pal["accent_2"],
            bg=pal["bg_soft"] if pal["dark"] else "#0F2642",
        )
        st.markdown(
            f'<img src="{uri}" width="{size_px}" height="{size_px}" '
            f'style="border-radius:16px; display:block;" alt="Logo PVSizer PRO" />',
            unsafe_allow_html=True,
        )


def _injecter_css(pal: dict):
    st.markdown(
        f"""
        <style>
            .stApp {{
                background: {pal["bg_page"]};
                color: {pal["txt_main"]};
                font-family: "Inter", "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
            }}
            .block-container {{
                padding-top: 0.85rem;
                padding-bottom: 3.3rem;
                max-width: 1380px;
            }}
            .pvs-hero {{
                background: {pal["bg_card"]};
                border: 1px solid {pal["border_col"]};
                border-left: 5px solid {pal["accent"]};
                border-radius: 12px;
                padding: 16px 20px;
                box-shadow: {pal["shadow"]};
                margin-bottom: 10px;
            }}
            .pvs-badge {{
                display: inline-block;
                background: {pal["badge_bg"]};
                color: {pal["accent"]};
                font-size: 0.72rem;
                font-weight: 700;
                letter-spacing: 0.04em;
                text-transform: uppercase;
                padding: 3px 9px;
                border-radius: 999px;
                margin-bottom: 6px;
            }}
            .pvs-title {{
                font-size: 1.50rem;
                font-weight: 800;
                color: {pal["txt_main"]};
                margin: 0 0 4px 0;
                line-height: 1.2;
                letter-spacing: -0.01em;
            }}
            .pvs-subtitle {{
                font-size: 0.90rem;
                color: {pal["txt_muted"]};
                margin: 0;
                line-height: 1.45;
            }}
            .pvs-status-strip {{
                background: {pal["bg_soft"]};
                border: 1px solid {pal["border_col"]};
                border-radius: 8px;
                font-size: 0.82rem;
                color: {pal["txt_muted"]};
                padding: 7px 12px;
                margin-bottom: 10px;
                font-variant-numeric: tabular-nums;
            }}
            .pvs-status-strip strong {{
                color: {pal["accent"]};
            }}
            .pvs-step-pill {{
                background: {pal["bg_soft"]};
                border: 1px solid {pal["border_col"]};
                border-radius: 8px;
                padding: 5px 8px;
                text-align: center;
                font-size: 0.75rem;
                font-weight: 600;
                color: {pal["txt_muted"]};
            }}
            .pvs-step-pill.done {{
                border-color: #10B981;
                color: #10B981;
                background: rgba(16, 185, 129, 0.08);
            }}
            .pvs-pipe-card {{
                background: {pal["bg_soft"]};
                border: 1px solid {pal["border_col"]};
                border-top: 3px solid {pal["accent"]};
                border-radius: 10px;
                padding: 11px 10px;
                min-height: 112px;
                box-shadow: {pal["shadow"]};
                margin-bottom: 6px;
                transition: transform 0.15s ease, border-color 0.15s ease;
            }}
            .pvs-pipe-card:hover {{
                transform: translateY(-2px);
                border-color: {pal["accent"]};
            }}
            .pvs-pipe-title {{
                font-size: 0.85rem;
                font-weight: 700;
                color: {pal["accent"]};
                text-align: center;
                margin-bottom: 5px;
            }}
            .pvs-pipe-desc {{
                font-size: 0.75rem;
                color: {pal["txt_muted"]};
                text-align: center;
                line-height: 1.38;
            }}
            .pvs-kpi-card {{
                background: {pal["bg_card"]};
                border: 1px solid {pal["border_col"]};
                border-bottom: 3px solid {pal["accent"]};
                border-radius: 10px;
                padding: 10px 10px;
                text-align: center;
                box-shadow: {pal["shadow"]};
            }}
            .pvs-kpi-label {{
                font-size: 0.72rem;
                font-weight: 600;
                color: {pal["txt_muted"]};
                margin-bottom: 3px;
                text-transform: uppercase;
                letter-spacing: 0.02em;
            }}
            .pvs-kpi-val {{
                font-size: 0.92rem;
                font-weight: 800;
                color: {pal["txt_main"]};
                font-variant-numeric: tabular-nums;
            }}
            .pvs-pill-ok, .pvs-pill-warn, .pvs-pill-info {{
                display: inline-flex;
                align-items: center;
                gap: 6px;
                font-size: 0.76rem;
                font-weight: 700;
                padding: 4px 10px;
                border-radius: 999px;
                margin-bottom: 8px;
                letter-spacing: 0.02em;
            }}
            .pvs-pill-ok {{
                color: #059669;
                background: rgba(16, 185, 129, 0.12);
                border: 1px solid rgba(16, 185, 129, 0.35);
            }}
            .pvs-pill-warn {{
                color: #D97706;
                background: rgba(245, 158, 11, 0.14);
                border: 1px solid rgba(245, 158, 11, 0.38);
            }}
            .pvs-pill-info {{
                color: {pal["accent"]};
                background: {pal["badge_bg"]};
                border: 1px solid {pal["border_col"]};
            }}
            .pvs-sheet-meta {{
                background: {pal["bg_soft"]};
                border: 1px solid {pal["border_col"]};
                border-left: 3px solid {pal["accent"]};
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 0.80rem;
                color: {pal["txt_muted"]};
                margin-bottom: 10px;
                font-variant-numeric: tabular-nums;
            }}
            .pvs-sheet-meta strong {{
                color: {pal["txt_main"]};
            }}
            .pvs-statusbar {{
                position: fixed;
                left: 0;
                right: 0;
                bottom: 0;
                background: {pal["bg_card"]};
                border-top: 1px solid {pal["border_col"]};
                color: {pal["txt_muted"]};
                font-size: 0.77rem;
                padding: 6px 18px;
                z-index: 999;
                backdrop-filter: blur(8px);
                font-variant-numeric: tabular-nums;
            }}
            div[data-testid="stVerticalBlockBorderWrapper"] {{
                background-color: {pal["bg_card"]};
                border-color: {pal["border_col"]};
                border-radius: 12px;
                box-shadow: {pal["shadow"]};
            }}
            div[data-testid="stMetricValue"] {{
                font-variant-numeric: tabular-nums;
            }}
            div[data-testid="stDataFrame"] {{
                border: 1px solid {pal["border_col"]};
                border-radius: 10px;
                overflow: hidden;
                font-variant-numeric: tabular-nums;
            }}
            div[data-testid="stExpander"] {{
                background: {pal["bg_soft"]};
                border: 1px solid {pal["border_col"]};
                border-radius: 10px;
            }}
            button[data-baseweb="tab"] {{
                font-weight: 600;
                border-radius: 8px 8px 0 0;
            }}
            div.stButton > button,
            div[data-testid="stFormSubmitButton"] > button,
            div[data-testid="stDownloadButton"] > button {{
                background: {pal["btn_bg"]};
                color: {pal["btn_txt"]};
                border: none;
                border-radius: 8px;
                font-size: 0.83rem;
                font-weight: 600;
                padding: 0.38rem 0.80rem;
                box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
                transition: transform 0.12s ease, filter 0.15s ease;
            }}
            div.stButton > button:hover,
            div[data-testid="stFormSubmitButton"] > button:hover,
            div[data-testid="stDownloadButton"] > button:hover {{
                filter: brightness(1.06);
                transform: translateY(-1px);
            }}
            div[data-testid="stRadio"] > div[role="radiogroup"] {{
                display: flex;
                flex-wrap: wrap;
                background: {pal["bg_card"]};
                border: 1px solid {pal["border_col"]};
                border-radius: 10px;
                padding: 6px 10px;
                box-shadow: {pal["shadow"]};
                gap: 6px;
            }}
            div[data-testid="stRadio"] label {{
                border-radius: 7px;
                padding: 4px 10px !important;
                font-weight: 600;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_status_badge(kind: str, text: str):
    css_cls = {"ok": "pvs-pill-ok", "warn": "pvs-pill-warn"}.get(kind, "pvs-pill-info")
    icon = {"ok": "✓", "warn": "⚠"}.get(kind, "ℹ")
    st.markdown(f'<div class="{css_cls}">{icon} {text}</div>', unsafe_allow_html=True)


def _rows_to_csv_bytes(rows: list[dict]) -> bytes:
    if not rows:
        return b""
    buf = io.StringIO()
    fieldnames = list(rows[0].keys())
    writer = csv.DictWriter(buf, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return buf.getvalue().encode("utf-8-sig")


def _fig_to_bytes(fig: Figure, fmt: str = "png", facecolor: str | None = None, dpi: int = 160) -> bytes:
    buf = io.BytesIO()
    kwargs = {"format": fmt, "bbox_inches": "tight"}
    if fmt.lower() == "png":
        kwargs["dpi"] = dpi
    if facecolor:
        kwargs["facecolor"] = facecolor
    fig.savefig(buf, **kwargs)
    buf.seek(0)
    return buf.getvalue()


def _construire_figure_architecture(proj: ProjetPV, pal: dict) -> Figure:
    fig = Figure(figsize=(10.8, 3.7), dpi=160, facecolor=pal["plot_bg"])
    ax = fig.add_subplot(111)
    ax.set_facecolor(pal["plot_bg"])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 38)
    ax.axis("off")

    type_inst = proj.type_installation or ""
    avec_bat = ("Réseau" not in type_inst) or ("Hybride" in type_inst)
    avec_reseau = ("Réseau" in type_inst) or ("Hybride" in type_inst)
    avec_reg = bool(proj.regulateur.actif)

    def _box(x0, y0, w, h, titre, sous, edge_col, title_col=None):
        rect = FancyBboxPatch(
            (x0, y0),
            w,
            h,
            boxstyle="round,pad=0.55,rounding_size=1.3",
            linewidth=1.8,
            edgecolor=edge_col,
            facecolor=pal["bg_soft"],
        )
        ax.add_patch(rect)
        ax.text(
            x0 + w / 2.0,
            y0 + h * 0.64,
            titre,
            ha="center",
            va="center",
            fontsize=8.6,
            fontweight="bold",
            color=title_col or pal["txt_main"],
        )
        ax.text(
            x0 + w / 2.0,
            y0 + h * 0.28,
            sous,
            ha="center",
            va="center",
            fontsize=7.3,
            color=pal["txt_muted"],
        )

    ax.text(
        2,
        35.2,
        f"Schéma d'Architecture Système — {proj.nom_projet} ({type_inst})",
        fontsize=10.5,
        fontweight="bold",
        color=pal["txt_main"],
    )
    ax.text(
        2,
        32.3,
        f"Site : {proj.meteo.ville} ({proj.meteo.pays})  |  PR : {proj.pr_estime}",
        fontsize=8.0,
        color=pal["txt_muted"],
    )

    _box(
        3,
        18.0,
        21.0,
        10.0,
        f"Champ PV ({proj.panneau.puissance_totale_kwc:.2f} kWc)",
        f"{proj.panneau.quantite} mod. ({proj.panneau.nb_serie}S×{proj.panneau.nb_parallele}P)",
        pal["accent_2"],
        pal["accent_2"],
    )

    if avec_reg:
        _box(
            30.0,
            18.0,
            20.0,
            10.0,
            f"Régulateur ({proj.regulateur.type_regulation})",
            f"{proj.regulateur.quantite} × {proj.regulateur.courant_max_a:.0f}A",
            pal["accent_2"],
            pal["accent_2"],
        )
        ax.annotate(
            "",
            xy=(29.5, 23.0),
            xytext=(24.5, 23.0),
            arrowprops=dict(arrowstyle="->", color=pal["accent_2"], lw=1.8),
        )
        ax.annotate(
            "",
            xy=(55.5, 23.0),
            xytext=(50.5, 23.0),
            arrowprops=dict(arrowstyle="->", color=pal["accent_2"], lw=1.8),
        )
    else:
        ax.annotate(
            "",
            xy=(55.5, 23.0),
            xytext=(24.5, 23.0),
            arrowprops=dict(arrowstyle="->", color=pal["accent_2"], lw=1.8),
        )
        ax.text(40.0, 24.8, "Bus DC / MPPT", ha="center", va="bottom", fontsize=7.2, color=pal["txt_muted"])

    _box(
        56.0,
        18.0,
        20.0,
        10.0,
        f"Onduleur ({proj.onduleur.type_onduleur})",
        f"{proj.onduleur.quantite} × {proj.onduleur.puissance_nominale_w:.0f} W",
        pal["accent"],
        pal["accent"],
    )

    _box(
        81.0,
        18.0,
        17.0,
        10.0,
        f"Charges ({proj.consommation_journaliere_kwh:.2f} kWh/j)",
        f"Max {proj.puissance_appelee_max_w:.0f} W",
        pal["accent"],
        pal["txt_main"],
    )
    ax.annotate(
        "",
        xy=(80.5, 23.0),
        xytext=(76.5, 23.0),
        arrowprops=dict(arrowstyle="->", color=pal["accent"], lw=1.8),
    )

    if avec_bat:
        _box(
            55.0,
            2.5,
            22.0,
            9.5,
            f"Batteries ({proj.batterie.capacite_totale_kwh:.1f} kWh)",
            f"{proj.batterie.quantite} × {proj.batterie.tension_nominale_v:.0f}V/{proj.batterie.capacite_ah:.0f}Ah",
            "#10B981",
            "#10B981",
        )
        ax.annotate(
            "",
            xy=(66.0, 12.5),
            xytext=(66.0, 17.5),
            arrowprops=dict(arrowstyle="<->", color="#10B981", lw=1.7),
        )

    if avec_reseau:
        _box(
            81.0,
            2.5,
            17.0,
            9.5,
            "Réseau AC",
            f"Tarif {proj.tarif_kwh} {proj.devise}/kWh",
            pal["accent"],
            pal["accent"],
        )
        ax.annotate(
            "",
            xy=(89.5, 12.5),
            xytext=(89.5, 17.5),
            arrowprops=dict(arrowstyle="<->", color=pal["accent"], lw=1.7, ls="--"),
        )

    fig.tight_layout(pad=0.3)
    return fig


def _construire_figure_vue(proj: ProjetPV, pal: dict, vue: str) -> Figure:
    prod = proj.resultats.get("production", {}) if proj.resultats else {}
    eco = proj.resultats.get("economie", {}) if proj.resultats else {}
    dev = proj.devise
    mois = prod.get("mois", MOIS_NOMS)
    x = list(range(len(mois)))

    fig = Figure(figsize=(11.4, 3.9), dpi=130, facecolor=pal["plot_bg"])
    ax1 = fig.add_subplot(121)
    ax2 = fig.add_subplot(122)
    for ax in (ax1, ax2):
        ax.set_facecolor(pal["plot_bg"])
        ax.tick_params(colors=pal["txt_main"])
        ax.xaxis.label.set_color(pal["txt_main"])
        ax.yaxis.label.set_color(pal["txt_main"])
        ax.title.set_color(pal["txt_main"])
        for spine in ax.spines.values():
            spine.set_color(pal["grid_col"])
    fig.subplots_adjust(wspace=0.35, bottom=0.18, top=0.86, left=0.07, right=0.94)

    if vue == "Irradiation, Température & PR":
        ghi_j = prod.get("ghi_journalier_kwh_m2", [g / 30.4 for g in prod.get("ghi_mensuelle_kwh_m2", [150] * 12)])
        poa_j = prod.get("poa_journalier_kwh_m2", [q / 30.4 for q in prod.get("poa_mensuelle_kwh_m2", [160] * 12)])
        ax1.plot(x, ghi_j, marker="o", markersize=3.5, color="#0284C7", linewidth=2.2, label="GHI (kWh/m²/j)")
        ax1.plot(x, poa_j, marker="s", markersize=3.5, color="#F59E0B", linewidth=2.2, label="POA Incliné (kWh/m²/j)")
        ax1.set_xticks(x)
        ax1.set_xticklabels(mois, fontsize=8)
        ax1.set_ylabel("Irradiation (kWh/m²/j)", fontsize=9)
        ax1.set_title(f"Irradiation Solaire Journalière — {proj.meteo.ville}", fontsize=10, fontweight="bold")
        ax1.legend(fontsize=8)
        ax1.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

        t_amb = prod.get("temp_ambiante_c", [27.0] * 12)
        t_cell = prod.get("temp_cellule_c", [38.0] * 12)
        pr_m = prod.get("pr_mensuel_pct", [80.0] * 12)
        ax2.plot(x, t_amb, marker="o", markersize=3.5, color="#0EA5E9", linewidth=1.8, label="T° Ambiante (°C)")
        ax2.plot(x, t_cell, marker="^", markersize=4, color="#EF4444", linewidth=1.8, label="T° Cellule (°C)")
        ax2_pr = ax2.twinx()
        ax2_pr.plot(x, pr_m, linestyle="--", marker="d", markersize=3.5, color="#10B981", linewidth=1.8, label="PR (%)")
        ax2_pr.tick_params(colors="#10B981")
        ax2_pr.yaxis.label.set_color("#10B981")
        ax2.set_xticks(x)
        ax2.set_xticklabels(mois, fontsize=8)
        ax2.set_ylabel("Température (°C)", fontsize=9)
        ax2_pr.set_ylabel("Performance Ratio (%)", fontsize=9)
        ax2.set_title("Températures & Performance Ratio", fontsize=10, fontweight="bold")
        l1, lb1 = ax2.get_legend_handles_labels()
        l2, lb2 = ax2_pr.get_legend_handles_labels()
        ax2.legend(l1 + l2, lb1 + lb2, fontsize=7.5, loc="best")
        ax2.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

    elif vue == "Scénarios kWc & Inclinaisons":
        for sc in prod.get("comparaison_scenarios", []):
            ax1.plot(x, sc["prod_mensuelle_kwh"], marker="o", markersize=3, linewidth=1.8, label=sc["scenario"])
        ax1.plot(x, prod.get("conso_mensuelle_kwh", [0] * 12), linestyle="--", marker="s", markersize=3, color="#EF4444", linewidth=1.8, label="Consommation (kWh)")
        ax1.set_xticks(x)
        ax1.set_xticklabels(mois, fontsize=8)
        ax1.set_ylabel("Énergie (kWh)", fontsize=9)
        ax1.set_title("Comparaison Scénarios PV (Mensuel)", fontsize=10, fontweight="bold")
        ax1.legend(fontsize=7.5)
        ax1.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

        for inc in prod.get("comparaison_inclinaisons", []):
            ax2.plot(x, inc["prod_mensuelle_kwh"], marker="^", markersize=4, linewidth=1.8, label=inc["label"])
        ax2.set_xticks(x)
        ax2.set_xticklabels(mois, fontsize=8)
        ax2.set_ylabel("Production PV (kWh)", fontsize=9)
        ax2.set_title("Impact de l'Inclinaison des Modules", fontsize=10, fontweight="bold")
        ax2.legend(fontsize=8)
        ax2.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

    elif vue == "Profil 24h (PV, Conso & Batterie)":
        heures = prod.get("heures_24h", list(range(24)))
        ax1.plot(heures, prod.get("courbe_pv_24h", [0] * 24), color="#3B82F6", linewidth=2.2, label="Production PV (kW)")
        ax1.plot(heures, prod.get("courbe_conso_24h", [0] * 24), color="#F59E0B", linewidth=2.2, label="Consommation (kW)")
        ax1.set_xlabel("Heure de la journée (h)", fontsize=9)
        ax1.set_ylabel("Puissance (kW)", fontsize=9)
        ax1.set_title("Profil Journalier Moyen : PV vs Consommation", fontsize=10, fontweight="bold")
        ax1.legend(fontsize=8)
        ax1.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

        soc_24h = prod.get("courbe_batterie_24h", [75.0] * 24)
        ax2.plot(heures, soc_24h, marker="o", markersize=3, color="#10B981", linewidth=2.2, label="État de charge Batterie SoC (%)")
        ax2.fill_between(heures, soc_24h, 20, color="#10B981", alpha=0.16)
        ax2.axhline(20, color="#EF4444", linestyle="--", linewidth=1.2, label="Seuil min SoC (20%)")
        ax2.set_xlabel("Heure de la journée (h)", fontsize=9)
        ax2.set_ylabel("SoC (%)", fontsize=9)
        ax2.set_ylim(0, 105)
        ax2.set_title("Dynamique Journalière Batterie (SoC)", fontsize=10, fontweight="bold")
        ax2.legend(fontsize=8)
        ax2.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

    elif vue == "Surplus, Déficit & Répartition CAPEX":
        surplus_m = prod.get("surplus_mensuel_kwh", [0.0] * 12)
        deficit_m = prod.get("deficit_mensuel_kwh", [0.0] * 12)
        ax1.bar([i - 0.18 for i in x], surplus_m, width=0.36, color="#10B981", label="Surplus PV (kWh)")
        ax1.bar([i + 0.18 for i in x], deficit_m, width=0.36, color="#EF4444", label="Déficit / Appoint (kWh)")
        ax1.set_xticks(x)
        ax1.set_xticklabels(mois, fontsize=8)
        ax1.set_ylabel("Énergie (kWh)", fontsize=9)
        ax1.set_title("Bilan Mensuel Surplus vs Déficit", fontsize=10, fontweight="bold")
        ax1.legend(fontsize=8)
        ax1.grid(axis="y", linestyle="--", alpha=0.45, color=pal["grid_col"])

        postes = ["Panneaux", "Onduleur", "Batteries", "BOS / Inst."]
        montants = [
            eco.get("cout_pv", 0.0),
            eco.get("cout_onduleur", 0.0),
            eco.get("cout_batteries", 0.0),
            eco.get("cout_annexes", eco.get("cout_divers", 0.0)),
        ]
        couleurs = ["#2563EB", "#0EA5E9", "#10B981", "#F59E0B"]
        x_capex = list(range(len(postes)))
        bars = ax2.bar(x_capex, montants, color=couleurs, width=0.48)
        ax2.set_xticks(x_capex)
        ax2.set_xticklabels(postes, fontsize=8.5)
        max_m = max(montants) if montants else 0.0
        if max_m > 0:
            ax2.set_ylim(0, max_m * 1.18)
            for bar, val in zip(bars, montants):
                ax2.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    val + max_m * 0.025,
                    f"{val:,.0f}",
                    ha="center",
                    va="bottom",
                    fontsize=7.5,
                    fontweight="bold",
                    color=pal["txt_main"],
                )
        ax2.set_ylabel(f"Coût ({dev})", fontsize=9)
        ax2.set_title("Répartition de l'Investissement (CAPEX)", fontsize=10, fontweight="bold")
        ax2.grid(axis="y", linestyle="--", alpha=0.45, color=pal["grid_col"])

    elif vue == "Coûts Cumulés & Comparatif":
        c_sans = eco.get("cout_sans_pv_cumule") or eco.get("economies_cumulees") or [0.0] * 26
        c_avec = eco.get("cout_avec_pv_cumule") or [0.0] * len(c_sans)
        annees_sans = list(range(len(c_sans)))
        annees_avec = list(range(len(c_avec)))

        if len(c_sans) > 0:
            ax1.plot(annees_sans, c_sans, color="#EF4444", linewidth=2, linestyle="--", label="Coût cumulé Sans PV")
        if len(c_avec) > 0:
            ax1.plot(annees_avec, c_avec, color="#3B82F6", linewidth=2.2, label="Coût cumulé Avec PV (CAPEX+OPEX)")
        ax1.set_xlabel("Années", fontsize=9)
        ax1.set_ylabel(f"Coût cumulé ({dev})", fontsize=9)
        ax1.set_title("Comparatif Facture Énergie : Sans PV vs Avec PV", fontsize=10, fontweight="bold")
        ax1.legend(fontsize=8)
        ax1.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

        comp_fin = eco.get("comparaison_financiere", {})
        for cle, lib, col in [("bas", "PV -25%", "#94A3B8"), ("base", "PV Projet", "#10B981"), ("haut", "PV +25%", "#3B82F6")]:
            if cle in comp_fin and comp_fin[cle].get("flux_cumules"):
                fc = comp_fin[cle]["flux_cumules"]
                ax2.plot(range(len(fc)), fc, linewidth=2, color=col, label=lib)
        ax2.axhline(0, color=pal["txt_muted"], linewidth=1, linestyle=":")
        ax2.set_xlabel("Années", fontsize=9)
        ax2.set_ylabel(f"Cash-flow cumulé ({dev})", fontsize=9)
        ax2.set_title("Cash-Flow Cumulé : Comparaison 3 Tailles PV", fontsize=10, fontweight="bold")
        ax2.legend(fontsize=8)
        ax2.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

    else:
        ax1.bar([i - 0.18 for i in x], prod.get("prod_mensuelle_kwh", [0] * 12), width=0.36, label="Production PV (kWh)", color="#2563EB")
        ax1.bar([i + 0.18 for i in x], prod.get("conso_mensuelle_kwh", [0] * 12), width=0.36, label="Consommation (kWh)", color="#F59E0B")
        ax1.plot(x, prod.get("autocons_mensuelle_kwh", [0] * 12), color="#10B981", marker="o", markersize=3, linewidth=2, label="Autoconsommation (kWh)")
        ax1.set_xticks(x)
        ax1.set_xticklabels(mois, fontsize=8)
        ax1.set_ylabel("Énergie (kWh)", fontsize=9)
        ax1.set_title(f"Bilan Énergétique Mensuel — {proj.meteo.ville}", fontsize=10, fontweight="bold")
        ax1.legend(fontsize=7.5)
        ax1.grid(axis="y", linestyle="--", alpha=0.45, color=pal["grid_col"])

        flux = eco.get("flux_cumules") or [0.0] * 26
        annees = list(range(len(flux)))
        c_ref = eco.get("cout_sans_pv_cumule") or [0.0] * len(annees)
        if len(c_ref) != len(annees):
            c_ref = [0.0] * len(annees)
        ax2.axhline(0, color=pal["txt_muted"], linewidth=1, linestyle="--")
        ax2.plot(annees, flux, marker="o", markersize=3, color="#10B981", linewidth=2.2, label="Cash-flow cumulé")
        ax2.plot(annees, c_ref, linestyle=":", color="#EF4444", linewidth=1.6, label="Économies cumulées vs réseau")
        ax2.fill_between(annees, flux, 0, where=[f >= 0 for f in flux], color="#10B981", alpha=0.15)
        ax2.fill_between(annees, flux, 0, where=[f < 0 for f in flux], color="#EF4444", alpha=0.15)
        ax2.set_xlabel("Années d'exploitation", fontsize=9)
        ax2.set_ylabel(f"Montant ({dev})", fontsize=9)
        ax2.set_title("Rentabilité & Comparaison Réseau (25 ans)", fontsize=10, fontweight="bold")
        ax2.legend(fontsize=7.5)
        ax2.grid(True, linestyle="--", alpha=0.45, color=pal["grid_col"])

    return fig


def _toutes_courbes_zip_bytes(proj: ProjetPV, pal: dict, vues: list[str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx_v, nom_v in enumerate(vues, start=1):
            fig_v = _construire_figure_vue(proj, pal, nom_v)
            slug = nom_v.lower().replace(" ", "_").replace("&", "et").replace(",", "")
            zf.writestr(
                f"courbes/{idx_v:02d}_{slug}.png",
                _fig_to_bytes(fig_v, fmt="png", facecolor=pal["plot_bg"], dpi=180),
            )
            zf.writestr(
                f"courbes/{idx_v:02d}_{slug}.svg",
                _fig_to_bytes(fig_v, fmt="svg", facecolor=pal["plot_bg"]),
            )
        fig_arch = _construire_figure_architecture(proj, pal)
        zf.writestr(
            "architecture/schema_architecture.png",
            _fig_to_bytes(fig_arch, fmt="png", facecolor=pal["plot_bg"], dpi=180),
        )
        zf.writestr(
            "architecture/schema_architecture.svg",
            _fig_to_bytes(fig_arch, fmt="svg", facecolor=pal["plot_bg"]),
        )
    buf.seek(0)
    return buf.getvalue()


def _projet_complet_zip_bytes(proj: ProjetPV, pal: dict, vues: list[str], pdf_path: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("projet.json", _projet_vers_json_bytes(proj))
        zf.writestr("resume_technique_economique.txt", _generer_resume_projet(proj).encode("utf-8"))

        if getattr(proj, "equipements", None):
            rows_eq = []
            for idx, eq in enumerate(proj.equipements, start=1):
                p_tot = float(eq["puissance_w"]) * int(eq["quantite"])
                e_jour = p_tot * float(eq["heures_jour"])
                rows_eq.append(
                    {
                        "Ligne": idx,
                        "Équipement": eq["nom"],
                        "Puissance Unitaire (W)": round(float(eq["puissance_w"]), 0),
                        "Qté": int(eq["quantite"]),
                        "Heures/j": round(float(eq["heures_jour"]), 1),
                        "Coeff. Dém.": round(float(eq.get("facteur_demarrage", 1.0)), 1),
                        "Puissance Totale (W)": round(p_tot, 0),
                        "Énergie (Wh/j)": round(e_jour, 0),
                    }
                )
            zf.writestr("tableaux/consommation.csv", _rows_to_csv_bytes(rows_eq))

        cables_res = proj.resultats.get("cables") if proj.resultats else None
        rows_cables = _formater_tableau_cables(cables_res)
        if rows_cables:
            zf.writestr("tableaux/cables_chutes_tension.csv", _rows_to_csv_bytes(rows_cables))

        prod = proj.resultats.get("production", {}) if proj.resultats else {}
        eco = proj.resultats.get("economie", {}) if proj.resultats else {}
        scenarios = prod.get("comparaison_scenarios", [])
        comp_fin = eco.get("comparaison_financiere", {})
        cles_fin = ["bas", "base", "haut"]
        comp_rows = []
        for idx_s, sc in enumerate(scenarios):
            cle = cles_fin[idx_s] if idx_s < len(cles_fin) else "base"
            finfo = comp_fin.get(cle, {})
            comp_rows.append(
                {
                    "Scénario": sc["scenario"],
                    "Puissance (kWc)": f"{sc['kwc']:.2f}",
                    "Prod. (kWh/an)": f"{sc['prod_kwh_an']:,.0f}",
                    "Couverture (%)": f"{sc['couverture_pct']:.1f} %",
                    "Surplus (kWh/an)": f"{sc['surplus_kwh_an']:,.0f}",
                    "CAPEX": f"{finfo.get('capex', eco.get('capex_total', 0)):,.0f} {proj.devise}",
                    "ROI (ans)": f"{finfo.get('roi', eco.get('roi_annees', '—'))}",
                    "VAN 25 ans": f"{finfo.get('van', eco.get('van_25_ans', 0)):,.0f} {proj.devise}",
                }
            )
        if comp_rows:
            zf.writestr("tableaux/scenarios.csv", _rows_to_csv_bytes(comp_rows))

        for idx_v, nom_v in enumerate(vues, start=1):
            fig_v = _construire_figure_vue(proj, pal, nom_v)
            slug = nom_v.lower().replace(" ", "_").replace("&", "et").replace(",", "")
            zf.writestr(
                f"courbes/{idx_v:02d}_{slug}.png",
                _fig_to_bytes(fig_v, fmt="png", facecolor=pal["plot_bg"], dpi=180),
            )
            zf.writestr(
                f"courbes/{idx_v:02d}_{slug}.svg",
                _fig_to_bytes(fig_v, fmt="svg", facecolor=pal["plot_bg"]),
            )

        fig_arch = _construire_figure_architecture(proj, pal)
        zf.writestr(
            "architecture/schema_architecture.png",
            _fig_to_bytes(fig_arch, fmt="png", facecolor=pal["plot_bg"], dpi=180),
        )
        zf.writestr(
            "architecture/schema_architecture.svg",
            _fig_to_bytes(fig_arch, fmt="svg", facecolor=pal["plot_bg"]),
        )

        if pdf_path and os.path.exists(pdf_path):
            with open(pdf_path, "rb") as f_pdf:
                zf.writestr(os.path.basename(pdf_path), f_pdf.read())

    buf.seek(0)
    return buf.getvalue()


def _formater_tableau_cables(res_cables) -> list[dict]:
    if not isinstance(res_cables, dict):
        return []
    raw_items = res_cables.get("liaisons") or res_cables.get("cables") or res_cables.get("resultats")
    if isinstance(raw_items, list) and raw_items:
        formatted = []
        for idx, item in enumerate(raw_items, start=1):
            if isinstance(item, dict):
                formatted.append(
                    {
                        "#": item.get("id", item.get("ligne", idx)),
                        "Liaison": item.get("liaison") or item.get("nom") or item.get("circuit") or f"Liaison {idx}",
                        "Type": item.get("type") or item.get("courant_type") or "DC/AC",
                        "Longueur (m)": item.get("longueur_m", item.get("longueur", "—")),
                        "Courant (A)": item.get("courant_a", item.get("courant", "—")),
                        "Section (mm²)": item.get("section_mm2", item.get("section", "—")),
                        "Chute dU (V)": item.get("chute_tension_v", item.get("du_v", "—")),
                        "Chute dU (%)": item.get("chute_tension_pct", item.get("du_pct", "—")),
                        "Statut": item.get("statut") or item.get("conformite") or "OK",
                    }
                )
        if formatted:
            return formatted

    lignes_synthese = []
    for cle, val in res_cables.items():
        if isinstance(val, (str, int, float)):
            lignes_synthese.append({"Paramètre": str(cle), "Valeur": val})
        elif isinstance(val, dict):
            for sub_k, sub_v in val.items():
                if not isinstance(sub_v, (list, dict)):
                    lignes_synthese.append({"Paramètre": f"{cle} — {sub_k}", "Valeur": sub_v})
    return lignes_synthese


def _generer_resume_projet(proj: ProjetPV) -> str:
    prod = proj.resultats.get("production", {}) if proj.resultats else {}
    eco = proj.resultats.get("economie", {}) if proj.resultats else {}
    dev = proj.devise
    horodatage = datetime.now().strftime("%Y-%m-%d %H:%M")
    return (
        f"=== SYNTHÈSE PROJET — {proj.nom_projet} ===\n"
        f"Édition : {horodatage} | Client : {proj.client}\n"
        f"Architecture : {proj.type_installation}\n"
        f"Site : {proj.meteo.ville} ({proj.meteo.pays}) | Lat {proj.meteo.latitude}, Lon {proj.meteo.longitude}\n"
        f"Consommation journalière : {proj.consommation_journaliere_kwh:.2f} kWh/j\n"
        f"Champ PV : {proj.panneau.puissance_totale_kwc:.2f} kWc ({proj.panneau.quantite} modules {proj.panneau.marque} {proj.panneau.modele})\n"
        f"Onduleur : {proj.onduleur.marque} {proj.onduleur.modele} ({proj.onduleur.puissance_nominale_w:.0f} W × {proj.onduleur.quantite})\n"
        f"Batterie : {proj.batterie.quantite} × {proj.batterie.modele} ({proj.batterie.capacite_totale_kwh:.2f} kWh brut)\n"
        f"Production annuelle : {prod.get('prod_annuelle_kwh', 0):,.0f} kWh/an\n"
        f"Taux couverture : {prod.get('taux_couverture_pct', 0)}% | Autoconsommation : {prod.get('taux_autoconsommation_pct', 0)}%\n"
        f"CAPEX : {eco.get('capex_total', 0):,.0f} {dev} | ROI : {eco.get('roi_annees', '—')} ans | "
        f"VAN 25 ans : {eco.get('van_25_ans', 0):,.0f} {dev} | LCOE : {eco.get('lcoe', 0):.3f} {dev}/kWh\n"
        f"CO2 évité : {eco.get('co2_evite_tonnes_an', 0)} t/an ({eco.get('co2_evite_25_ans', 0)} t/25 ans)\n"
    )


def _identifiant_contact_valide(val: str) -> bool:
    v = val.strip()
    email_ok = bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v))
    digits = re.sub(r"[\s\-\.\(\)]", "", v)
    phone_ok = bool(re.match(r"^\+?\d{8,15}$", digits))
    return email_ok or phone_ok


ONGLETS = [
    "Accueil",
    "Projet & Météo",
    "Consommation",
    "Champ PV",
    "Onduleur",
    "Régulateur",
    "Batterie",
    "Câblage DC/AC",
    "Résultats & PDF",
]


def _init_state():
    if "etat_session" not in st.session_state:
        st.session_state.etat_session = charger_etat_session()
    if "projet" not in st.session_state:
        proj = ProjetPV()
        _appliquer_equipements_par_defaut(proj)
        user = st.session_state.etat_session.get("utilisateur_connecte")
        if user and proj.client == "Client Standard":
            proj.client = user.get("nom_complet") or user.get("identifiant") or proj.client
        st.session_state.projet = proj
    if "onglet_actif" not in st.session_state:
        st.session_state.onglet_actif = "Accueil"
    if "modal_actif" not in st.session_state:
        st.session_state.modal_actif = None
    if "auth_msg" not in st.session_state:
        st.session_state.auth_msg = None
    if "toast_msg" not in st.session_state:
        st.session_state.toast_msg = None
    if "vue_resultats" not in st.session_state:
        st.session_state.vue_resultats = VUES_RESULTATS[0]


_init_state()
etat_session = st.session_state.etat_session
projet: ProjetPV = st.session_state.projet
prefs = etat_session.get("preferences", {})
pal = _palette(prefs.get("theme", "Bleu Acier"))
_injecter_css(pal)


def _aller_onglet(nom_onglet: str):
    if nom_onglet in ONGLETS:
        st.session_state.onglet_actif = nom_onglet


def _est_connecte() -> bool:
    return bool(etat_session.get("utilisateur_connecte"))


def _exiger_connexion(motif: str = "ouvrir un projet enregistré.") -> bool:
    if _est_connecte():
        return True
    st.session_state.auth_msg = ("warning", f"Identification requise pour {motif}")
    st.session_state.modal_actif = "connexion"
    return False


def _reinitialiser_projet(charger_defauts_conso: bool = True):
    nouveau = ProjetPV()
    if charger_defauts_conso:
        _appliquer_equipements_par_defaut(nouveau)
    u = etat_session.get("utilisateur_connecte")
    if u and nouveau.client == "Client Standard":
        nouveau.client = u.get("nom_complet") or u.get("identifiant") or nouveau.client
    st.session_state.projet = nouveau
    st.session_state.toast_msg = ("success", "Projet réinitialisé.")
    _aller_onglet("Projet & Météo")


def _executer_simulation():
    with st.spinner("Simulation énergétique, financière et câblage en cours..."):
        res_prod = simuler_production_annuelle(projet)
        res_eco = analyser_rentabilite(projet, res_prod["prod_annuelle_kwh"])
        res_cables = calculer_cables_et_chutes_tension(projet)
        projet.resultats = {
            "production": res_prod,
            "economie": res_eco,
            "cables": res_cables,
        }
        if prefs.get("auto_sauvegarde"):
            try:
                sauvegarder_projet(projet)
            except Exception:
                pass
    _aller_onglet("Résultats & PDF")


def _charger_fichier_projet(filepath: str):
    try:
        charge = charger_projet(filepath)
        st.session_state.projet = charge
        st.session_state.toast_msg = ("success", f"Projet chargé : {os.path.basename(filepath)}")
        _aller_onglet("Projet & Météo")
        st.rerun()
    except Exception as exc:
        st.session_state.toast_msg = ("error", f"Impossible d'ouvrir le projet : {exc}")


def _projet_vers_json_bytes(proj: ProjetPV) -> bytes:
    if hasattr(proj, "to_dict") and callable(proj.to_dict):
        payload = proj.to_dict()
    else:
        payload = {
            "nom_projet": proj.nom_projet,
            "client": proj.client,
            "type_installation": proj.type_installation,
            "devise": proj.devise,
            "tarif_kwh": proj.tarif_kwh,
            "pr_estime": proj.pr_estime,
            "cout_installation_divers": proj.cout_installation_divers,
            "equipements": proj.equipements,
            "resultats": proj.resultats,
        }
    return json.dumps(payload, indent=2, ensure_ascii=False, default=str).encode("utf-8")


def _generer_pdf_complet(proj: ProjetPV, pal_courante: dict, fig_courante: Figure, fig_arch_courante: Figure) -> str:
    if not proj.resultats:
        _executer_simulation()

    tmp_files: list[str] = []
    try:
        tmp_chart = os.path.join(tempfile.gettempdir(), f"pvsizer_chart_{uuid.uuid4().hex[:8]}.png")
        fig_courante.savefig(tmp_chart, dpi=160, facecolor=pal_courante["plot_bg"], bbox_inches="tight")
        tmp_files.append(tmp_chart)

        tmp_arch = os.path.join(tempfile.gettempdir(), f"pvsizer_arch_{uuid.uuid4().hex[:8]}.png")
        fig_arch_courante.savefig(tmp_arch, dpi=160, facecolor=pal_courante["plot_bg"], bbox_inches="tight")
        tmp_files.append(tmp_arch)

        charts_all: dict[str, str] = {}
        for idx_v, nom_v in enumerate(VUES_RESULTATS, start=1):
            f_v = _construire_figure_vue(proj, pal_courante, nom_v)
            slug = nom_v.lower().replace(" ", "_").replace("&", "et").replace(",", "")
            p_v = os.path.join(tempfile.gettempdir(), f"pvsizer_v{idx_v}_{slug[:18]}_{uuid.uuid4().hex[:6]}.png")
            f_v.savefig(p_v, dpi=160, facecolor=pal_courante["plot_bg"], bbox_inches="tight")
            tmp_files.append(p_v)
            charts_all[nom_v] = p_v

        try:
            pdf_file = generer_rapport_pdf(
                proj,
                chart_path=tmp_chart,
                arch_path=tmp_arch,
                charts_paths=charts_all,
            )
        except TypeError:
            try:
                pdf_file = generer_rapport_pdf(proj, chart_path=tmp_chart, arch_path=tmp_arch)
            except TypeError:
                pdf_file = generer_rapport_pdf(proj, chart_path=tmp_chart)
        return pdf_file
    finally:
        for chemin_tmp in tmp_files:
            if os.path.exists(chemin_tmp):
                try:
                    os.remove(chemin_tmp)
                except OSError:
                    pass


# ----------------------------------------------------------------------
# Barre de menus & Topbar (Fichier / Simulation / Compte / Aide)
# ----------------------------------------------------------------------
col_menu, col_top_user, col_b1, col_b2, col_b3 = st.columns([4.2, 2.2, 1.4, 1.2, 1.2])

with col_menu:
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        with st.popover("Fichier", use_container_width=True):
            if st.button("Nouveau Projet", key="m_new", use_container_width=True):
                _reinitialiser_projet(charger_defauts_conso=True)
                st.rerun()
            if st.button("Réinitialiser", key="m_reset", use_container_width=True):
                _reinitialiser_projet(charger_defauts_conso=True)
                st.rerun()
            if st.button("Sauvegarder (.json)", key="m_save", use_container_width=True):
                chemin = sauvegarder_projet(projet)
                st.session_state.toast_msg = ("success", f"Projet enregistré : {chemin}")
                st.rerun()
            st.download_button(
                "Télécharger (.json)",
                data=_projet_vers_json_bytes(projet),
                file_name=f"{projet.nom_projet.replace(' ', '_')}.json",
                mime="application/json",
                key="m_dl_json",
                use_container_width=True,
            )
            st.download_button(
                "Enregistrer Tout (.zip)",
                data=_projet_complet_zip_bytes(
                    projet,
                    pal,
                    VUES_RESULTATS,
                    pdf_path=st.session_state.get("dernier_pdf_path"),
                ),
                file_name=f"{projet.nom_projet.replace(' ', '_')}_projet_complet.zip",
                mime="application/zip",
                key="m_dl_zip_all",
                use_container_width=True,
            )
            if st.button("Paramètres", key="m_param", use_container_width=True):
                st.session_state.modal_actif = "parametres"
                st.rerun()
    with m2:
        with st.popover("Simulation", use_container_width=True):
            if st.button("Lancer Simulation Complète", key="m_sim", use_container_width=True):
                _executer_simulation()
                st.rerun()
            if st.button("Aller aux Résultats & PDF", key="m_res", use_container_width=True):
                _aller_onglet("Résultats & PDF")
                st.rerun()
    with m3:
        with st.popover("Compte", use_container_width=True):
            if st.button("Se connecter / Compte", key="m_acc", use_container_width=True):
                st.session_state.modal_actif = "connexion"
                st.rerun()
            if _est_connecte() and st.button("Se déconnecter", key="m_dec", use_container_width=True):
                deconnecter_utilisateur(etat_session)
                st.rerun()
    with m4:
        with st.popover("Aide", use_container_width=True):
            if st.button("À propos de PVSizer PRO", key="m_about", use_container_width=True):
                st.session_state.modal_actif = "a_propos"
                st.rerun()
            st.caption("Web : `streamlit run app_web.py`")
            st.caption("Bureau : `python main.py`")

utilisateur = etat_session.get("utilisateur_connecte")
nom_affiche = (
    utilisateur.get("nom_complet") or utilisateur.get("identifiant") or "Utilisateur"
    if utilisateur
    else None
)

with col_top_user:
    if nom_affiche:
        st.markdown(f"**Connecté : {nom_affiche}**")
    else:
        st.markdown("*Invité (Non connecté)*")

with col_b1:
    lbl_c = "Compte / Déconnexion" if nom_affiche else "Se connecter"
    if st.button(lbl_c, key="top_btn_conn", use_container_width=True):
        st.session_state.modal_actif = "connexion"
        st.rerun()

with col_b2:
    if st.button("Paramètres", key="top_btn_param", use_container_width=True):
        st.session_state.modal_actif = "parametres"
        st.rerun()

with col_b3:
    if st.button("À propos", key="top_btn_about", use_container_width=True):
        st.session_state.modal_actif = "a_propos"
        st.rerun()


# ----------------------------------------------------------------------
# Modales : Connexion, Paramètres, À propos
# ----------------------------------------------------------------------
if st.session_state.modal_actif == "connexion":
    with st.container(border=True):
        st.markdown("### Authentification & Profil Utilisateur")
        st.caption("Email ou numéro de téléphone requis, ainsi que tous les champs obligatoires (*).")
        if st.session_state.auth_msg:
            niveau, texte = st.session_state.auth_msg
            getattr(st, niveau)(texte)

        if nom_affiche:
            st.success(f"Session active : **{nom_affiche}**")
            if st.button("Se déconnecter de la session"):
                deconnecter_utilisateur(etat_session)
                st.session_state.auth_msg = None
                st.session_state.modal_actif = None
                st.rerun()

        with st.form("form_connexion_pvsizer"):
            c_id, c_mdp = st.columns(2)
            with c_id:
                identifiant = st.text_input(
                    "Email ou numéro de téléphone *",
                    value="",
                    placeholder="Ex. nom@domaine.com ou +224620000000",
                )
            with c_mdp:
                mot_de_passe = st.text_input(
                    "Mot de passe *",
                    type="password",
                    value="",
                )
            c_nom, c_org = st.columns(2)
            with c_nom:
                nom_complet = st.text_input(
                    "Nom complet *",
                    value="",
                    placeholder="Ex. Moussa",
                )
            with c_org:
                organisation = st.text_input(
                    "Organisation *",
                    value="",
                    placeholder="Ex. IST-Mamou / Bureau PV",
                )

            b_sub, b_can = st.columns([1.4, 5])
            with b_sub:
                valider_conn = st.form_submit_button("Valider la connexion")
            with b_can:
                fermer_conn = st.form_submit_button("Fermer")

            if valider_conn:
                if not all([
                    identifiant.strip(),
                    mot_de_passe.strip(),
                    nom_complet.strip(),
                    organisation.strip(),
                ]):
                    st.session_state.auth_msg = ("error", "Tous les champs marqués (*) sont obligatoires.")
                    st.rerun()
                elif not _identifiant_contact_valide(identifiant):
                    st.session_state.auth_msg = (
                        "error",
                        "L'identifiant doit être une adresse email valide ou un numéro de téléphone valide.",
                    )
                    st.rerun()
                else:
                    ok, msg = connecter_utilisateur(
                        etat_session,
                        identifiant=identifiant.strip(),
                        mot_de_passe=mot_de_passe,
                        nom_complet=nom_complet.strip(),
                        organisation=organisation.strip(),
                    )
                    if ok:
                        projet.client = nom_complet.strip()
                        st.session_state.auth_msg = None
                        st.session_state.modal_actif = None
                        st.session_state.toast_msg = ("success", msg)
                        st.rerun()
                    else:
                        st.session_state.auth_msg = ("error", msg)
                        st.rerun()
            if fermer_conn:
                st.session_state.auth_msg = None
                st.session_state.modal_actif = None
                st.rerun()

elif st.session_state.modal_actif == "parametres":
    with st.container(border=True):
        st.markdown("### Paramètres Généraux & Économiques ")
        with st.form("form_parametres_pvsizer"):
            p1, p2, p3 = st.columns(3)
            with p1:
                theme_actuel = prefs.get("theme", "Bleu Acier")
                th_sel = st.selectbox(
                    "Thème d'interface",
                    THEMES_DISPONIBLES,
                    index=THEMES_DISPONIBLES.index(theme_actuel) if theme_actuel in THEMES_DISPONIBLES else 1,
                )
                langues = ["Français", "English"]
                lg_sel = st.selectbox(
                    "Langue",
                    langues,
                    index=langues.index(prefs.get("langue", "Français")) if prefs.get("langue", "Français") in langues else 0,
                )
            with p2:
                unites = ["Métrique (SI)", "Impérial"]
                un_sel = st.selectbox(
                    "Système d'unités",
                    unites,
                    index=unites.index(prefs.get("unite_systeme", "Métrique (SI)")) if prefs.get("unite_systeme", "Métrique (SI)") in unites else 0,
                )
                auto_save = st.checkbox(
                    "Sauvegarde automatique après simulation",
                    value=bool(prefs.get("auto_sauvegarde", False)),
                )
            with p3:
                devises = list(TARIFS_DEVISE_DEFAUT.keys())
                if projet.devise not in devises:
                    devises.append(projet.devise)
                dev_sel = st.selectbox("Devise du projet", devises, index=devises.index(projet.devise))
                tarif_sel = st.number_input("Tarif kWh réseau", min_value=0.0, value=float(projet.tarif_kwh), step=0.01)
                pr_sel = st.number_input(
                    "Performance Ratio (PR) estimé",
                    min_value=0.40,
                    max_value=0.98,
                    value=float(projet.pr_estime),
                    step=0.01,
                )

            s_ok, s_cl = st.columns([1.5, 5])
            with s_ok:
                enreg_p = st.form_submit_button("Enregistrer les paramètres")
            with s_cl:
                ferm_p = st.form_submit_button("Annuler")

            if enreg_p:
                mettre_a_jour_preferences(
                    etat_session,
                    {
                        "theme": th_sel,
                        "langue": lg_sel,
                        "unite_systeme": un_sel,
                        "auto_sauvegarde": auto_save,
                    },
                )
                projet.devise = dev_sel
                projet.tarif_kwh = tarif_sel
                projet.pr_estime = pr_sel
                st.session_state.modal_actif = None
                st.session_state.toast_msg = ("success", f"Thème '{th_sel}' et paramètres mis à jour.")
                st.rerun()
            if ferm_p:
                st.session_state.modal_actif = None
                st.rerun()

elif st.session_state.modal_actif == "a_propos":
    with st.container(border=True):
        st.markdown(f"### {APP_TITLE}")
        st.caption(f"Version : {APP_VERSION} | Modélisation hybride & dimensionnement PV (référence HOMER)")
        ong_sys, ong_mod = st.tabs(["Système & Répertoires", "Modules & Méthodologie"])
        with ong_sys:
            st.markdown(
                f"""
- **Durée de vie d'étude** : 25 ans | **Taux d'actualisation** : 5.0%
- **Maintenance annuelle par défaut** : 1.5% | **Pertes câbles** : 3.0% | **PR par défaut** : {PR_DEFAULT}
- **Répertoire racine** : `PVSizer/` (`{ROOT_DIR}`)
- **Bases de données** : `data/` (`{DATA_DIR}`)
- **Projets enregistrés** : `projects/` (`{PROJECTS_DIR}`)
- **Rapports générés** : `reports/` (`{REPORTS_DIR}`)
- **Démarrage Web local** : `streamlit run app_web.py` | **Bureau** : `python main.py`
                """
            )
        with ong_mod:
            st.markdown(
                """
- **Météorologie & Transposition** : Base Excel locale (`irradiations.xlsx`), géocodage & archives Open-Meteo, transposition GHI -> POA.
- **Dimensionnement** : Bilan énergétique journalier & puissances de pointe, champ PV (série/parallèle), onduleur (Voc à Tmin, MPPT, ratio DC/AC), régulateur MPPT/PWM et parc batterie (autonomie & DoD).
- **Câblage, Simulation & PDF** : Sections de câbles DC/AC & chutes de tension, bilan mensuel, profil 24h, scénarios kWc & inclinaisons, CAPEX/OPEX, ROI, VAN, TRI, LCOE, bilan CO2 et export PDF.
                """
            )
        if st.button("Fermer À propos"):
            st.session_state.modal_actif = None
            st.rerun()

if st.session_state.toast_msg:
    niv, msg = st.session_state.toast_msg
    getattr(st, niv)(msg)
    st.session_state.toast_msg = None


# ----------------------------------------------------------------------
# Barre d'onglets principale (Notebook) + Fil d'avancement
# ----------------------------------------------------------------------
onglet_courant = st.radio(
    "Navigation principale",
    ONGLETS,
    index=ONGLETS.index(st.session_state.onglet_actif),
    horizontal=True,
    label_visibility="collapsed",
)
st.session_state.onglet_actif = onglet_courant

etapes_etat = [
    ("Météo", bool(projet.meteo.ville)),
    ("Charges", len(projet.equipements) > 0),
    ("Champ PV", projet.panneau.quantite > 0),
    ("Onduleur", projet.onduleur.puissance_nominale_w > 0),
    ("Batterie", projet.batterie.quantite > 0 or "Réseau" in projet.type_installation),
    ("Simulation", bool(projet.resultats)),
]
prog_cols = st.columns(len(etapes_etat))
for idx_p, (lbl_et, ok_et) in enumerate(etapes_etat):
    with prog_cols[idx_p]:
        cls_et = "pvs-step-pill done" if ok_et else "pvs-step-pill"
        icone_et = "✓" if ok_et else "•"
        st.markdown(f'<div class="{cls_et}">{icone_et} {lbl_et}</div>', unsafe_allow_html=True)

st.write("")


# ======================================================================
# ONGLET 1 : ACCUEIL
# ======================================================================
if onglet_courant == "Accueil":
    projets_paths = lister_projets()
    nb_projets = len(projets_paths)

    st.markdown('<div class="pvs-hero">', unsafe_allow_html=True)
    c_logo, c_txt, c_act = st.columns([0.95, 6.25, 2.8])
    with c_logo:
        _render_logo(pal, size_px=72)
    with c_txt:
        st.markdown('<div class="pvs-badge">☀️ Ingénierie Photovoltaïque & Météo</div>', unsafe_allow_html=True)
        st.markdown('<div class="pvs-title">PVSizer PRO — Ingénierie Solaire & Météo</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="pvs-subtitle">Dimensionnement complet : Météorologie (API Open-Meteo & Base Locale), '
            'Transposition POA, Bilan énergétique, Onduleurs MPPT, Stockage & Rentabilité.</div>',
            unsafe_allow_html=True,
        )
    with c_act:
        a1, a2, a3 = st.columns(3)
        with a1:
            if st.button(f"Compte ({nom_affiche or 'Invité'})", key="acc_b_conn", use_container_width=True):
                st.session_state.modal_actif = "connexion"
                st.rerun()
        with a2:
            if st.button("Paramètres", key="acc_b_param", use_container_width=True):
                st.session_state.modal_actif = "parametres"
                st.rerun()
        with a3:
            if st.button("À propos", key="acc_b_about", use_container_width=True):
                st.session_state.modal_actif = "a_propos"
                st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    statut_user = (
        f"Utilisateur connecté : <strong>{nom_affiche}</strong>"
        if nom_affiche
        else "Mode invité (Non connecté — identification requise pour ouvrir un projet)"
    )
    b_left, b_right = st.columns([7.5, 2.5])
    with b_left:
        st.markdown(
            f'<div class="pvs-status-strip">{statut_user} &nbsp;|&nbsp; Thème : <strong>{prefs.get("theme", "Bleu Acier")}</strong> &nbsp;|&nbsp; '
            f'Langue : <strong>{prefs.get("langue", "Français")}</strong> &nbsp;|&nbsp; Unités : <strong>{prefs.get("unite_systeme", "Métrique (SI)")}</strong></div>',
            unsafe_allow_html=True,
        )
    with b_right:
        st.markdown(
            f"<div class='pvs-status-strip' style='text-align:right;'>"
            f"<strong>{nb_projets}</strong> projet{'s' if nb_projets > 1 else ''} disponible{'s' if nb_projets > 1 else ''}</div>",
            unsafe_allow_html=True,
        )

    col_new, col_open = st.columns(2)

    with col_new:
        with st.container(border=True):
            st.markdown("#### ✨ Nouvelle Étude Photovoltaïque")
            st.markdown(
                "Démarrez un nouveau dimensionnement pas à pas :\n"
                "1. Site & Données Météorologiques (GPS / Ville / API)\n"
                "2. Profil de consommation électrique\n"
                "3. Champ PV, Onduleur & Parc Batterie\n"
                "4. Simulation annuelle & Export PDF"
            )
            if st.button("+ Créer un Nouveau Projet", key="btn_creer_projet"):
                _reinitialiser_projet(charger_defauts_conso=True)
                st.rerun()

    with col_open:
        with st.container(border=True):
            st.markdown("#### 📁 Projets Enregistrés")
            noms_projets = [os.path.basename(p) for p in projets_paths]
            if noms_projets:
                selection = st.selectbox(
                    "Projets enregistrés",
                    noms_projets,
                    label_visibility="collapsed",
                    disabled=not _est_connecte(),
                )
            else:
                selection = None
                st.caption("Aucun fichier projet (.json) dans le dossier projects/.")

            r1, r2, r3 = st.columns([2.2, 2.3, 1.4])
            with r1:
                if st.button("Ouvrir Sélectionné", key="btn_ouvrir_sel", use_container_width=True):
                    if _exiger_connexion("ouvrir un projet enregistré.") and selection:
                        _charger_fichier_projet(projets_paths[noms_projets.index(selection)])
                    else:
                        st.rerun()
            with r2:
                if st.button("Importer (.json)", key="btn_parcourir", use_container_width=True):
                    if not _exiger_connexion("importer un fichier projet."):
                        st.rerun()
                    else:
                        st.session_state.afficher_import_json = True
                        st.rerun()
            with r3:
                if st.button("Actualiser", key="btn_actualiser", use_container_width=True):
                    st.rerun()

            if _est_connecte() and st.session_state.get("afficher_import_json", True):
                uploaded = st.file_uploader(
                    "Charger un fichier projet JSON depuis le poste",
                    type=["json"],
                    key="upload_projet_json",
                )
                if uploaded is not None:
                    tmp_path = os.path.join(tempfile.gettempdir(), f"pvs_{uuid.uuid4().hex[:8]}_{uploaded.name}")
                    with open(tmp_path, "wb") as f_tmp:
                        f_tmp.write(uploaded.getbuffer())
                    _charger_fichier_projet(tmp_path)
            elif not _est_connecte():
                st.caption("Connectez-vous pour activer l'ouverture et l'import de fichiers projet (.json).")

    st.write("")
    with st.container(border=True):
        st.markdown("#### 🔧 Pipeline Ingénierie Intégré")
        etapes_pipe = [
            ("1. Projet & Météo", "Base Excel / API Open-Meteo<br>GHI -> POA, T° Min/Max", "Projet & Météo"),
            ("2. Consommation", "Inventaire récepteurs<br>Puissance crête & Wh/j", "Consommation"),
            ("3. Champ PV", "Calcul kWc & Calepinage<br>Correction thermique NOCT", "Champ PV"),
            ("4. Onduleur & Régul.", "Contrôle Voc à Tmin<br>MPPT / PWM & Ratio DC/AC", "Onduleur"),
            ("5. Batterie", "Autonomie & DoD<br>Architecture Série/Parallèle", "Batterie"),
            ("6. Résultats & PDF", "Graphiques 12 mois<br>VAN, ROI, LCOE & Rapport", "Résultats & PDF"),
        ]
        p_cols = st.columns(6)
        for idx, (titre_e, desc_e, ong_cible) in enumerate(etapes_pipe):
            with p_cols[idx]:
                st.markdown(
                    f'<div class="pvs-pipe-card">'
                    f'<div class="pvs-pipe-title">{titre_e}</div>'
                    f'<div class="pvs-pipe-desc">{desc_e}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                if st.button("Ouvrir", key=f"pipe_btn_{idx}", use_container_width=True):
                    _aller_onglet(ong_cible)
                    st.rerun()


# ======================================================================
# ONGLET 2 : PROJET & MÉTÉO
# ======================================================================
elif onglet_courant == "Projet & Météo":
    st.markdown("### Informations Générales & Module Météorologique (GHI / POA)")
    villes_locales = charger_villes_locales()
    noms_villes = [f"{v.get('Ville', '')} ({v.get('Pays', '')})" for v in villes_locales]

    with st.container(border=True):
        st.markdown("#### Informations Générales & Paramètres Économiques")
        g1, g2, g3 = st.columns(3)
        with g1:
            nom_p = st.text_input("Nom du projet", value=projet.nom_projet)
            types_inst = [
                "Hybride (Autoconsommation + Stockage)",
                "Site Autonome (Off-Grid)",
                "Autoconsommation Réseau (Sans Batterie)",
            ]
            type_p = st.selectbox(
                "Architecture système",
                types_inst,
                index=types_inst.index(projet.type_installation) if projet.type_installation in types_inst else 0,
            )
        with g2:
            client_p = st.text_input("Client / Maître d'ouvrage", value=projet.client)
            pr_p = st.number_input("Performance Ratio (PR)", min_value=0.40, max_value=0.98, value=float(projet.pr_estime), step=0.01)
        with g3:
            devs = ["EUR (€)", "USD ($)", "GNF (FG)", "XOF (FCFA)", "MAD (DH)"]
            if projet.devise not in devs:
                devs.append(projet.devise)
            dev_p = st.selectbox("Devise", devs, index=devs.index(projet.devise))
            c_t1, c_t2 = st.columns(2)
            with c_t1:
                tarif_p = st.number_input("Tarif kWh réseau", min_value=0.0, value=float(projet.tarif_kwh), step=0.01)
            with c_t2:
                divers_p = st.number_input("Coûts BOS / Installation", min_value=0.0, value=float(projet.cout_installation_divers), step=50.0)

    with st.container(border=True):
        st.markdown("#### Module Météorologique & Irradiation Solaire (GHI / POA)")
        s1, s2, s3, s4 = st.columns([2.3, 1.3, 2.2, 1.7])
        with s1:
            ville_loc_sel = st.selectbox("Base locale Excel", ["-- Choisir --"] + noms_villes, key="sb_ville_loc")
        with s2:
            st.write("")
            if st.button("Charger Base Locale", key="btn_chg_loc", use_container_width=True) and ville_loc_sel != "-- Choisir --":
                v = villes_locales[noms_villes.index(ville_loc_sel)]
                projet.meteo.ville = str(v["Ville"])
                projet.meteo.pays = str(v["Pays"])
                projet.meteo.latitude = float(v["Latitude"])
                projet.meteo.longitude = float(v["Longitude"])
                projet.meteo.inclinaison_deg = float(v["Inclinaison_Opt_deg"])
                projet.meteo.azimut_deg = float(v["Azimut_Opt_deg"])
                projet.meteo.temp_min_record = float(v["Temp_Min_C"])
                projet.meteo.vitesse_vent_ms = 3.2
                projet.meteo.source = "Base locale Excel (irradiations.xlsx)"
                ghi_v = [float(v[m]) for m in MOIS_NOMS]
                t_m = float(v["Temp_Moy_C"])
                projet.meteo.ghi_mensuel = ghi_v
                projet.meteo.temp_mensuelle = [t_m] * 12
                projet.meteo.poa_mensuel = calculer_poa_mensuel(
                    ghi_v, projet.meteo.latitude, projet.meteo.inclinaison_deg, projet.meteo.azimut_deg, projet.meteo.albedo
                )
                st.rerun()
        with s3:
            rech_ville = st.text_input("Recherche Monde (API Open-Meteo)", placeholder="Ex. Mamou, Conakry, Dakar...", key="txt_rech_ville")
        with s4:
            st.write("")
            if st.button("🌐 Télécharger Météo Réelle", key="btn_api_meteo", use_container_width=True):
                cible_v = rech_ville.strip() or projet.meteo.ville.strip()
                if not cible_v:
                    st.warning("Veuillez saisir le nom d'une ville.")
                else:
                    with st.spinner(f"Récupération des données météo pour {cible_v}..."):
                        ok_g, geo, msg_g = geocoder_ville(cible_v)
                        if not ok_g:
                            st.error(msg_g)
                        else:
                            ok_m, met, msg_m = recuperer_meteo_open_meteo(geo["latitude"], geo["longitude"])
                            if not ok_m:
                                st.error(msg_m)
                            else:
                                projet.meteo.ville = geo["ville"]
                                projet.meteo.pays = geo["pays"]
                                projet.meteo.latitude = float(geo["latitude"])
                                projet.meteo.longitude = float(geo["longitude"])
                                projet.meteo.inclinaison_deg = round(min(45.0, max(10.0, abs(geo["latitude"]) * 0.85)), 1)
                                projet.meteo.azimut_deg = 180.0 if geo["latitude"] >= 0 else 0.0
                                projet.meteo.temp_min_record = float(met["temp_min_record"])
                                projet.meteo.vitesse_vent_ms = float(met.get("vitesse_vent_ms", 3.2))
                                projet.meteo.source = met["source"]
                                projet.meteo.ghi_mensuel = met["ghi_mensuel"]
                                projet.meteo.temp_mensuelle = met["temp_mensuelle"]
                                projet.meteo.poa_mensuel = calculer_poa_mensuel(
                                    met["ghi_mensuel"],
                                    projet.meteo.latitude,
                                    projet.meteo.inclinaison_deg,
                                    projet.meteo.azimut_deg,
                                    projet.meteo.albedo,
                                )
                                st.success(f"Météo importée pour {geo['ville']} ({geo['pays']}).")
                                st.rerun()

        st.caption(f"**Source active :** {projet.meteo.source}")

        g_a, g_b, g_c, g_d = st.columns(4)
        with g_a:
            ville_m = st.text_input("Ville", value=projet.meteo.ville)
            inc_m = st.number_input("Inclinaison (°)", value=float(projet.meteo.inclinaison_deg), step=1.0)
            vent_m = st.number_input("Vent moyen (m/s)", min_value=0.0, value=float(getattr(projet.meteo, "vitesse_vent_ms", 3.2)), step=0.2)
        with g_b:
            pays_m = st.text_input("Pays", value=projet.meteo.pays)
            az_m = st.number_input("Azimut (° 180=Sud)", value=float(projet.meteo.azimut_deg), step=5.0)
        with g_c:
            lat_m = st.number_input("Latitude (°)", value=float(projet.meteo.latitude), format="%.3f", step=0.1)
            alb_m = st.number_input("Albédo sol", min_value=0.0, max_value=1.0, value=float(projet.meteo.albedo), step=0.05)
        with g_d:
            lon_m = st.number_input("Longitude (°)", value=float(projet.meteo.longitude), format="%.3f", step=0.1)
            tmin_m = st.number_input("T° Min Record (°C)", value=float(projet.meteo.temp_min_record), step=0.5)

        st.markdown("**Profils Mensuels (GHI kWh/m²/j, POA Incliné kWh/m²/j, T° Ambiante °C)**")
        ghi_saisis, temp_saisies = [], []
        m_cols = st.columns(12)
        poa_apercu = calculer_poa_mensuel(
            [float(x) for x in projet.meteo.ghi_mensuel], lat_m, inc_m, az_m, alb_m
        )
        for i, m_nom in enumerate(MOIS_NOMS):
            with m_cols[i]:
                st.markdown(f"**{m_nom}**")
                vg = st.number_input(
                    f"GHI {m_nom}",
                    min_value=0.0,
                    max_value=12.0,
                    value=float(projet.meteo.ghi_mensuel[i]),
                    step=0.1,
                    format="%.2f",
                    key=f"ghi_{i}",
                    label_visibility="collapsed",
                )
                vt = st.number_input(
                    f"T° {m_nom}",
                    min_value=-30.0,
                    max_value=60.0,
                    value=float(projet.meteo.temp_mensuelle[i]),
                    step=0.5,
                    format="%.1f",
                    key=f"temp_{i}",
                    label_visibility="collapsed",
                )
                st.caption(f"POA: {poa_apercu[i]:.2f}")
                ghi_saisis.append(vg)
                temp_saisies.append(vt)

        ghi_moy = sum(ghi_saisis) / 12.0
        poa_moy = sum(poa_apercu) / 12.0
        temp_moy = sum(temp_saisies) / 12.0
        m_sum1, m_sum2, m_sum3 = st.columns(3)
        m_sum1.metric("GHI Moyen Annuel", f"{ghi_moy:.2f} kWh/m²/j")
        m_sum2.metric("POA Moyen Incliné", f"{poa_moy:.2f} kWh/m²/j", f"{((poa_moy - ghi_moy) / max(ghi_moy, 0.01)) * 100:+.1f}% vs GHI")
        m_sum3.metric("Température Moyenne", f"{temp_moy:.1f} °C")

        b_poa, b_next = st.columns([2.2, 3.0])
        with b_poa:
            if st.button("Recalculer Transposition POA", key="btn_recalc_poa"):
                projet.meteo.latitude = lat_m
                projet.meteo.inclinaison_deg = inc_m
                projet.meteo.azimut_deg = az_m
                projet.meteo.albedo = alb_m
                projet.meteo.ghi_mensuel = ghi_saisis
                projet.meteo.poa_mensuel = calculer_poa_mensuel(ghi_saisis, lat_m, inc_m, az_m, alb_m)
                st.rerun()
        with b_next:
            if st.button("💾 Enregistrer & Passer à la Consommation ➔", key="btn_save_meteo_next"):
                projet.nom_projet = nom_p.strip() or "Projet Solaire"
                projet.client = client_p.strip() or "Client"
                projet.type_installation = type_p
                projet.devise = dev_p
                projet.tarif_kwh = tarif_p
                projet.pr_estime = pr_p
                projet.cout_installation_divers = divers_p
                projet.meteo.ville = ville_m.strip()
                projet.meteo.pays = pays_m.strip()
                projet.meteo.latitude = lat_m
                projet.meteo.longitude = lon_m
                projet.meteo.inclinaison_deg = inc_m
                projet.meteo.azimut_deg = az_m
                projet.meteo.albedo = alb_m
                projet.meteo.temp_min_record = tmin_m
                projet.meteo.vitesse_vent_ms = vent_m
                projet.meteo.ghi_mensuel = ghi_saisis
                projet.meteo.temp_mensuelle = temp_saisies
                projet.meteo.poa_mensuel = calculer_poa_mensuel(ghi_saisis, lat_m, inc_m, az_m, alb_m)
                _aller_onglet("Consommation")
                st.rerun()


# ======================================================================
# ONGLET 3 : CONSOMMATION
# ======================================================================
elif onglet_courant == "Consommation":
    st.markdown("### Bilan des Puissances & Consommation Journalière")

    with st.container(border=True):
        st.markdown("#### Ajouter un Récepteur / Équipement")
        c1, c2, c3, c4, c5, c6 = st.columns([2.6, 1.3, 1.0, 1.2, 1.3, 1.3])
        with c1:
            eq_nom = st.text_input("Désignation", placeholder="Ex. Réfrigérateur solaire", key="eq_nom")
        with c2:
            eq_p = st.number_input("Puissance (W)", min_value=1.0, value=100.0, step=10.0, key="eq_p")
        with c3:
            eq_q = st.number_input("Qté", min_value=1, value=1, step=1, key="eq_q")
        with c4:
            eq_h = st.number_input("Durée (h/j)", min_value=0.1, max_value=24.0, value=4.0, step=0.5, key="eq_h")
        with c5:
            eq_fd = st.number_input("Coeff. Dém.", min_value=1.0, max_value=10.0, value=1.0, step=0.5, key="eq_fd")
        with c6:
            st.write("")
            if st.button("➕ Ajouter", key="btn_add_eq", use_container_width=True):
                if eq_nom.strip():
                    projet.equipements.append(
                        {
                            "nom": eq_nom.strip(),
                            "puissance_w": float(eq_p),
                            "quantite": int(eq_q),
                            "heures_jour": float(eq_h),
                            "facteur_demarrage": float(eq_fd),
                        }
                    )
                    st.rerun()
                else:
                    st.warning("Veuillez saisir une désignation d'équipement.")

    rows_eq = []
    for idx, eq in enumerate(projet.equipements):
        p_tot = float(eq["puissance_w"]) * int(eq["quantite"])
        e_jour = p_tot * float(eq["heures_jour"])
        rows_eq.append(
            {
                "Ligne": idx + 1,
                "Équipement": eq["nom"],
                "Puissance Unitaire (W)": round(float(eq["puissance_w"]), 0),
                "Qté": int(eq["quantite"]),
                "Heures/j": round(float(eq["heures_jour"]), 1),
                "Coeff. Dém.": round(float(eq.get("facteur_demarrage", 1.0)), 1),
                "Puissance Totale (W)": round(p_tot, 0),
                "Énergie (Wh/j)": round(e_jour, 0),
            }
        )

    st.dataframe(rows_eq, use_container_width=True, hide_index=True)
    if rows_eq:
        st.download_button(
            "Télécharger Bilan Consommation (.csv)",
            data=_rows_to_csv_bytes(rows_eq),
            file_name=f"{projet.nom_projet.replace(' ', '_')}_consommation.csv",
            mime="text/csv",
            key="dl_csv_conso",
        )

    col_del, col_tot, col_nxt = st.columns([2.5, 4.9, 2.2])
    with col_del:
        if rows_eq:
            b_d1, b_d2 = st.columns([1.4, 1.0])
            with b_d1:
                idx_sup = st.selectbox("Supprimer ligne #", [r["Ligne"] for r in rows_eq], key="sel_del_eq")
            with b_d2:
                st.write("")
                if st.button("🗑️ Suppr.", key="btn_del_eq", use_container_width=True):
                    del projet.equipements[idx_sup - 1]
                    st.rerun()
        b_def, b_clr = st.columns(2)
        with b_def:
            if st.button("Profil Type", key="btn_def_eq", use_container_width=True):
                projet.equipements = [dict(item) for item in EQUIPEMENTS_PAR_DEFAUT]
                st.rerun()
        with b_clr:
            if rows_eq and st.button("Vider", key="btn_clear_eq", use_container_width=True):
                projet.equipements.clear()
                st.rerun()
    with col_tot:
        m_c1, m_c2, m_c3 = st.columns(3)
        m_c1.metric("Énergie Journalière", f"{projet.consommation_journaliere_kwh:.2f} kWh/j")
        m_c2.metric("Puissance Max", f"{projet.puissance_appelee_max_w:.0f} W")
        m_c3.metric("Pointe Démarrage", f"{projet.puissance_crete_demar_w:.0f} W")
    with col_nxt:
        st.write("")
        if st.button("Configurer le Champ PV ➔", key="btn_to_pv", use_container_width=True):
            _aller_onglet("Champ PV")
            st.rerun()


# ======================================================================
# ONGLET 4 : CHAMP PV
# ======================================================================
elif onglet_courant == "Champ PV":
    st.markdown("### Dimensionnement du Champ Photovoltaïque")
    cat_pv = lire_feuille_excel(PANNEAUX_DB)
    noms_pv = [f"{r.get('Marque', '')} — {r.get('Modele', '')} ({r.get('Puissance_Wc', '')} Wc)" for r in cat_pv]

    with st.container(border=True):
        st.markdown("#### Sélection du Module PV (data/panneaux.xlsx)")
        c_sel, c_btn = st.columns([4.5, 2.0])
        with c_sel:
            pv_sel = st.selectbox("Catalogue modules PV", ["-- Choisir dans le catalogue --"] + noms_pv, label_visibility="collapsed")
        with c_btn:
            if st.button("Appliquer ce Module", key="btn_app_pv", use_container_width=True) and pv_sel != "-- Choisir dans le catalogue --":
                row = cat_pv[noms_pv.index(pv_sel)]
                projet.panneau.marque = str(row["Marque"])
                projet.panneau.modele = str(row["Modele"])
                projet.panneau.puissance_wc = float(row["Puissance_Wc"])
                projet.panneau.voc_v = float(row["Voc_V"])
                projet.panneau.vmp_v = float(row["Vmp_V"])
                projet.panneau.isc_a = float(row["Isc_A"])
                projet.panneau.imp_a = float(row["Imp_A"])
                projet.panneau.surface_m2 = float(row["Surface_m2"])
                projet.panneau.prix_unitaire = float(row["Prix_Unitaire"])
                st.rerun()

        s1, s2, s3 = st.columns(3)
        with s1:
            pv_marque = st.text_input("Marque", value=projet.panneau.marque)
            pv_voc = st.number_input("Voc (V)", min_value=1.0, value=float(projet.panneau.voc_v), step=0.5)
            pv_imp = st.number_input("Imp (A)", min_value=0.1, value=float(projet.panneau.imp_a), step=0.2)
        with s2:
            pv_modele = st.text_input("Modèle", value=projet.panneau.modele)
            pv_vmp = st.number_input("Vmp (V)", min_value=1.0, value=float(projet.panneau.vmp_v), step=0.5)
            pv_surf = st.number_input("Surface (m²)", min_value=0.1, value=float(projet.panneau.surface_m2), step=0.1)
        with s3:
            pv_pwc = st.number_input("Puissance (Wc)", min_value=10.0, value=float(projet.panneau.puissance_wc), step=10.0)
            pv_isc = st.number_input("Isc (A)", min_value=0.1, value=float(projet.panneau.isc_a), step=0.2)
            pv_prix = st.number_input("Prix unitaire", min_value=0.0, value=float(projet.panneau.prix_unitaire), step=10.0)

    projet.panneau.marque = pv_marque.strip()
    projet.panneau.modele = pv_modele.strip()
    projet.panneau.puissance_wc = pv_pwc
    projet.panneau.voc_v = pv_voc
    projet.panneau.vmp_v = pv_vmp
    projet.panneau.isc_a = pv_isc
    projet.panneau.imp_a = pv_imp
    projet.panneau.surface_m2 = pv_surf
    projet.panneau.prix_unitaire = pv_prix

    reco_pv = dimensionner_champ_pv(projet)

    with st.container(border=True):
        st.markdown("#### Dimensionnement Automatique & Configuration Strings")
        st.markdown(
            f"**Irradiation POA de référence :** `{reco_pv['irrad_ref_kwh_m2_j']} kWh/m²/j`  |  "
            f"**Puissance crête requise :** `{reco_pv['p_crete_requise_kwc']} kWc`  |  "
            f"**Nombre recommandé :** `{reco_pv['nb_panneaux_recommande']} panneaux`"
        )
        d1, d2, d3 = st.columns([1.8, 1.8, 2.8])
        with d1:
            nb_s = st.number_input("Modules en Série (par string)", min_value=1, value=max(1, int(projet.panneau.nb_serie)), step=1)
        with d2:
            nb_p = st.number_input("Strings en Parallèle", min_value=1, value=max(1, int(projet.panneau.nb_parallele)), step=1)
        with d3:
            st.write("")
            if st.button("⚡ Calculer & Appliquer Recommandation", key="btn_calc_pv_auto", use_container_width=True):
                nb_rec = reco_pv["nb_panneaux_recommande"]
                ond = projet.onduleur
                vmp_u = max(projet.panneau.vmp_v, 1.0)
                s_id = max(1, int(((ond.plage_mppt_min_v + ond.plage_mppt_max_v) / 2.0) // vmp_u))
                s_calc = min(nb_rec, s_id)
                p_calc = max(1, (nb_rec + s_calc - 1) // s_calc)
                projet.panneau.nb_serie = s_calc
                projet.panneau.nb_parallele = p_calc
                projet.panneau.quantite = s_calc * p_calc
                st.rerun()

        projet.panneau.nb_serie = int(nb_s)
        projet.panneau.nb_parallele = int(nb_p)
        projet.panneau.quantite = int(nb_s) * int(nb_p)

        st.success(
            f"**Configuration actuelle :** {projet.panneau.quantite} modules ({projet.panneau.nb_serie}S × {projet.panneau.nb_parallele}P)  |  "
            f"**Puissance installée :** {projet.panneau.puissance_totale_kwc:.2f} kWc  |  "
            f"**Surface :** {projet.panneau.surface_totale_m2:.1f} m²"
        )

    if st.button("Valider le Champ PV & Passer à l'Onduleur ➔", key="btn_to_ond"):
        _aller_onglet("Onduleur")
        st.rerun()


# ======================================================================
# ONGLET 5 : ONDULEUR
# ======================================================================
elif onglet_courant == "Onduleur":
    st.markdown("### Dimensionnement & Vérification de l'Onduleur")
    cat_ond = lire_feuille_excel(ONDULEURS_DB)
    noms_ond = [f"{r.get('Marque', '')} — {r.get('Modele', '')} ({r.get('Puissance_Nominale_W', '')} W - {r.get('Type', '')})" for r in cat_ond]

    with st.container(border=True):
        st.markdown("#### Catalogue Onduleurs (data/onduleurs.xlsx)")
        c_s, c_b = st.columns([4.5, 2.0])
        with c_s:
            ond_sel = st.selectbox("Catalogue onduleurs", ["-- Choisir dans le catalogue --"] + noms_ond, label_visibility="collapsed")
        with c_b:
            if st.button("Appliquer cet Onduleur", key="btn_app_ond", use_container_width=True) and ond_sel != "-- Choisir dans le catalogue --":
                r = cat_ond[noms_ond.index(ond_sel)]
                projet.onduleur.marque = str(r["Marque"])
                projet.onduleur.modele = str(r["Modele"])
                projet.onduleur.type_onduleur = str(r["Type"])
                projet.onduleur.puissance_nominale_w = float(r["Puissance_Nominale_W"])
                projet.onduleur.tension_dc_max_v = float(r["Tension_DC_Max_V"])
                projet.onduleur.plage_mppt_min_v = float(r["Plage_MPPT_Min_V"])
                projet.onduleur.plage_mppt_max_v = float(r["Plage_MPPT_Max_V"])
                projet.onduleur.courant_max_a = float(r["Courant_Max_A"])
                projet.onduleur.tension_batterie_v = float(r["Tension_Batterie_V"])
                projet.onduleur.prix_unitaire = float(r["Prix_Unitaire"])
                st.rerun()

        o1, o2, o3 = st.columns(3)
        with o1:
            o_marque = st.text_input("Marque", value=projet.onduleur.marque, key="o_marque")
            o_pnom = st.number_input("Puissance AC (W)", min_value=100.0, value=float(projet.onduleur.puissance_nominale_w), step=500.0, key="o_pnom")
            o_mppt_max = st.number_input("MPPT Max (V)", min_value=10.0, value=float(projet.onduleur.plage_mppt_max_v), step=10.0, key="o_mppt_max")
            o_qte = st.number_input("Quantité", min_value=1, value=max(1, int(projet.onduleur.quantite)), step=1, key="o_qte")
        with o2:
            o_modele = st.text_input("Modèle", value=projet.onduleur.modele, key="o_modele")
            o_vdc = st.number_input("Tension DC Max (V)", min_value=10.0, value=float(projet.onduleur.tension_dc_max_v), step=10.0, key="o_vdc")
            o_imax = st.number_input("Courant Max (A)", min_value=1.0, value=float(projet.onduleur.courant_max_a), step=5.0, key="o_imax")
            o_prix = st.number_input("Prix unitaire", min_value=0.0, value=float(projet.onduleur.prix_unitaire), step=50.0, key="o_prix")
        with o3:
            o_type = st.text_input("Type", value=projet.onduleur.type_onduleur, key="o_type")
            o_mppt_min = st.number_input("MPPT Min (V)", min_value=0.0, value=float(projet.onduleur.plage_mppt_min_v), step=10.0, key="o_mppt_min")
            o_vbat = st.number_input("Tension Batterie (V)", min_value=0.0, value=float(projet.onduleur.tension_batterie_v), step=12.0, key="o_vbat")

    projet.onduleur.marque = o_marque.strip()
    projet.onduleur.modele = o_modele.strip()
    projet.onduleur.type_onduleur = o_type.strip()
    projet.onduleur.puissance_nominale_w = o_pnom
    projet.onduleur.tension_dc_max_v = o_vdc
    projet.onduleur.plage_mppt_min_v = o_mppt_min
    projet.onduleur.plage_mppt_max_v = o_mppt_max
    projet.onduleur.courant_max_a = o_imax
    projet.onduleur.tension_batterie_v = o_vbat
    projet.onduleur.quantite = int(o_qte)
    projet.onduleur.prix_unitaire = o_prix

    diag_ond = verifier_compatibilite_onduleur(projet)
    t_min_site = projet.meteo.temp_min_record

    with st.container(border=True):
        st.markdown("#### Diagnostic Électrique (IEC 62548 / Température Min Site)")
        if diag_ond["alertes"]:
            _render_status_badge("warn", f"ALERTE ({len(diag_ond['alertes'])} point(s) à vérifier)")
        else:
            _render_status_badge("ok", "CONFORME : Vérifications électriques & thermiques validées")
        lignes_ond = [
            f"• Tension Voc max d'un module à Tmin ({t_min_site}°C) : {diag_ond['voc_max_module_v']} V",
            f"• Tension Voc totale d'un string à {t_min_site}°C : {diag_ond['voc_string_v']} V  (Limite onduleur : {projet.onduleur.tension_dc_max_v} V)",
            f"• Plage tension Vmp string (Chaud -> STC) : {diag_ond['vmp_string_chaud_v']} V -> {diag_ond['vmp_string_stc_v']} V  (Fenêtre MPPT : {projet.onduleur.plage_mppt_min_v}–{projet.onduleur.plage_mppt_max_v} V)",
            f"• Courant Isc total champ PV : {diag_ond['isc_total_a']} A  (Limite onduleur : {projet.onduleur.courant_max_a} A)",
            f"• Ratio DC / AC : {diag_ond['ratio_dc_ac']}  |  Suggestion modules/string : {diag_ond['nb_serie_suggere']}",
            "-" * 72,
        ]
        if diag_ond["alertes"]:
            lignes_ond.extend(diag_ond["alertes"])
        else:
            lignes_ond.append("CONFORME : Toutes les vérifications électriques et thermiques sont validées.")
        st.code("\n".join(lignes_ond), language="text")

    if st.button("Valider l'Onduleur & Passer au Régulateur ➔", key="btn_to_reg"):
        _aller_onglet("Régulateur")
        st.rerun()


# ======================================================================
# ONGLET 6 : RÉGULATEUR
# ======================================================================
elif onglet_courant == "Régulateur":
    st.markdown("### Dimensionnement du Régulateur de Charge Solaire (MPPT / PWM)")
    cat_reg = lire_feuille_excel(REGULATEURS_DB)
    noms_reg = [
        f"{r.get('Marque', '')} — {r.get('Modele', '')} ({r.get('Type_Regulation', '')} | {r.get('Courant_Max_A', '')}A / {r.get('Tension_PV_Max_V', '')}V)"
        for r in cat_reg
    ]

    with st.container(border=True):
        h_l, h_r = st.columns([4.5, 2.5])
        with h_l:
            st.markdown("#### Catalogue Régulateurs de Charge (data/regulateurs.xlsx)")
        with h_r:
            reg_actif = st.checkbox("Activer un régulateur externe dédié (couplage DC)", value=bool(projet.regulateur.actif))

        r_s, r_b = st.columns([4.5, 2.0])
        with r_s:
            reg_sel = st.selectbox("Catalogue régulateurs", ["-- Choisir dans le catalogue --"] + noms_reg, label_visibility="collapsed")
        with r_b:
            if st.button("Appliquer ce Régulateur", key="btn_app_reg", use_container_width=True) and reg_sel != "-- Choisir dans le catalogue --":
                r = cat_reg[noms_reg.index(reg_sel)]
                projet.regulateur.actif = True
                projet.regulateur.marque = str(r["Marque"])
                projet.regulateur.modele = str(r["Modele"])
                projet.regulateur.type_regulation = str(r["Type_Regulation"])
                projet.regulateur.courant_max_a = float(r["Courant_Max_A"])
                projet.regulateur.tension_pv_max_v = float(r["Tension_PV_Max_V"])
                projet.regulateur.tension_batterie_v = str(r["Tension_Batterie_V"])
                projet.regulateur.rendement_pct = float(r["Rendement_pct"])
                projet.regulateur.prix_unitaire = float(r["Prix_Unitaire"])
                if projet.regulateur.quantite <= 0:
                    projet.regulateur.quantite = 1
                st.rerun()

        c1, c2, c3 = st.columns(3)
        with c1:
            r_marque = st.text_input("Marque", value=projet.regulateur.marque, key="r_marque")
            r_imax = st.number_input("Courant Max (A)", min_value=1.0, value=float(projet.regulateur.courant_max_a), step=5.0, key="r_imax")
            r_qte = st.number_input("Quantité", min_value=0, value=max(1 if reg_actif else 0, int(projet.regulateur.quantite)), step=1, key="r_qte")
        with c2:
            r_modele = st.text_input("Modèle", value=projet.regulateur.modele, key="r_modele")
            r_vpv = st.number_input("Tension PV Max (V)", min_value=10.0, value=float(projet.regulateur.tension_pv_max_v), step=10.0, key="r_vpv")
            r_prix = st.number_input("Prix unitaire", min_value=0.0, value=float(projet.regulateur.prix_unitaire), step=20.0, key="r_prix")
        with c3:
            r_type = st.text_input("Technologie", value=projet.regulateur.type_regulation, key="r_type")
            r_vbat = st.text_input("Tension Batterie", value=str(projet.regulateur.tension_batterie_v), key="r_vbat")
            r_rdt = st.number_input("Rendement (%)", min_value=50.0, max_value=100.0, value=float(projet.regulateur.rendement_pct), step=0.5, key="r_rdt")

    projet.regulateur.actif = bool(reg_actif)
    projet.regulateur.marque = r_marque.strip()
    projet.regulateur.modele = r_modele.strip()
    projet.regulateur.type_regulation = r_type.strip()
    projet.regulateur.courant_max_a = r_imax
    projet.regulateur.tension_pv_max_v = r_vpv
    projet.regulateur.tension_batterie_v = r_vbat.strip()
    projet.regulateur.rendement_pct = r_rdt
    projet.regulateur.quantite = int(r_qte) if reg_actif else 0
    projet.regulateur.prix_unitaire = r_prix

    if st.button("Calculer Nombre Optimal", key="btn_calc_reg"):
        projet.regulateur.actif = True
        diag_opt = dimensionner_regulateur(projet)
        projet.regulateur.quantite = diag_opt["nb_regulateurs_recommande"]
        st.rerun()

    diag_reg = dimensionner_regulateur(projet)
    with st.container(border=True):
        st.markdown("#### Diagnostic & Dimensionnement du Régulateur de Charge")
        if not projet.regulateur.actif:
            _render_status_badge("info", "RÉGULATION MPPT INTÉGRÉE (Régulateur externe désactivé)")
            lignes_r = [
                "MODE : Régulation MPPT intégrée à l'onduleur hybride / réseau (régulateur externe désactivé).",
                f"• À titre indicatif pour ce champ PV ({projet.panneau.puissance_totale_kwc:.2f} kWc) sur bus {diag_reg['tension_bus_v']:.0f} V :",
                f"  - Courant de charge requis : {diag_reg['courant_charge_requis_a']} A",
                f"  - Tension Voc string à {projet.meteo.temp_min_record}°C : {diag_reg['voc_string_v']} V",
                f"  - Quantité suggérée ({projet.regulateur.modele}) : {diag_reg['nb_regulateurs_recommande']} unité(s)",
            ]
        else:
            if diag_reg["alertes"]:
                _render_status_badge("warn", f"ALERTE ({len(diag_reg['alertes'])} point(s) à vérifier)")
            else:
                _render_status_badge("ok", "CONFORME : Régulateur de charge adapté au champ PV")
            lignes_r = [
                f"• Régulateur actif : {projet.regulateur.marque} {projet.regulateur.modele} ({projet.regulateur.type_regulation}) × {projet.regulateur.quantite} unité(s)",
                f"• Tension Voc string à Tmin ({projet.meteo.temp_min_record}°C) : {diag_reg['voc_string_v']} V  (Limite PV Max régulateur : {projet.regulateur.tension_pv_max_v} V)",
                f"• Courant de charge requis (bus {diag_reg['tension_bus_v']:.0f} V) : {diag_reg['courant_charge_requis_a']} A  |  Capacité installée : {diag_reg['courant_installe_a']} A",
                f"• Nombre de régulateurs recommandé : {diag_reg['nb_regulateurs_recommande']}  |  Coût total régulation : {projet.regulateur.cout_total:,.2f} {projet.devise}",
                "-" * 72,
            ]
            lignes_r.extend(diag_reg["alertes"] if diag_reg["alertes"] else ["CONFORME : Le régulateur de charge est correctement dimensionné pour ce champ PV."])
        st.code("\n".join(lignes_r), language="text")

    if st.button("Valider le Régulateur & Passer au Stockage ➔", key="btn_to_bat"):
        _aller_onglet("Batterie")
        st.rerun()


# ======================================================================
# ONGLET 7 : BATTERIE
# ======================================================================
elif onglet_courant == "Batterie":
    st.markdown("### Dimensionnement du Parc de Stockage Batterie")
    cat_bat = lire_feuille_excel(BATTERIES_DB)
    noms_bat = [
        f"{r.get('Marque', '')} — {r.get('Modele', '')} ({r.get('Technologie', '')} - {r.get('Tension_Nominale_V', '')}V {r.get('Capacite_Ah', '')}Ah)"
        for r in cat_bat
    ]

    with st.container(border=True):
        st.markdown("#### Catalogue Batteries (data/batteries.xlsx)")
        b_s, b_b = st.columns([4.5, 2.0])
        with b_s:
            bat_sel = st.selectbox("Catalogue batteries", ["-- Choisir dans le catalogue --"] + noms_bat, label_visibility="collapsed")
        with b_b:
            if st.button("Appliquer cette Batterie", key="btn_app_bat", use_container_width=True) and bat_sel != "-- Choisir dans le catalogue --":
                r = cat_bat[noms_bat.index(bat_sel)]
                projet.batterie.marque = str(r["Marque"])
                projet.batterie.modele = str(r["Modele"])
                projet.batterie.technologie = str(r["Technologie"])
                projet.batterie.tension_nominale_v = float(r["Tension_Nominale_V"])
                projet.batterie.capacite_ah = float(r["Capacite_Ah"])
                projet.batterie.energie_wh = projet.batterie.tension_nominale_v * projet.batterie.capacite_ah
                projet.batterie.dod_max_pct = float(r["DoD_Max_pct"])
                projet.batterie.prix_unitaire = float(r["Prix_Unitaire"])
                st.rerun()

        c1, c2, c3 = st.columns(3)
        with c1:
            b_marque = st.text_input("Marque", value=projet.batterie.marque, key="b_marque")
            b_vnom = st.number_input("Tension unitaire (V)", min_value=1.0, value=float(projet.batterie.tension_nominale_v), step=2.0, key="b_vnom")
            b_auto = st.number_input("Autonomie souhaitée (j)", min_value=0.1, value=float(projet.batterie.jours_autonomie), step=0.5, key="b_auto")
            b_prix = st.number_input("Prix unitaire", min_value=0.0, value=float(projet.batterie.prix_unitaire), step=50.0, key="b_prix")
        with c2:
            b_modele = st.text_input("Modèle", value=projet.batterie.modele, key="b_modele")
            b_cap = st.number_input("Capacité (Ah)", min_value=1.0, value=float(projet.batterie.capacite_ah), step=10.0, key="b_cap")
            b_ser = st.number_input("Batteries en Série", min_value=0, value=int(projet.batterie.nb_serie), step=1, key="b_ser")
        with c3:
            b_tech = st.text_input("Technologie", value=projet.batterie.technologie, key="b_tech")
            b_dod = st.number_input("DoD Max (%)", min_value=10.0, max_value=100.0, value=float(projet.batterie.dod_max_pct), step=5.0, key="b_dod")
            b_par = st.number_input("Branches Parallèle", min_value=0, value=int(projet.batterie.nb_parallele), step=1, key="b_par")

    projet.batterie.marque = b_marque.strip()
    projet.batterie.modele = b_modele.strip()
    projet.batterie.technologie = b_tech.strip()
    projet.batterie.tension_nominale_v = b_vnom
    projet.batterie.capacite_ah = b_cap
    projet.batterie.energie_wh = b_vnom * b_cap
    projet.batterie.dod_max_pct = b_dod
    projet.batterie.jours_autonomie = b_auto
    projet.batterie.nb_serie = int(b_ser)
    projet.batterie.nb_parallele = int(b_par)
    projet.batterie.quantite = int(b_ser) * int(b_par)
    projet.batterie.prix_unitaire = b_prix

    if st.button("Calculer Parc Batterie Optimal", key="btn_calc_bat"):
        opt_b = dimensionner_batteries(projet)
        projet.batterie.nb_serie = opt_b["nb_serie_requis"]
        projet.batterie.nb_parallele = opt_b["nb_parallele_requis"]
        projet.batterie.quantite = opt_b["nb_batteries_total"]
        st.rerun()

    res_bat = dimensionner_batteries(projet)
    with st.container(border=True):
        st.markdown("#### Synthèse du Stockage Électrochimique")
        if "Réseau" in projet.type_installation and "Hybride" not in projet.type_installation:
            _render_status_badge("info", "SYSTÈME SANS STOCKAGE (Raccordement réseau)")
            st.info("Installation raccordée réseau sans stockage : aucun parc batterie requis (0 kWh).")
        else:
            couv_j = projet.batterie.capacite_utile_kwh / max(projet.consommation_journaliere_kwh, 0.01)
            if couv_j >= projet.batterie.jours_autonomie:
                _render_status_badge("ok", f"AUTONOMIE COUVERTE ({couv_j:.2f} j / {projet.batterie.jours_autonomie:.1f} j)")
            else:
                _render_status_badge("warn", f"AUTONOMIE INSUFFISANTE ({couv_j:.2f} j / {projet.batterie.jours_autonomie:.1f} j)")
            st.markdown(
                f"**Capacité brute recommandée :** `{res_bat['capacite_requise_kwh']} kWh` (Bus DC `{res_bat.get('tension_bus_v', 48)} V`)  \n"
                f"**Configuration retenue :** `{projet.batterie.quantite}` batterie(s) (`{projet.batterie.nb_serie}S × {projet.batterie.nb_parallele}P`) — "
                f"**Capacité totale :** `{projet.batterie.capacite_totale_kwh:.2f} kWh` | "
                f"**Capacité utile (DoD {projet.batterie.dod_max_pct}%) :** `{projet.batterie.capacite_utile_kwh:.2f} kWh` | "
                f"**Autonomie réelle estimée :** `{couv_j:.2f} j` (cible : `{projet.batterie.jours_autonomie:.1f} j`)"
            )

    if st.button("Passer au Câblage DC/AC ➔", key="btn_to_cables"):
        _aller_onglet("Câblage DC/AC")
        st.rerun()


# ======================================================================
# ONGLET 8 : CÂBLAGE DC/AC
# ======================================================================
elif onglet_courant == "Câblage DC/AC":
    st.markdown("### Dimensionnement des Câbles DC / AC & Chutes de Tension")
    res_cables = calculer_cables_et_chutes_tension(projet)
    rows_cables = _formater_tableau_cables(res_cables)

    with st.container(border=True):
        st.markdown("#### Tableau Résultat des Câbles & Chutes de Tension")
        if isinstance(res_cables, dict) and res_cables.get("alertes"):
            _render_status_badge("warn", f"ALERTE CÂBLAGE ({len(res_cables['alertes'])} point(s) à vérifier)")
        elif rows_cables:
            _render_status_badge("ok", "NOTE DE CÂBLAGE GÉNÉRÉE")
        if rows_cables:
            st.dataframe(rows_cables, use_container_width=True, hide_index=True)
            st.download_button(
                "Télécharger Tableau Câbles (.csv)",
                data=_rows_to_csv_bytes(rows_cables),
                file_name=f"{projet.nom_projet.replace(' ', '_')}_cables.csv",
                mime="text/csv",
                key="dl_csv_cables",
            )
        else:
            st.info("Aucune donnée tabulaire de câblage disponible pour cette configuration.")

        if isinstance(res_cables, dict) and res_cables.get("alertes"):
            st.warning("\n".join(f"• {a}" for a in res_cables["alertes"]))

    if st.button("Lancer la Simulation Complète & Voir les Résultats ➔", key="btn_run_sim_cables"):
        _executer_simulation()
        st.rerun()


# ======================================================================
# ONGLET 9 : RÉSULTATS & PDF
# ======================================================================
elif onglet_courant == "Résultats & PDF":
    t_l, t_r1, t_r2, t_r3 = st.columns([4.4, 1.8, 1.8, 1.8])
    with t_l:
        st.markdown("### Tableau de Bord, Multi-Courbes & Comparaisons")
    with t_r1:
        if st.button("Sauvegarder (.json)", key="res_btn_save", use_container_width=True):
            p_json = sauvegarder_projet(projet)
            st.success(f"Projet enregistré : {os.path.basename(p_json)}")
    with t_r2:
        lancer_pdf = st.button("Exporter Rapport PDF", key="res_btn_pdf", use_container_width=True)
    with t_r3:
        st.download_button(
            "Tout Enregistrer (.zip)",
            data=_projet_complet_zip_bytes(
                projet,
                pal,
                VUES_RESULTATS,
                pdf_path=st.session_state.get("dernier_pdf_path"),
            ),
            file_name=f"{projet.nom_projet.replace(' ', '_')}_projet_complet.zip",
            mime="application/zip",
            key="res_btn_zip_all",
            use_container_width=True,
        )

    st.markdown(
        f'<div class="pvs-sheet-meta"><strong>Projet :</strong> {projet.nom_projet} &nbsp;|&nbsp; '
        f'<strong>Client :</strong> {projet.client} &nbsp;|&nbsp; '
        f'<strong>Site :</strong> {projet.meteo.ville} ({projet.meteo.pays}) &nbsp;|&nbsp; '
        f'<strong>Édition :</strong> {datetime.now().strftime("%Y-%m-%d %H:%M")}</div>',
        unsafe_allow_html=True,
    )

    if lancer_pdf and not projet.resultats:
        _executer_simulation()

    if not projet.resultats:
        st.info("Aucune simulation exécutée pour ce projet.")
        if st.button("⚡ Lancer la Simulation Maintenant", key="res_btn_run"):
            _executer_simulation()
            st.rerun()
    else:
        prod = projet.resultats.get("production", {})
        eco = projet.resultats.get("economie", {})
        cables_res = projet.resultats.get("cables")
        dev = projet.devise

        with st.container(border=True):
            c_v1, c_v2 = st.columns([3.5, 6.5])
            with c_v1:
                vue_sel = st.selectbox(
                    "Choisir une vue",
                    VUES_RESULTATS,
                    index=VUES_RESULTATS.index(st.session_state.vue_resultats) if st.session_state.vue_resultats in VUES_RESULTATS else 0,
                )
                st.session_state.vue_resultats = vue_sel
            with c_v2:
                st.write("")
                q_btns = st.columns(6)
                labels_q = ["1. Prod/Conso", "2. Irrad/Temp", "3. Scénarios", "4. Profil 24h", "5. Surplus/CAPEX", "6. Coûts"]
                for idx_m, lbl_q in enumerate(labels_q):
                    with q_btns[idx_m]:
                        if st.button(lbl_q, key=f"q_vue_{idx_m}", use_container_width=True):
                            st.session_state.vue_resultats = VUES_RESULTATS[idx_m]
                            st.rerun()

        kpi_items = [
            ("Champ PV", f"{projet.panneau.puissance_totale_kwc:.2f} kWc ({projet.panneau.quantite} mod.)"),
            ("Production Annuelle", f"{prod.get('prod_annuelle_kwh', 0):,.0f} kWh/an"),
            ("Couverture / Autocons.", f"{prod.get('taux_couverture_pct', 0)}% | Auto {prod.get('taux_autoconsommation_pct', 0)}%"),
            ("Investissement (CAPEX)", f"{eco.get('capex_total', 0):,.0f} {dev}"),
            ("ROI / VAN / LCOE", f"{eco.get('roi_annees', '—')}a | VAN {eco.get('van_25_ans', 0):,.0f} | LCOE {eco.get('lcoe', 0):.3f}"),
            ("CO2 Évité", f"{eco.get('co2_evite_tonnes_an', 0)} t/an ({eco.get('co2_evite_25_ans', 0)} t/25a)"),
        ]
        k_cols = st.columns(6)
        for idx_k, (k_lbl, k_val) in enumerate(kpi_items):
            with k_cols[idx_k]:
                st.markdown(
                    f'<div class="pvs-kpi-card"><div class="pvs-kpi-label">{k_lbl}</div>'
                    f'<div class="pvs-kpi-val">{k_val}</div></div>',
                    unsafe_allow_html=True,
                )

        st.write("")

        vue = st.session_state.vue_resultats
        fig = _construire_figure_vue(projet, pal, vue)
        fig_arch = _construire_figure_architecture(projet, pal)

        with st.container(border=True):
            st.pyplot(fig, use_container_width=True)
            dl_g1, dl_g2, dl_g3, _ = st.columns([2.2, 2.2, 2.5, 3.1])
            slug_vue = vue.lower().replace(" ", "_").replace("&", "et").replace(",", "")
            with dl_g1:
                st.download_button(
                    "Télécharger Image (.png)",
                    data=_fig_to_bytes(fig, fmt="png", facecolor=pal["plot_bg"], dpi=180),
                    file_name=f"{projet.nom_projet.replace(' ', '_')}_{slug_vue}.png",
                    mime="image/png",
                    key="dl_chart_png",
                    use_container_width=True,
                )
            with dl_g2:
                st.download_button(
                    "Télécharger Image (.svg)",
                    data=_fig_to_bytes(fig, fmt="svg", facecolor=pal["plot_bg"]),
                    file_name=f"{projet.nom_projet.replace(' ', '_')}_{slug_vue}.svg",
                    mime="image/svg+xml",
                    key="dl_chart_svg",
                    use_container_width=True,
                )
            with dl_g3:
                st.download_button(
                    "Toutes Courbes (.zip)",
                    data=_toutes_courbes_zip_bytes(projet, pal, VUES_RESULTATS),
                    file_name=f"{projet.nom_projet.replace(' ', '_')}_toutes_courbes.zip",
                    mime="application/zip",
                    key="dl_all_charts_zip",
                    use_container_width=True,
                )

        with st.container(border=True):
            st.markdown("#### Schéma d'Architecture Système")
            arch_png = _fig_to_bytes(fig_arch, fmt="png", facecolor=pal["plot_bg"], dpi=175)
            arch_svg = _fig_to_bytes(fig_arch, fmt="svg", facecolor=pal["plot_bg"])
            st.image(arch_png, use_container_width=True)
            ds1, ds2, _ = st.columns([2.2, 2.2, 5.6])
            with ds1:
                st.download_button(
                    "Télécharger Schéma (.png)",
                    data=arch_png,
                    file_name=f"{projet.nom_projet.replace(' ', '_')}_architecture.png",
                    mime="image/png",
                    key="dl_schema_png",
                    use_container_width=True,
                )
            with ds2:
                st.download_button(
                    "Télécharger Schéma (.svg)",
                    data=arch_svg,
                    file_name=f"{projet.nom_projet.replace(' ', '_')}_architecture.svg",
                    mime="image/svg+xml",
                    key="dl_schema_svg",
                    use_container_width=True,
                )

        if lancer_pdf:
            with st.spinner("Génération du rapport PDF d'ingénierie complet..."):
                pdf_file = _generer_pdf_complet(projet, pal, fig, fig_arch)
            st.session_state.dernier_pdf_path = pdf_file

        pdf_genere = st.session_state.get("dernier_pdf_path")
        if pdf_genere and os.path.exists(pdf_genere):
            st.success(f"Rapport PDF prêt dans `reports/` : `{os.path.basename(pdf_genere)}`")
            with open(pdf_genere, "rb") as f_pdf:
                st.download_button(
                    "Télécharger le Rapport PDF",
                    data=f_pdf.read(),
                    file_name=os.path.basename(pdf_genere),
                    mime="application/pdf",
                    key="dl_rapport_pdf",
                )

        with st.container(border=True):
            st.markdown("#### Résumé Technique & Économique")
            resume_txt = _generer_resume_projet(projet)
            st.code(resume_txt, language="text")
            st.download_button(
                "Télécharger Résumé (.txt)",
                data=resume_txt.encode("utf-8"),
                file_name=f"{projet.nom_projet.replace(' ', '_')}_resume.txt",
                mime="text/plain",
                key="dl_resume_txt",
            )

        rows_cables_res = _formater_tableau_cables(cables_res)
        if rows_cables_res:
            with st.container(border=True):
                st.markdown("#### Tableau Résultat des Câbles & Chutes de Tension")
                st.dataframe(rows_cables_res, use_container_width=True, hide_index=True)
                st.download_button(
                    "Télécharger Tableau Câbles (.csv)",
                    data=_rows_to_csv_bytes(rows_cables_res),
                    file_name=f"{projet.nom_projet.replace(' ', '_')}_cables_resultats.csv",
                    mime="text/csv",
                    key="dl_csv_cables_res",
                )

        with st.container(border=True):
            st.markdown("#### Tableau Comparatif des Scénarios & Synthèse")
            scenarios = prod.get("comparaison_scenarios", [])
            comp_fin = eco.get("comparaison_financiere", {})
            cles_fin = ["bas", "base", "haut"]
            comp_rows = []
            for idx_s, sc in enumerate(scenarios):
                cle = cles_fin[idx_s] if idx_s < len(cles_fin) else "base"
                finfo = comp_fin.get(cle, {})
                comp_rows.append(
                    {
                        "Scénario": sc["scenario"],
                        "Puissance (kWc)": f"{sc['kwc']:.2f}",
                        "Prod. (kWh/an)": f"{sc['prod_kwh_an']:,.0f}",
                        "Couverture (%)": f"{sc['couverture_pct']:.1f} %",
                        "Surplus (kWh/an)": f"{sc['surplus_kwh_an']:,.0f}",
                        "CAPEX": f"{finfo.get('capex', eco.get('capex_total', 0)):,.0f} {dev}",
                        "ROI (ans)": f"{finfo.get('roi', eco.get('roi_annees', '—'))}",
                        "VAN 25 ans": f"{finfo.get('van', eco.get('van_25_ans', 0)):,.0f} {dev}",
                    }
                )
            st.dataframe(comp_rows, use_container_width=True, hide_index=True)
            if comp_rows:
                st.download_button(
                    "Télécharger Tableau Scénarios (.csv)",
                    data=_rows_to_csv_bytes(comp_rows),
                    file_name=f"{projet.nom_projet.replace(' ', '_')}_scenarios.csv",
                    mime="text/csv",
                    key="dl_csv_scenarios",
                )


# ----------------------------------------------------------------------
# Barre d'état inférieure fixe
# ----------------------------------------------------------------------
etat_bas = f"Connecté : {nom_affiche}" if nom_affiche else "Non connecté"
st.markdown(
    f'<div class="pvs-statusbar">{etat_bas} &nbsp;|&nbsp; Thème : {prefs.get("theme", "Bleu Acier")} &nbsp;|&nbsp; '
    f'Langue : {prefs.get("langue", "Français")} &nbsp;|&nbsp; Unités : {prefs.get("unite_systeme", "Métrique (SI)")} &nbsp;|&nbsp; '
    f'Projet : <strong>{projet.nom_projet}</strong></div>',
    unsafe_allow_html=True,
)