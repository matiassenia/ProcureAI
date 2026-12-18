from decimal import Decimal, ROUND_HALF_UP, localcontext
from time import perf_counter, sleep
from typing import Callable
from uuid import uuid4

from app.application.errors import ProcessingError
from app.application.ports import LLMProvider


def extract_with_retries(provider: LLMProvider, pages, *, run_id: str, document_id: str,
                         max_retries: int, record: Callable[[dict], None],
                         input_price: Decimal | None = None, output_price: Decimal | None = None,
                          sleeper=sleep, before=None):
    for attempt in range(max_retries + 1):
        started = perf_counter()
        response = None
        error = None
        call_id = str(uuid4())
        if before:
            before({"call_id": call_id, "run_id": run_id, "document_id": document_id,
                    "provider": provider.name, "model": provider.model, "simulated": provider.simulated,
                    "real_calls": 0 if provider.simulated else 1, "attempt": attempt + 1, "retry": attempt > 0,
                    "latency_ms": 0, "input_tokens": None, "output_tokens": None,
                    "estimated_cost_usd": None, "error_code": None, "outcome": "started"})
        try:
            response = provider.extract(pages)
        except ProcessingError as exc:
            error = exc
        except Exception as exc:
            error = ProcessingError("llm_provider_error", "Fallo inesperado del adaptador LLM.")
            error.__cause__ = exc
        cost = None
        if (response and not provider.simulated and response.input_tokens is not None
                and response.output_tokens is not None and input_price is not None and output_price is not None):
            with localcontext() as context:
                context.prec = 50
                cost = ((Decimal(response.input_tokens) * input_price + Decimal(response.output_tokens) * output_price)
                        / Decimal("1000000")).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
        record({
            "call_id": call_id, "outcome": "failed" if error else "completed",
            "run_id": run_id, "document_id": document_id,
            "provider": provider.name, "model": response.model if response else provider.model,
            "simulated": provider.simulated, "real_calls": 0 if provider.simulated else 1,
            "attempt": attempt + 1, "retry": attempt > 0,
            "latency_ms": round((perf_counter() - started) * 1000, 3),
            "input_tokens": response.input_tokens if response and not provider.simulated else None,
            "output_tokens": response.output_tokens if response and not provider.simulated else None,
            "estimated_cost_usd": str(cost) if cost is not None else None,
            "error_code": error.code if error else None,
        })
        if error is None:
            return response.payload
        if not error.retryable or attempt == max_retries:
            raise error
        sleeper(min(2.0, 0.25 * (2 ** attempt)))
