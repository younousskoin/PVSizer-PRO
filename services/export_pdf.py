"""Générateur de rapport technique & économique PDF (ReportLab ou PDF natif si absent)."""
import os
from datetime import datetime
from typing import Optional
from models.projet import ProjetPV
from config.settings import REPORTS_DIR, LOGO_PATH
from services.ingenierie_pro import construire_nomenclature_bom, calculer_cables_et_chutes_tension

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


def _escape_pdf_text(text: str) -> str:
    ascii_text = text.encode("latin-1", errors="replace").decode("latin-1")
    return ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _generer_pdf_natif(projet: ProjetPV, pdf_path: str, chart_path: Optional[str] = None) -> str:
    """Génère un PDF A4 valide sans dépendance externe lorsque reportlab n'est pas installé."""
    prod = projet.resultats.get("production", {})
    eco = projet.resultats.get("economie", {})
    cables = projet.resultats.get("cables") or calculer_cables_et_chutes_tension(projet)
    dev = projet.devise

    lines = [
        f"NOTE TECHNIQUE & ECONOMIQUE PV : {projet.nom_projet}",
        f"Client : {projet.client} | Architecture : {projet.type_installation} | Date : {datetime.now().strftime('%d/%m/%Y')}",
        "-" * 82,
        "1. SITE & METEOROLOGIE",
        f"Site : {projet.meteo.ville} ({projet.meteo.pays}) | GPS : {projet.meteo.latitude:.3f}, {projet.meteo.longitude:.3f}",
        f"Inclinaison / Azimut : {projet.meteo.inclinaison_deg} deg / {projet.meteo.azimut_deg} deg | Albedo : {projet.meteo.albedo}",
        "-" * 82,
        "2. DIMENSIONNEMENT & BILAN ENERGETIQUE",
        f"Champ PV : {projet.panneau.puissance_totale_kwc:.2f} kWc ({projet.panneau.quantite} x {projet.panneau.modele})",
        f"Onduleur : {projet.onduleur.puissance_totale_kw:.2f} kW ({projet.onduleur.quantite} x {projet.onduleur.modele})",
        f"Batterie : {projet.batterie.capacite_totale_kwh:.2f} kWh total / {projet.batterie.capacite_utile_kwh:.2f} kWh utile",
        f"Production annuelle : {prod.get('prod_annuelle_kwh', 0):,.1f} kWh/an | Conso : {prod.get('conso_annuelle_kwh', 0):,.1f} kWh/an",
        f"Couverture : {prod.get('taux_couverture_pct', 0)} % | Autoconsommation : {prod.get('taux_autoconsommation_pct', 0)} %",
        "-" * 82,
        "3. CABLES & CHUTES DE TENSION",
        f"Liaison DC : {cables.get('section_dc_mm2')} mm2 ({cables.get('materiau')}) -> chute {cables.get('chute_dc_pct')} %",
        f"Liaison AC ({cables.get('regime_ac')}) : {cables.get('section_ac_mm2')} mm2 -> chute {cables.get('chute_ac_pct')} %",
        "-" * 82,
        "4. RENTABILITE & IMPACT ENVIRONNEMENTAL (25 ANS)",
        f"CAPEX : {eco.get('capex_total', 0):,.0f} {dev} | OPEX/an : {eco.get('opex_annuel', 0):,.0f} {dev}",
        f"ROI : {eco.get('roi_annees', 'N/A')} ans | VAN 25a : {eco.get('van_25_ans', 0):,.0f} {dev} | TRI : {eco.get('tri_pct', 'N/A')} % | LCOE : {eco.get('lcoe', 0):.4f} {dev}/kWh",
        f"CO2 evite : {eco.get('co2_evite_tonnes_an', 0)} t/an ({eco.get('co2_evite_25_ans', 0)} t sur 25 ans)",
    ]

    if chart_path and os.path.exists(chart_path):
        lines.extend(["-" * 82, f"Graphique de reference : {chart_path}"])

    content_parts = ["BT", "/F1 10 Tf", "14 TL", "40 802 Td"]
    for idx, line in enumerate(lines[:52]):
        prefix = "" if idx == 0 else "T* "
        content_parts.append(f"{prefix}({_escape_pdf_text(line)}) Tj")
    content_parts.append("ET")
    stream_text = chr(10).join(content_parts)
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


def generer_rapport_pdf(projet: ProjetPV, chart_path: str = None) -> str:
    os.makedirs(REPORTS_DIR, exist_ok=True)
    safe_name = "".join(c if c.isalnum() or c in "_-" else "_" for c in projet.nom_projet)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_path = os.path.join(REPORTS_DIR, f"Rapport_{safe_name}_{timestamp}.pdf")

    if not HAS_REPORTLAB:
        return _generer_pdf_natif(projet, pdf_path, chart_path=chart_path)

    doc = SimpleDocTemplate(pdf_path, pagesize=A4, rightMargin=34, leftMargin=34, topMargin=34, bottomMargin=34)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitlePV", parent=styles["Heading1"], fontSize=17, textColor=colors.HexColor("#0F2642"), spaceAfter=8)
    h2_style = ParagraphStyle("H2PV", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1E40AF"), spaceBefore=10, spaceAfter=5)
    normal = styles["BodyText"]

    story = []
    if os.path.exists(LOGO_PATH):
        try:
            story.append(RLImage(LOGO_PATH, width=140, height=45))
            story.append(Spacer(1, 6))
        except Exception:
            pass

    story.append(Paragraph(f"Étude Technico-Économique Photovoltaïque : {projet.nom_projet}", title_style))
    story.append(Paragraph(f"<b>Client :</b> {projet.client} | <b>Architecture :</b> {projet.type_installation} | <b>Date :</b> {datetime.now().strftime('%d/%m/%Y')}", normal))
    story.append(Spacer(1, 8))

    m = projet.meteo
    story.append(Paragraph("1. Données Météorologiques & Implantation du Site", h2_style))
    meteo_data = [
        ["Paramètre", "Valeur", "Paramètre", "Valeur"],
        ["Localisation", f"{m.ville} ({m.pays})", "Source Météo", m.source],
        ["Coordonnées GPS", f"{m.latitude:.3f}°, {m.longitude:.3f}°", "Inclinaison / Azimut", f"{m.inclinaison_deg}° / {m.azimut_deg}°"],
        ["GHI Moyen", f"{sum(m.ghi_mensuel)/12:.2f} kWh/m²/j", "POA Moyen (Incliné)", f"{sum(m.poa_mensuel)/12:.2f} kWh/m²/j"],
        ["Temp. Min / Max", f"{m.temp_min_record}°C / {m.temp_max_record}°C", "Albédo Sol", f"{m.albedo}"],
    ]
    t_meteo = Table(meteo_data, colWidths=[115, 145, 125, 142])
    t_meteo.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2642")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
    ]))
    story.append(t_meteo)

    prod = projet.resultats.get("production", {})
    eco = projet.resultats.get("economie", {})
    cables = projet.resultats.get("cables") or calculer_cables_et_chutes_tension(projet)
    dev = projet.devise

    story.append(Paragraph("2. Synthèse Énergétique, Câblage & Rentabilité", h2_style))
    synth_data = [
        ["Indicateur", "Valeur", "Indicateur", "Valeur"],
        ["Puissance PV", f"{projet.panneau.puissance_totale_kwc:.2f} kWc ({projet.panneau.quantite} mod.)", "Production Annuelle", f"{prod.get('prod_annuelle_kwh', 0):,.1f} kWh/an"],
        ["Couverture / Auto.", f"{prod.get('taux_couverture_pct', 0)} % / {prod.get('taux_autoconsommation_pct', 0)} %", "CAPEX / OPEX", f"{eco.get('capex_total', 0):,.0f} {dev} / {eco.get('opex_annuel', 0):,.0f} {dev}/a"],
        ["ROI / TRI", f"{eco.get('roi_annees', 'N/A')} ans / {eco.get('tri_pct', 'N/A')} %", "VAN (25a) / LCOE", f"{eco.get('van_25_ans', 0):,.0f} {dev} / {eco.get('lcoe', 0):.4f} {dev}/kWh"],
        ["Câble DC / Chute", f"{cables.get('section_dc_mm2')} mm² / {cables.get('chute_dc_pct')} %", "Câble AC / Chute", f"{cables.get('section_ac_mm2')} mm² / {cables.get('chute_ac_pct')} %"],
    ]
    t_synth = Table(synth_data, colWidths=[115, 145, 125, 142])
    t_synth.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E40AF")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
    ]))
    story.append(t_synth)

    bom = construire_nomenclature_bom(projet)
    story.append(Paragraph("3. Nomenclature Matérielle Prévisionnelle (BOM)", h2_style))
    bom_rows = [["Poste", "Désignation", "Qté", f"PU ({dev})", f"Total ({dev})"]]
    for item in bom:
        bom_rows.append([
            item["poste"],
            item["designation"],
            str(item["quantite"]),
            f"{item['prix_unitaire']:,.2f}",
            f"{item['total']:,.2f}",
        ])
    t_bom = Table(bom_rows, colWidths=[85, 235, 45, 75, 87])
    t_bom.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2642")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t_bom)

    if chart_path and os.path.exists(chart_path):
        story.append(Paragraph("4. Courbes de Simulation", h2_style))
        story.append(RLImage(chart_path, width=515, height=195))

    doc.build(story)
    return pdf_path
