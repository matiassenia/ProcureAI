from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.application.errors import ProcessingError
from app.infrastructure.models import AnalysisRecord, JobRecord


def event(name, **values):
    return {"event": name, "at": datetime.now(timezone.utc).isoformat(), **values}


def enqueue(session, run_id, *, retry=False, max_attempts=3):
    job = session.scalar(select(JobRecord).where(JobRecord.analysis_id == run_id).with_for_update())
    analysis = session.scalar(select(AnalysisRecord).where(AnalysisRecord.id == run_id).with_for_update())
    if analysis is None:
        raise ProcessingError("analysis_not_found", "Análisis no encontrado.")
    if retry:
        if not job or job.status != "failed" or job.attempts >= max_attempts:
            raise ProcessingError("review_conflict", "No hay reintentos autorizados disponibles.")
        job.status = "pending"
        job.history = [*job.history, event("retry_authorized", user_id=str(session.info.get("user_id", "")))]
        analysis.status, analysis.error = "queued", None
    elif job is None and analysis.status == "queued":
        job = JobRecord(analysis_id=run_id, status="pending", checkpoint={}, history=[event("queued")],
                        requested_by=session.info.get("user_id"))
        session.add(job)
    session.commit()
    return analysis


def cancel(session, run_id):
    # Orden de locks: trabajo antes de análisis, igual que el worker.
    job = session.scalar(select(JobRecord).where(JobRecord.analysis_id == run_id).with_for_update())
    analysis = session.scalar(select(AnalysisRecord).where(AnalysisRecord.id == run_id).with_for_update())
    if not job and analysis and analysis.status == "queued":
        job = JobRecord(analysis_id=run_id, status="pending", checkpoint={}, history=[], requested_by=session.info.get("user_id"))
        session.add(job)
    if not job or job.status not in ("pending", "processing"):
        raise ProcessingError("review_conflict", "El trabajo ya es terminal o no está encolado.")
    job.status, job.token = "cancelled", None
    job.history = [*job.history, event("cancelled", user_id=str(session.info.get("user_id", "")))]
    analysis.status, analysis.result, analysis.report, analysis.drafts = "cancelled", None, None, []
    session.commit()
    return analysis


def claim(session, settings):
    now = datetime.now(timezone.utc)
    job = session.scalar(select(JobRecord).where(or_(JobRecord.status == "pending",
        (JobRecord.status == "processing") & (JobRecord.lease_until < now)))
        .order_by(JobRecord.analysis_id).with_for_update(skip_locked=True).limit(1))
    if job is None:
        session.rollback()
        return None
    analysis = session.get(AnalysisRecord, job.analysis_id)
    if analysis.status == "pending_human_review":
        job.status = "completed"
        session.commit()
        return None
    if job.attempts >= settings.worker_max_attempts:
        job.status, analysis.status = "failed", "failed"
        analysis.result, analysis.report, analysis.drafts = None, None, []
        analysis.error = {"code": "worker_attempt_limit", "message": "Se agotaron los intentos de recuperación.", "node": "worker", "at": now.isoformat()}
        job.history = [*job.history, event("attempt_limit")]
        session.commit()
        return None
    job.attempts += 1
    job.token, job.status = uuid4(), "processing"
    job.lease_until = now + timedelta(seconds=settings.worker_lease_seconds)
    job.history = [*job.history, event("claimed", attempt=job.attempts)]
    analysis.status, analysis.error = "queued", None
    analysis.result, analysis.report, analysis.drafts = None, None, []
    session.commit()
    return job.analysis_id, job.token


class LeaseLost(BaseException):
    """Debe abortar el grafo, nunca convertir fencing en un fallo publicable."""


def renew_lease(session, run_id, token, seconds):
    now = datetime.now(timezone.utc)
    result = session.execute(update(JobRecord).where(JobRecord.analysis_id == run_id,
        JobRecord.token == token, JobRecord.status == "processing", JobRecord.lease_until > now)
        .values(lease_until=now + timedelta(seconds=seconds)))
    session.commit()
    return result.rowcount == 1


def guard(session, run_id, token):
    with session.no_autoflush:
        lease = session.execute(select(JobRecord.token, JobRecord.status, JobRecord.lease_until)
            .where(JobRecord.analysis_id == run_id).with_for_update()).one_or_none()
    if not lease or lease.token != token or lease.status != "processing" or lease.lease_until <= datetime.now(timezone.utc):
        session.rollback()
        raise LeaseLost()
    return session.get(JobRecord, run_id)
