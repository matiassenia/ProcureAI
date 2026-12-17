from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.domain.models import Evaluation, ExchangeRate, Model, Offer, Requirement


class AIUsage(Model):
    provider: None = None
    calls: Literal[0] = 0
    tokens: Literal[0] = 0
    cost_usd: Literal["0.00"] = "0.00"


class EvaluationSnapshot(Model):
    id: UUID
    created_at: datetime
    mode: Literal["fixtures"] = "fixtures"
    requirement: Requirement
    exchange_rates: list[ExchangeRate]
    offers: list[Offer]
    evaluation: Evaluation
    ai_usage: AIUsage = Field(default_factory=AIUsage)


class DocumentResponse(Model):
    id: str
    sha256: str
    content: str
    mode: Literal["fixtures"]
