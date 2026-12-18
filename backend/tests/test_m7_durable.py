"""Regresión de integración M7 sobre checkpoints, fencing y presupuestos M6."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from app.application.analyses import run_analysis
from app.application.jobs import claim, enqueue
from app.infrastructure.llm import SimulatedLLMProvider
from app.infrastructure.models import AnalysisRecord, AnalysisVersionRecord, JobRecord
from tests.test_m6_operations import operational_database, seed_analysis


@pytest.mark.integration
@pytest.mark.parametrize("limit", ["calls", "tokens", "cost"])
def test_interrupted_reservation_survives_recovery_without_repeating_checkpoint(operational_database, limit):
    engine, settings = operational_database
    settings.llm_run_max_calls = 2 if limit == "calls" else 12
    if limit == "cost":
        from decimal import Decimal
        settings.llm_input_usd_per_million = Decimal("1")
        settings.llm_output_usd_per_million = Decimal("1")
    run_id = seed_analysis(engine, settings, count=2)

    class Interrupted(BaseException):
        pass

    class Controlled(SimulatedLLMProvider):
        # Adaptador controlado: prueba intenciones reales sin red ni credenciales.
        simulated = False
        max_tokens = 256
        calls = 0

        def extract(self, pages):
            self.calls += 1
            with Session(engine) as probe:
                metric = probe.get(AnalysisRecord, run_id).metrics[-1]
                assert metric["outcome"] == "started"
                assert metric["reserved_tokens"] > 0
                assert metric["input_tokens"] is None
            if self.calls == 2:
                raise Interrupted()
            return super().extract(pages)

    provider = Controlled()
    with Session(engine) as session:
        enqueue(session, run_id)
        _, token = claim(session, settings)
        with pytest.raises(Interrupted):
            run_analysis(session, run_id, settings, provider=provider, job_token=token)
    with Session(engine) as session:
        attempts = session.get(AnalysisRecord, run_id).metrics
        if limit == "tokens":
            settings.llm_run_max_tokens = sum(item["reserved_tokens"] for item in attempts)
        elif limit == "cost":
            settings.llm_run_max_cost_usd = sum(Decimal(item["reserved_cost_usd"]) for item in attempts)
        job = session.get(JobRecord, run_id)
        assert len(job.checkpoint["candidates"]) == 1
        job.lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
        session.commit()
        _, new_token = claim(session, settings)
        assert new_token != token
        result = run_analysis(session, run_id, settings, provider=provider, job_token=new_token)
        assert result.status == "failed"
        assert result.error["code"] == "llm_budget_exceeded"
        assert provider.calls == 2
        assert len(result.metrics) == 2
        assert result.metrics[-1]["outcome"] == "started"
        assert result.metrics[-1]["estimated_cost_usd"] is None
        assert len(session.get(JobRecord, run_id).checkpoint["candidates"]) == 1
        assert session.query(AnalysisVersionRecord).filter_by(analysis_id=run_id).count() == 0
