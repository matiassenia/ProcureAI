"""Proceso desechable para PDF/OCR: límites duros Linux y timeout del padre."""
import json
import subprocess
import sys
import os
import signal

from app.application.document_contracts import TextPage
from app.application.errors import ProcessingError


def isolated_extract(data, content_type, settings):
    options = {key: getattr(settings, key) for key in (
        "max_document_bytes", "max_document_pages", "max_document_chars", "ocr_enabled", "ocr_language", "ocr_dpi",
        "ocr_max_pixels", "ocr_page_timeout", "parser_memory_mb")}
    options["content_type"] = content_type
    try:
        with subprocess.Popen([sys.executable, "-m", __name__, json.dumps(options)], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              start_new_session=sys.platform != "win32") as process:
            try:
                output, _ = process.communicate(data, timeout=settings.parser_timeout)
            except subprocess.TimeoutExpired:
                if sys.platform != "win32":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                process.communicate()
                raise
            if process.returncode:
                raise subprocess.CalledProcessError(process.returncode, "document_parser")
        payload = json.loads(output)
    except (subprocess.SubprocessError, ValueError) as exc:
        raise ProcessingError("parser_limit", "Procesamiento interrumpido por límite de tiempo, memoria o parser.") from exc
    if "error" in payload:
        raise ProcessingError(payload["error"], "No se pudo procesar el documento dentro de los límites.")
    return [TextPage.model_validate(page) for page in payload["pages"]]


def main():
    options = json.loads(sys.argv[1])
    if sys.platform == "linux":
        import resource
        memory = options["parser_memory_mb"] * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    from app.infrastructure.text_extraction import extract_text
    from app.infrastructure.ocr import TesseractOCR
    try:
        data = sys.stdin.buffer.read(options["max_document_bytes"] + 1)
        if len(data) > options["max_document_bytes"]:
            raise ProcessingError("document_too_large", "Documento demasiado grande.")
        ocr = TesseractOCR(language=options["ocr_language"], dpi=options["ocr_dpi"],
                           max_pixels=options["ocr_max_pixels"], timeout=options["ocr_page_timeout"]) if options["ocr_enabled"] else None
        pages = extract_text(data, options["content_type"], max_pages=options["max_document_pages"],
                             max_chars=options["max_document_chars"], ocr=ocr)
        print(json.dumps({"pages": [p.model_dump(mode="json") for p in pages]}))
    except ProcessingError as exc:
        print(json.dumps({"error": exc.code}))


if __name__ == "__main__":
    main()
