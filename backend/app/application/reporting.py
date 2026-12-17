from app.application.analysis_contracts import AnalysisResult, DraftQuery
from app.domain.evaluation import FIELD_LABELS

STATUS_LABELS = {"eligible": "Cumple", "ineligible": "No cumple", "clarification_required": "Requiere aclaración"}


def build_report(result: AnalysisResult) -> dict:
    evaluation = result.evaluation
    recommendation = evaluation.recommended_offer_id
    explanation = (
        f"Se recomienda revisar {recommendation}: tiene el menor precio USD entre las ofertas "
        "técnicamente elegibles, con moneda comparable y no duplicadas. En empate se utiliza "
        "el plazo declarado. La recomendación no es una adjudicación."
        if recommendation else "No hay ofertas técnicamente elegibles con precio comparable y no duplicadas."
    )
    advantages = []
    if recommendation:
        winner = next(offer for offer in result.offers if offer.id == recommendation)
        winner_result = next(item for item in evaluation.results if item.offer_id == recommendation)
        for item in evaluation.results:
            if not item.comparable or item.offer_id == recommendation:
                continue
            other = next(offer for offer in result.offers if offer.id == item.offer_id)
            if winner_result.normalized_price_usd < item.normalized_price_usd:
                advantages.append(f"{recommendation} cuesta USD {winner_result.normalized_price_usd}, menos que {other.id} (USD {item.normalized_price_usd}).")
            if winner.delivery_days and other.delivery_days and winner.delivery_days.value < other.delivery_days.value:
                advantages.append(f"{recommendation} entrega en {winner.delivery_days.value} días, menos que {other.id} ({other.delivery_days.value} días).")
    return {
        "title": "Reporte comparativo de ofertas — pendiente de revisión humana",
        "mode": result.mode, "human_review_required": True, "rules_version": evaluation.rules_version,
        "recommendation_reason": explanation, "comparison": result.model_dump(mode="json"),
        "commercial_advantages": advantages,
    }


def render_report(report: dict) -> str:
    result = AnalysisResult.model_validate(report["comparison"])
    requirement = result.requirement
    lines = [report["title"], f"Modo de extracción: {result.mode}",
             f"Requisito: al menos {requirement.minimum_power} {requirement.unit} {requirement.rating}",
             f"Fuente del requisito: {requirement.source.document_id}: {requirement.source.quote}",
             report["recommendation_reason"], "", "TIPOS DE CAMBIO EXPLÍCITOS"]
    lines[5:5] = report["commercial_advantages"]
    for rate in result.exchange_rates:
        lines.append(f"1 {rate.currency} = {rate.usd_per_unit} USD; fuente {rate.source.document_id}, pág. {rate.source.page}: {rate.source.quote}")
    lines.append("USD es la moneda base (factor 1).")
    by_id = {offer.id: offer for offer in result.offers}
    docs = {doc.id: doc for doc in result.documents}
    for item in result.evaluation.results:
        offer = by_id[item.offer_id]
        doc = docs[offer.document_id]
        lines.extend(["", f"OFERTA {offer.id} — {doc.original_name}", f"SHA-256: {doc.sha256}",
                      f"Elegibilidad: {STATUS_LABELS[item.technical_status]}",
                      f"Precio normalizado USD: {item.normalized_price_usd if item.normalized_price_usd is not None else 'No comparable'}",
                      f"Duplicado de: {item.duplicate_of or 'No detectado'}",
                      f"Incluida en comparación: {'Sí' if item.comparable else 'No'}"])
        for reason in item.reasons:
            lines.append(f"- {reason}")
        for field, label in FIELD_LABELS.items():
            value = getattr(offer, field)
            if value is None:
                lines.append(f"{label}: No indicado")
            else:
                source = value.source
                if source is None:
                    lines.append(f"{label}: {value.value}; aportado manualmente, sin evidencia documental")
                    continue
                lines.append(f"  Procedencia: {value.origin}")
                lines.append(f"{label}: {value.value}; {source.document_id}, pág. {source.page}; cita: {source.quote}")
                if source.location:
                    lines.append(f"  Ubicación: caracteres {source.location.char_start}:{source.location.char_end}; cajas PDF {source.location.bounding_boxes}")
    lines.extend(["", "Orden por precio/plazo: " + " → ".join(result.evaluation.ranking),
                  "Ninguna adjudicación ni comunicación enviada. Revisión humana obligatoria."])
    return "\n".join(lines)


def build_drafts(result: AnalysisResult) -> list[DraftQuery]:
    drafts = []
    for item in result.evaluation.results:
        if item.duplicate_of:
            continue
        offer = next(offer for offer in result.offers if offer.id == item.offer_id)
        questions = []
        if item.technical_status == "clarification_required":
            questions.append(
                f"Confirmen la potencia disponible en {result.requirement.unit} bajo régimen "
                f"{result.requirement.rating} y aporten ficha técnica que permita comprobar el mínimo "
                f"de {result.requirement.minimum_power} {result.requirement.unit}. "
                "No se presume equivalencia entre kW/kVA ni COP/PRP."
            )
        if offer.warranty_months is None:
            questions.append("Indiquen la duración de la garantía en meses y sus condiciones; no consta en la oferta recibida.")
        if questions:
            drafts.append(DraftQuery(
                offer_id=offer.id, document_id=offer.document_id,
                subject=f"Solicitud de aclaración — oferta {offer.id}",
                body=f"Borrador para revisión humana. Referencia: oferta {offer.id}.\n\n" + "\n\n".join(questions)
                     + "\n\nEste borrador no ha sido enviado.",
            ))
    return drafts
