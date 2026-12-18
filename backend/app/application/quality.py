"""Benchmark reproducible. Oráculo versionado, sin inferir resultados esperados del parser."""
import csv
import io
import json
from hashlib import sha256
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import pymupdf
from pydantic import ValidationError

from app.application.ai_budget import ExecutionBudget
from app.application.errors import ProcessingError
from app.application.evidence import validate_candidate
from app.application.extraction import extract_with_retries
from app.application.llm_contracts import CandidateOffer
from app.infrastructure.observability import LangfuseMetadataObserver
from app.infrastructure.text_extraction import extract_text

DATASET = Path(__file__).resolve().parents[2] / "datasets" / "procurement-v1.json"
FIELDS = tuple(CandidateOffer.model_fields)


def materialize(case):
    if case["format"] == "txt":
        return case["pages"][0].encode(), "text/plain"
    with pymupdf.open() as doc:
        for text in case["pages"]:
            page = doc.new_page()
            if case.get("layout") == "columns":
                for index, line in enumerate(text.splitlines()):
                    page.draw_rect(pymupdf.Rect(35, 35 + index * 30, 540, 65 + index * 30))
                    page.insert_text((40, 50 + index * 30), line, fontsize=11)
            else:
                page.insert_text((40, 50), text, fontsize=11)
        if case["format"] == "scanned_pdf":
            with pymupdf.open() as scan:
                for page in doc:
                    target = scan.new_page()
                    target.insert_image(target.rect, pixmap=page.get_pixmap())
                return scan.tobytes(no_new_id=True), "application/pdf"
        return doc.tobytes(no_new_id=True), "application/pdf"


def ratio(n, d):
    return n / d if d else None


def evaluate_dataset(provider, settings, dataset_path=DATASET, case_ids=None):
    raw = dataset_path.read_bytes()
    dataset = json.loads(raw)
    if case_ids:
        selected = set(case_ids)
        if not selected <= {case["id"] for case in dataset["cases"]}:
            raise ValueError("El subconjunto contiene casos desconocidos.")
        dataset["cases"] = [case for case in dataset["cases"] if case["id"] in selected]
        raw = json.dumps(dataset, sort_keys=True, ensure_ascii=False).encode()
    run_id = str(uuid4())
    budget = ExecutionBudget(settings.llm_run_max_calls, settings.llm_run_max_tokens, settings.llm_run_max_cost_usd)
    rows = []
    seen_hashes = {}
    observer = LangfuseMetadataObserver(settings)
    for case in dataset["cases"]:
        started = perf_counter()
        attempts = []
        def record_attempt(item):
            attempts.append(item)
            observer.record(run_id, item)
        payload = None
        error = None
        pages = []
        data, mime = materialize(case)
        digest = sha256(data).hexdigest()
        duplicate = seen_hashes.get(digest)
        seen_hashes.setdefault(digest, case["id"])
        try:
            pages = extract_text(data, mime)
            payload = extract_with_retries(provider, pages, run_id=run_id, document_id=case["id"],
                max_retries=settings.llm_max_retries, record=record_attempt, budget=budget,
                input_price=settings.llm_input_usd_per_million, output_price=settings.llm_output_usd_per_million)
            CandidateOffer.model_validate(payload)
        except (ProcessingError, ValidationError) as exc:
            error = exc.code if isinstance(exc, ProcessingError) else "invalid_llm_response"
        valid = error is None
        fields = {}
        claimed = supported = missing = detected = invented = correct = 0
        for field in FIELDS:
            expected = case["expected"].get(field)
            actual = payload.get(field) if valid else None
            value = actual["value"] if actual else None
            match = valid and value == (expected[0] if expected else None)
            if valid and actual and expected and field in ("power", "price", "delivery_days", "warranty_months"):
                try:
                    match = Decimal(value) == Decimal(expected[0])
                except Exception:
                    match = False
            correct += int(match)
            missing += int(expected is None)
            detected += int(valid and expected is None and actual is None)
            invented += int(actual is not None and expected is None)
            evidence = False
            if actual:
                claimed += 1
                try:
                    validate_candidate({**dict.fromkeys(FIELDS), field: actual}, case["id"], case["id"], sha256(data).hexdigest(), pages)
                    evidence = True
                except ProcessingError:
                    pass
                supported += int(evidence)
            fields[field] = {"correct": bool(match), "evidence_valid": evidence,
                "expected_value": expected[0] if expected else None, "actual_value": value,
                "actual_page": actual["page"] if actual else None,
                "quote_sha256": sha256(actual["quote"].encode()).hexdigest() if actual else None}
        # Escaneados son resultados de ingestión, excluidos de las métricas de extracción.
        ingestion_only = "expected_error" in case
        rows.append({"document_id": case["id"], "document_sha256": sha256(data).hexdigest(),
            "duplicate_of": case.get("duplicate_of"), "error_code": error,
            "detected_duplicate_of": duplicate, "duplicate_correct": duplicate == case.get("duplicate_of"),
            "expected_error": case.get("expected_error"), "ingestion_only": ingestion_only,
            "ingestion_correct": error == case.get("expected_error") if ingestion_only else error is None,
            "fields": fields, "correct": correct, "field_count": len(FIELDS), "claimed": claimed,
            "supported": supported, "missing": missing, "detected_missing": detected, "invented": invented,
            "structurally_invalid": error == "invalid_llm_response", "latency_ms": round((perf_counter()-started)*1000, 3),
            "attempts": attempts,
            "input_tokens": sum(a["input_tokens"] for a in attempts) if attempts and all(a["input_tokens"] is not None for a in attempts) else None,
            "output_tokens": sum(a["output_tokens"] for a in attempts) if attempts and all(a["output_tokens"] is not None for a in attempts) else None,
            "cost_usd": str(sum((Decimal(a["estimated_cost_usd"]) for a in attempts), Decimal(0))) if attempts and all(a["estimated_cost_usd"] is not None for a in attempts) else None})
    scored = [r for r in rows if not r["ingestion_only"]]
    total = lambda key: sum(r[key] for r in scored)
    summary = {"field_accuracy": ratio(total("correct"), total("field_count")),
        "evidence_precision": ratio(total("supported"), total("claimed")),
        "missing_detection": ratio(total("detected_missing"), total("missing")),
        "hallucination_rate": ratio(total("invented"), total("missing")),
        "invalid_response_rate": ratio(total("structurally_invalid"), len(scored)),
        "failed_document_rate": ratio(sum(r["error_code"] is not None for r in scored), len(scored)),
        "ingestion_accuracy": ratio(sum(r["ingestion_correct"] for r in rows if r["ingestion_only"]), sum(r["ingestion_only"] for r in rows)),
        "duplicate_accuracy": ratio(sum(r["duplicate_correct"] for r in rows), len(rows)),
        "mean_latency_ms": sum(r["latency_ms"] for r in rows) / len(rows) if rows else None,
        "by_field": {f: ratio(sum(r["fields"][f]["correct"] for r in scored), len(scored)) for f in FIELDS}}
    attempts = [attempt for row in rows for attempt in row["attempts"]]
    for key in ("input_tokens", "output_tokens"):
        summary[key] = sum(a[key] for a in attempts) if attempts and all(a[key] is not None for a in attempts) and not provider.simulated else None
    known_cost = attempts and all(a["estimated_cost_usd"] is not None for a in attempts) and not provider.simulated
    cost = sum((Decimal(a["estimated_cost_usd"]) for a in attempts), Decimal(0)) if known_cost else None
    summary["estimated_cost_usd"] = str(cost) if cost is not None else None
    summary["mean_cost_per_document_usd"] = str(cost / len(scored)) if cost is not None and scored else None
    summary["real_calls"] = sum(a["real_calls"] for a in attempts)
    observer.record(run_id, {"provider": provider.name, "model": provider.model, "simulated": provider.simulated,
        "prompt_version": getattr(provider, "prompt_version", "unversioned"), "dataset_version": dataset["version"],
        "field_accuracy": summary["field_accuracy"], "evidence_precision": summary["evidence_precision"]})
    return {"schema_version": 1, "id": run_id, "dataset_version": dataset["version"], "dataset_sha256": sha256(raw).hexdigest(),
        "provider": provider.name, "model": provider.model, "simulated": provider.simulated,
        "resolved_models": sorted({a["resolved_model"] for a in attempts if a.get("resolved_model")}),
        "prompt_version": getattr(provider, "prompt_version", "unversioned"),
        "configuration": {"max_tokens": settings.llm_max_tokens, "max_retries": settings.llm_max_retries,
            "timeout_seconds": settings.llm_timeout_seconds, "max_calls": budget.max_calls,
            "max_reserved_tokens": budget.max_tokens, "max_cost_usd": str(budget.max_cost) if budget.max_cost is not None else None,
            "input_usd_per_million": str(settings.llm_input_usd_per_million) if settings.llm_input_usd_per_million is not None else None,
            "output_usd_per_million": str(settings.llm_output_usd_per_million) if settings.llm_output_usd_per_million is not None else None},
        "budget_reservations": {"calls": budget.calls, "tokens": budget.reserved_tokens, "cost_usd": str(budget.reserved_cost)},
        "summary": summary, "documents": rows}


def compare_runs(current, baseline):
    if current["dataset_sha256"] != baseline["dataset_sha256"] or current["simulated"] != baseline["simulated"]:
        raise ValueError("Solo se comparan el mismo dataset y la misma clase real/simulada.")
    regressions = []
    before = {r["document_id"]: r for r in baseline["documents"]}
    for row in current["documents"]:
        for field in FIELDS:
            if before[row["document_id"]]["fields"][field]["correct"] and not row["fields"][field]["correct"]:
                regressions.append({"document_id": row["document_id"], "field": field})
    deltas = {key: current["summary"][key] - value for key, value in baseline["summary"].items()
              if isinstance(value, (int, float)) and isinstance(current["summary"].get(key), (int, float))}
    return {"baseline": baseline["id"], "baseline_prompt_version": baseline["prompt_version"],
            "current_prompt_version": current["prompt_version"], "regressions": regressions, "metric_deltas": deltas}


def export_csv(result):
    output = io.StringIO()
    keys = ["document_id", "error_code", "correct", "field_count", "claimed", "supported", "invented", "latency_ms", "input_tokens", "output_tokens", "cost_usd"]
    metadata = {key: result[key] for key in ("provider", "model", "prompt_version", "dataset_version", "dataset_sha256", "simulated")}
    metadata["requested_model"] = result["model"]
    metadata["configuration"] = json.dumps(result["configuration"], sort_keys=True)
    keys = [*metadata, "resolved_models", *keys]
    writer = csv.DictWriter(output, fieldnames=keys, extrasaction="ignore")
    writer.writeheader()
    writer.writerows({**metadata, **row, "resolved_models": json.dumps(sorted({a["resolved_model"] for a in row["attempts"] if a.get("resolved_model")}))}
                     for row in result["documents"])
    return output.getvalue()
