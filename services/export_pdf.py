
"""Générateur de rapport technique & économique PDF (ReportLab ou PDF natif si absent)."""
import os
from datetime import datetime
from typing import Optional
from xml.sax.saxutils import escape

from config.settings import LOGO_PATH, REPORTS_DIR
from models.projet import ProjetPV
from services.ingenierie_pro import calculer_cables_et_chutes_tension, construire_nomenclature_bom

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Image as RLImage
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


def _escape_pdf_text(text: str) -> str:
    ascii_text = str(text or "").encode("latin-1", errors="replace").decode("latin-1")
    return ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _fmt_val(val, suffix: str = "", default: str = "N/A") -> str:
    if val is None or val == "":
        return default
    return f"{val}{suffix}"


def _generer_pdf_natif(projet: ProjetPV, pdf_path: str, chart_path: Optional[str] = None) -> str:
    """Génère un PDF A4 valide sans dépendance externe lorsque reportlab n'est pas installé."""
    resultats = getattr(projet, "resultats", None) or {}
    prod = resultats.get("production", {})
    eco = resultats.get("economie", {})
    cables = resultats.get("cables") or calculer_cables_et_chutes_tension(projet)
    dev = getattr(projet, "devise", "EUR") or "EUR"

    tri_txt = _fmt_val(eco.get("tri_pct"), " %")
    roi_txt = _fmt_val(eco.get("roi_annees"), " ans")

    lines = [
        f"NOTE TECHNIQUE & ECONOMIQUE PV : {projet.nom_projet}",
        f"Client : {projet.client} | Architecture : {projet.type_installation} | Date : {datetime.now().strftime('%d/%m/%Y')}",
        "-" * 82,
        "1. SITE & METEOROLOGIE",
        f"Site : {projet.meteo.ville} ({projet.meteo.pays}) | GPS : {float(projet.meteo.latitude):.3f}, {float(projet.meteo.longitude):.3f}",
        f"Inclinaison / Azimut : {projet.meteo.inclinaison_deg} deg / {projet.meteo.azimut_deg} deg | Albedo : {projet.meteo.albedo}",
        "-" * 82,
        "2. DIMENSIONNEMENT & BILAN ENERGETIQUE",
        f"Champ PV : {float(projet.panneau.puissance_totale_kwc or 0.0):.2f} kWc ({projet.panneau.quantite} x {projet.panneau.modele})",
        f"Onduleur : {float(projet.onduleur.puissance_totale_kw or 0.0):.2f} kW ({projet.onduleur.quantite} x {projet.onduleur.modele})",
        f"Batterie : {float(projet.batterie.capacite_totale_kwh or 0.0):.2f} kWh total / {float(projet.batterie.capacite_utile_kwh or 0.0):.2f} kWh utile",
        f"Production annuelle : {float(prod.get('prod_annuelle_kwh', 0.0)):,.1f} kWh/an | Conso : {float(prod.get('conso_annuelle_kwh', 0.0)):,.1f} kWh/an",
        f"Couverture : {prod.get('taux_couverture_pct', 0)} % | Autoconsommation : {prod.get('taux_autoconsommation_pct', 0)} %",
        "-" * 82,
        "3. CABLES & CHUTES DE TENSION",
        f"Liaison DC : {cables.get('section_dc_mm2')} mm2 ({cables.get('materiau')}) -> chute {cables.get('chute_dc_pct')} %",
        f"Liaison AC ({cables.get('regime_ac')}) : {cables.get('section_ac_mm2')} mm2 -> chute {cables.get('chute_ac_pct')} %",
        "-" * 82,
        "4. RENTABILITE & IMPACT ENVIRONNEMENTAL (25 ANS)",
        f"CAPEX : {float(eco.get('capex_total', 0.0)):,.0f} {dev} | OPEX/an : {float(eco.get('opex_annuel', 0.0)):,.0f} {dev}",
        f"ROI : {roi_txt} | VAN 25a : {float(eco.get('van_25_ans', 0.0)):,.0f} {dev} | TRI : {tri_txt} | LCOE : {float(eco.get('lcoe', 0.0)):.4f} {dev}/kWh",
        f"CO2 evite : {eco.get('co2_evite_tonnes_an', 0)} t/an ({eco.get('co2_evite_25_ans', 0)} t sur 25 ans)",
    ]

    if chart_path and os.path.exists(chart_path):
        lines.extend(["-" * 82, f"Graphique de reference : {os.path.basename(chart_path)}"])

    content_parts = ["BT", "/F1 10 Tf", "14 TL", "40 802 Td"]
    for idx, line in enumerate(lines[:52]):
        prefix = "" if idx == 0 else "T* "
        content_parts.append(f"{prefix}({_escape_pdf_text(line)}) Tj")
    content_parts.append("ET")
    stream_text = "\n".join(content_parts)
    stream_bytes = stream_text.encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1") + stream_bytes + b"\nendstream\nendobj\n",
    ]

    pdf_out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf_out))
        pdf_out.extend(obj)

    xref_pos = len(pdf_out)
    pdf_out.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    pdf_out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf_out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    pdf_out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )

    with open(pdf_path, "wb") as f:
        f.write(pdf_out)
    return pdf_path


def generer_rapport_pdf(projet: ProjetPV, chart_path: Optional[str] = None) -> str:
    os.makedirs(REPORTS_DIR, exist_ok=True)
    raw_name = str(getattr(projet, "nom_projet", "") or "Projet_PV")
    safe_name = "".join(c if c.isalnum() or c in "_-" else "_" for c in raw_name).strip("_") or "Projet_PV"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_path = os.path.join(REPORTS_DIR, f"Rapport_{safe_name}_{timestamp}.pdf")

    if not HAS_REPORTLAB:
        return _generer_pdf_natif(projet, pdf_path, chart_path=chart_path)

    doc = SimpleDocTemplate(
        pdf_path, pagesize=A4, rightMargin=34, leftMargin=34, topMargin=34, bottomMargin=34
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitlePV",
        parent=styles["Heading1"],
        fontSize=17,
        textColor=colors.HexColor("#0F2642"),
        spaceAfter=8,
    )
    h2_style = ParagraphStyle(
        "H2PV",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1E40AF"),
        spaceBefore=10,
        spaceAfter=5,
    )
    normal = styles["BodyText"]

    story = []
    if LOGO_PATH and os.path.exists(LOGO_PATH):
        try:
            story.append(RLImage(LOGO_PATH, width=140, height=45, kind="proportional"))
            story.append(Spacer(1, 6))
        except Exception:
            pass

    story.append(
        Paragraph(f"Étude Technico-Économique Photovoltaïque : {escape(raw_name)}", title_style)
    )
    story.append(
        Paragraph(
            f"<b>Client :</b> {escape(str(projet.client or '—'))} | "
            f"<b>Architecture :</b> {escape(str(projet.type_installation or '—'))} | "
            f"<b>Date :</b> {datetime.now().strftime('%d/%m/%Y')}",
            normal,
        )
    )
    story.append(Spacer(1, 8))

    m = projet.meteo
    ghi_list = list(getattr(m, "ghi_mensuel", None) or [])
    poa_list = list(getattr(m, "poa_mensuel", None) or [])
    ghi_moy = (sum(ghi_list) / len(ghi_list)) if ghi_list else 0.0
    poa_moy = (sum(poa_list) / len(poa_list)) if poa_list else 0.0

    story.append(Paragraph("1. Données Météorologiques & Implantation du Site", h2_style))
    meteo_data = [
        ["Paramètre", "Valeur", "Paramètre", "Valeur"],
        ["Localisation", f"{m.ville} ({m.pays})", "Source Météo", str(m.source or "—")],
        [
            "Coordonnées GPS",
            f"{float(m.latitude):.3f}°, {float(m.longitude):.3f}°",
            "Inclinaison / Azimut",
            f"{m.inclinaison_deg}° / {m.azimut_deg}°",
        ],
        [
            "GHI Moyen",
            f"{ghi_moy:.2f} kWh/m²/j",
            "POA Moyen (Incliné)",
            f"{poa_moy:.2f} kWh/m²/j",
        ],
        ["Temp. Min / Max", f"{m.temp_min_record}°C / {m.temp_max_record}°C", "Albédo Sol", f"{m.albedo}"],
    ]
    t_meteo = Table(meteo_data, colWidths=[115, 145, 125, 142])
    t_meteo.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2642")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ]
        )
    )
    story.append(t_meteo)

    resultats = getattr(projet, "resultats", None) or {}
    prod = resultats.get("production", {})
    eco = resultats.get("economie", {})
    cables = resultats.get("cables") or calculer_cables_et_chutes_tension(projet)
    dev = getattr(projet, "devise", "€") or "€"

    roi_str = _fmt_val(eco.get("roi_annees"), " ans")
    tri_str = _fmt_val(eco.get("tri_pct"), " %")

    story.append(Paragraph("2. Synthèse Énergétique, Câblage & Rentabilité", h2_style))
    synth_data = [
        ["Indicateur", "Valeur", "Indicateur", "Valeur"],
        [
            "Puissance PV",
            f"{float(projet.panneau.puissance_totale_kwc or 0.0):.2f} kWc ({projet.panneau.quantite} mod.)",
            "Production Annuelle",
            f"{float(prod.get('prod_annuelle_kwh', 0.0)):,.1f} kWh/an",
        ],
        [
            "Couverture / Auto.",
            f"{prod.get('taux_couverture_pct', 0)} % / {prod.get('taux_autoconsommation_pct', 0)} %",
            "CAPEX / OPEX",
            f"{float(eco.get('capex_total', 0.0)):,.0f} {dev} / {float(eco.get('opex_annuel', 0.0)):,.0f} {dev}/a",
        ],
        [
            "ROI / TRI",
            f"{roi_str} / {tri_str}",
            "VAN (25a) / LCOE",
            f"{float(eco.get('van_25_ans', 0.0)):,.0f} {dev} / {float(eco.get('lcoe', 0.0)):.4f} {dev}/kWh",
        ],
        [
            "Câble DC / Chute",
            f"{cables.get('section_dc_mm2')} mm² / {cables.get('chute_dc_pct')} %",
            "Câble AC / Chute",
            f"{cables.get('section_ac_mm2')} mm² / {cables.get('chute_ac_pct')} %",
        ],
    ]
    t_synth = Table(synth_data, colWidths=[115, 145, 125, 142])
    t_synth.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E40AF")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ]
        )
    )
    story.append(t_synth)

    bom = construire_nomenclature_bom(projet)
    story.append(Paragraph("3. Nomenclature Matérielle Prévisionnelle (BOM)", h2_style))
    bom_rows = [["Poste", "Désignation", "Qté", f"PU ({dev})", f"Total ({dev})"]]
    for item in bom:
        bom_rows.append(
            [
                item["poste"],
                item["designation"],
                str(item["quantite"]),
                f"{float(item['prix_unitaire']):,.2f}",
                f"{float(item['total']):,.2f}",
            ]
        )
    t_bom = Table(bom_rows, colWidths=[85, 235, 45, 75, 87])
    t_bom.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2642")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    story.append(t_bom)

    if chart_path and os.path.exists(chart_path):
        story.append(Paragraph("4. Courbes de Simulation", h2_style))
        story.append(RLImage(chart_path, width=515, height=195, kind="proportional"))

    doc.build(story)
    return pdf_path