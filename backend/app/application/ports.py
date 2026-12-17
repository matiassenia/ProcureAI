from typing import Protocol

from app.application.document_contracts import TextPage
from app.application.llm_contracts import LLMResponse


class DocumentStorage(Protocol):
    backend: str

    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...


class LLMProvider(Protocol):
    name: str
    model: str
    simulated: bool

    def extract(self, pages: list[TextPage]) -> LLMResponse: ...


class MetadataObserver(Protocol):
    def record(self, run_id: str, metadata: dict) -> None: ...
