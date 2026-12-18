from typing import Literal

from pydantic import ConfigDict, Field

from app.domain.models import Model


class TextBlock(Model):
    model_config = ConfigDict(str_strip_whitespace=False)
    text: str
    # Coordenadas PDF, en puntos. No son importes monetarios.
    bbox: tuple[float, float, float, float] | None = None
    confidence: float | None = Field(default=None, ge=0, le=100)
    origin: Literal["native", "ocr"] = "native"


class TextPage(Model):
    model_config = ConfigDict(str_strip_whitespace=False)
    number: int = Field(ge=1)
    text: str
    blocks: list[TextBlock] = Field(default_factory=list)
    origin: Literal["native", "ocr"] = "native"
    confidence: float | None = Field(default=None, ge=0, le=100)
    quality_warnings: list[str] = Field(default_factory=list)
    complete: bool = True


class DocumentMetadata(Model):
    id: str
    original_name: str
    sha256: str
    size_bytes: int
    content_type: str
    storage_backend: Literal["local", "s3"]
    text_status: str
    pages: list[TextPage] = Field(default_factory=list)
    error_code: str | None = None
