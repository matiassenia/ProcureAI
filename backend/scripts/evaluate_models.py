"""Desde backend: python scripts/evaluate_models.py --provider simulated."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.application.quality import evaluate_dataset, export_csv, compare_runs
from app.infrastructure.config import Settings
from app.infrastructure.llm import make_llm_provider


def main():
    parser = argparse.ArgumentParser(description="Evaluación con ofertas ficticias versionadas")
    parser.add_argument("--provider", required=True, choices=["simulated", "openai"])
    parser.add_argument("--allow-external", action="store_true")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--case", action="append", dest="cases", help="IDs del corpus para smoke acotado; cambia el hash del subconjunto")
    args = parser.parse_args()
    settings = Settings()
    if (args.provider == "openai" or settings.langfuse_enabled) and not args.allow_external:
        parser.error("Las llamadas externas requieren autorización explícita --allow-external.")
    if args.provider == "openai" and (settings.llm_run_max_cost_usd is None
            or settings.llm_input_usd_per_million is None or settings.llm_output_usd_per_million is None):
        parser.error("OpenAI requiere LLM_RUN_MAX_COST_USD y tarifas explícitas.")
    result = evaluate_dataset(make_llm_provider(args.provider, settings), settings, case_ids=args.cases)
    if args.baseline:
        result["comparison"] = compare_runs(result, json.loads(args.baseline.read_text(encoding="utf-8")))
    settings.quality_results_path.mkdir(parents=True, exist_ok=True)
    target = settings.quality_results_path / result["id"]
    target.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    target.with_suffix(".csv").write_text(export_csv(result), encoding="utf-8", newline="")
    print(json.dumps({"id": result["id"], "simulated": result["simulated"], "summary": result["summary"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
