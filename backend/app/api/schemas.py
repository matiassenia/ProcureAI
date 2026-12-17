from typing import Literal

from app.application.contracts import DocumentResponse, EvaluationSnapshot
from app.domain.models import Model

__all__ = ["DemoRequest", "DocumentResponse", "EvaluationSnapshot"]


class DemoRequest(Model):
    mode: Literal["fixtures"]
