import re
from pathlib import PurePath

import pymupdf

from app.application.document_contracts import TextBlock, TextPage
from app.application.errors import ProcessingError


def validate_upload(name: str | None, data: bytes, max_bytes: int, content_type: str | None = None) -> str:
    if (not name or len(name) > 120 or name != name.strip() or name.startswith(".")
            or ".." in name or not re.fullmatch(r"[\w .()\-]+", name, flags=re.UNICODE)
            or PurePath(name).stem.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}):
        raise ProcessingError("invalid_filename", "Nombre de archivo inválido; no se admiten rutas ni nombres reservados.")
    suffix = PurePath(name).suffix.lower()
    mime = {".pdf": "application/pdf", ".txt": "text/plain"}.get(suffix)
    if mime is None:
        raise ProcessingError("unsupported_format", "Solo se admiten PDF y TXT UTF-8.")
    if not data:
        raise ProcessingError("empty_document", "El archivo está vacío.")
    if len(data) > max_bytes:
        raise ProcessingError("document_too_large", "El archivo supera el tamaño máximo permitido.")
    if content_type and content_type.split(";")[0] not in (mime, "application/octet-stream"):
        raise ProcessingError("format_mismatch", "El tipo de contenido no coincide con la extensión.")
    if suffix == ".pdf" and not data.startswith(b"%PDF-"):
        raise ProcessingError("invalid_pdf", "El archivo no tiene una cabecera PDF válida.")
    if suffix == ".txt":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ProcessingError("invalid_text", "TXT debe estar codificado en UTF-8.") from exc
        if any(ord(char) < 32 and char not in "\n\r\t\f" for char in text):
            raise ProcessingError("invalid_text", "TXT contiene datos binarios o caracteres de control.")
    return mime


def extract_text(data: bytes, content_type: str, *, max_pages: int = 50, max_chars: int = 60000) -> list[TextPage]:
    if content_type == "text/plain":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ProcessingError("invalid_text", "No se pudo leer TXT UTF-8.") from exc
        pages = [TextPage(number=1, text=text, blocks=[TextBlock(text=text)])]
    elif content_type == "application/pdf":
        try:
            with pymupdf.open(stream=data, filetype="pdf") as document:
                if document.needs_pass:
                    raise ProcessingError("encrypted_pdf", "El PDF está cifrado y requiere contraseña.")
                if document.is_repaired:
                    raise ProcessingError("corrupt_pdf", "El PDF está dañado; no se usa una reparación implícita.")
                if len(document) > max_pages:
                    raise ProcessingError("page_limit", "El PDF supera el límite de páginas.")
                pages = []
                length = 0
                for page in document:
                    text = page.get_text("text", sort=True)
                    if not text.strip() and page.get_images():
                        raise ProcessingError("scanned_pdf", "El PDF contiene páginas escaneadas sin texto; requiere OCR externo.")
                    length += len(text)
                    if length > max_chars:
                        raise ProcessingError("text_limit", "El texto supera el límite de procesamiento.")
                    blocks = [TextBlock(text=block[4], bbox=tuple(block[:4]))
                              for block in page.get_text("blocks", sort=True) if block[6] == 0]
                    pages.append(TextPage(number=page.number + 1, text=text, blocks=blocks))
        except ProcessingError:
            raise
        except (RuntimeError, ValueError, pymupdf.FileDataError) as exc:
            raise ProcessingError("corrupt_pdf", "No se pudo procesar el PDF; archivo corrupto o inválido.") from exc
    else:
        raise ProcessingError("unsupported_format", "Formato documental no admitido.")
    if not any(page.text.strip() for page in pages):
        raise ProcessingError("empty_document", "El documento no contiene texto utilizable.")
    if sum(len(page.text) for page in pages) > max_chars:
        raise ProcessingError("text_limit", "El texto supera el límite de procesamiento.")
    return pages
