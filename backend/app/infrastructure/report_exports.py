"""Artefactos de presentación de snapshots validados; sin extracción ni reevaluación."""
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO
from copy import copy
import json
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from app.application.analysis_contracts import AnalysisResult
from app.domain.evaluation import FIELD_LABELS
from app.application.reporting import STATUS_LABELS


def report_sections(report, context):
    result = AnalysisResult.model_validate(report["comparison"])
    requirement = result.requirement
    summary = [["Concepto", "Detalle"],
        ["Requisición", context["requisition"]], ["Análisis", context["run_id"]],
        ["Versión de evaluación", report["evaluation_version"]],
        ["Vigencia", "Actual" if report["is_current"] else "HISTÓRICA / OBSOLETA"],
        ["Fecha de generación UTC", context["generated_at"]], ["Versión del informe", "M6.1"],
        ["Reglas", result.evaluation.rules_version], ["Estado de revisión", context["review_state"]],
        ["Fuente del requisito", f"{requirement.source.origin} · {requirement.source.document_id}, p. {requirement.source.page}: {requirement.source.quote}"],
        ["Resumen ejecutivo", report["recommendation_reason"]],
        ["Recomendación", result.evaluation.recommended_offer_id or "Sin ofertas comparables"],
        ["Moneda base", "USD"], ["Tipo USD/USD", Decimal("1")]]
    summary += [[f"Tipo {rate.currency}/USD", rate.usd_per_unit] for rate in result.exchange_rates]
    summary += [["Fuente del cambio", f"{rate.source.document_id}, p. {rate.source.page}: {rate.source.quote}"] for rate in result.exchange_rates]
    summary += [["Ventaja comercial", advantage] for advantage in report["commercial_advantages"]]
    comparison = [["Oferta", "Documento", "Precio original", "Moneda", "Precio USD", "Entrega días", "Garantía meses", "Estado técnico", "Duplicado de", "Importe original exacto", "Importe USD exacto"]]
    technical = [["Oferta", "Potencia", "Unidad", "Régimen", "Requisito", "Justificación"]]
    evidence = [["Oferta", "Campo", "Valor", "Procedencia", "Documento", "Página", "Cita", "Ubicación / OCR"]]
    missing = [["Oferta", "Campo ausente"]]
    for evaluated in result.evaluation.results:
        offer = next(o for o in result.offers if o.id == evaluated.offer_id)
        value = lambda field: getattr(offer, field).value if getattr(offer, field) is not None else None
        comparison.append([offer.id, offer.document_id, value("price"), value("currency"), evaluated.normalized_price_usd,
                           value("delivery_days"), value("warranty_months"), STATUS_LABELS[evaluated.technical_status], evaluated.duplicate_of,
                           str(value("price")) if value("price") is not None else None,
                           str(evaluated.normalized_price_usd) if evaluated.normalized_price_usd is not None else None])
        technical.append([offer.id, value("power"), value("unit"), value("rating"),
            f"≥ {requirement.minimum_power} {requirement.unit} {requirement.rating}", "; ".join(evaluated.reasons)])
        doc = next(d for d in result.documents if d.id == offer.document_id)
        for field, label in FIELD_LABELS.items():
            sourced = getattr(offer, field)
            if sourced is None:
                missing.append([offer.id, label])
                continue
            source = sourced.source
            page = next((p for p in doc.pages if source and p.number == source.page), None)
            location = str(source.location.model_dump()) if source and source.location else ""
            if page:
                location += f"; texto {page.origin}; confianza {page.confidence}; {'; '.join(page.quality_warnings)}"
            evidence.append([offer.id, label, sourced.value, sourced.origin, source.document_id if source else None,
                             source.page if source else None, source.quote if source else "Sin evidencia documental", location])
    decisions = [["Fecha UTC", "Versión", "Revisión", "Actor", "Tipo", "Estado", "Motivo", "Cambios"]]
    decisions += [[r["created_at"], r["evaluation_version"], r["revision"], r["actor"], r["kind"], r["state"], r["reason"], json.dumps(r.get("changes", {}), ensure_ascii=False)] for r in context["decisions"]]
    return {"Resumen": summary, "Comparación de ofertas": comparison, "Requisitos técnicos": technical,
            "Evidencias": evidence, "Datos faltantes": missing, "Historial de decisiones": decisions}


def excel_report(report, context):
    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, rows in report_sections(report, context).items():
        sheet = workbook.create_sheet(name)
        for row in rows:
            sheet.append([ILLEGAL_CHARACTERS_RE.sub("\ufffd", value) if isinstance(value, str) else value for value in row])
            for cell in sheet[sheet.max_row]:
                # Tipo string explícito incluso para '=', '+', '-', '@', tabs y CR iniciales.
                # No se altera el texto documental ni se permite que openpyxl cree fórmulas.
                if isinstance(cell.value, str):
                    cell.data_type = "s"
                if isinstance(cell.value, Decimal):
                    cell.number_format = '#,##0.00########'
                alignment = copy(cell.alignment)
                alignment.wrap_text, alignment.vertical = True, "top"
                cell.alignment = alignment
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="134E4A")
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for index in range(1, sheet.max_column + 1):
            sheet.column_dimensions[get_column_letter(index)].width = 48 if name == "Resumen" or index > 5 else 22
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
        sheet.page_setup.fitToWidth = 1
        sheet.print_title_rows = "1:1"
    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def pdf_report(report, context):
    stream = BytesIO()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Cell", fontName="Helvetica", fontSize=7, leading=10, alignment=TA_LEFT, splitLongWords=True))
    story = [Paragraph("ProcureAI · Informe de evaluación", styles["Title"]),
             Paragraph("Revisión humana obligatoria · Sin adjudicación ni comunicaciones automáticas", styles["Normal"]), Spacer(1, 14)]
    def cell(value):
        return Paragraph(escape("—" if value is None else str(value)).replace("\n", "<br/>"), styles["Cell"])
    for title, rows in report_sections(report, context).items():
        story.extend([Paragraph(title, styles["Heading2"]), Spacer(1, 6)])
        # Evidencias en fichas para conservar citas largas legibles sin columnas microscópicas.
        if title == "Evidencias":
            for row in rows[1:]:
                for label, value in zip(rows[0], row):
                    story.append(cell(f"{label}: {value if value is not None else 'No indicado'}"))
                story.append(Spacer(1, 10))
        else:
            # Las columnas exactas complementan la precisión limitada de Excel, no la tabla PDF.
            if title == "Comparación de ofertas":
                rows = [row[:9] for row in rows]
            width = (landscape(A4)[0] - 72) / len(rows[0])
            table = Table([[cell(v) for v in row] for row in rows], colWidths=[width] * len(rows[0]), repeatRows=1,
                          splitByRow=1, splitInRow=1)
            table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d5eee9")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), .3, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
            story.append(table)
        story.append(Spacer(1, 12))
    def footer(canvas, document):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(36, 20, f"ProcureAI M6.1 · v{report['evaluation_version']} · {context['generated_at']} · Página {document.page}")
    SimpleDocTemplate(stream, pagesize=landscape(A4), leftMargin=36, rightMargin=36, topMargin=36,
                      bottomMargin=36, title="ProcureAI — Evaluación de ofertas").build(story, onFirstPage=footer, onLaterPages=footer)
    return stream.getvalue()
