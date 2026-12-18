import shutil
import subprocess
import sys
from time import monotonic

import pymupdf
import pytest

from app.application.document_contracts import TextPage
from app.application.errors import ProcessingError
from app.infrastructure.config import Settings
from app.infrastructure.ocr import TesseractOCR
from app.infrastructure.parser_process import isolated_extract
from app.infrastructure.text_extraction import extract_text


def scanned_pdf(mixed=False):
    with pymupdf.open() as source, pymupdf.open() as target:
        page = source.new_page()
        page.insert_text((60, 100), "Potencia: 1200 kW COP\nPrecio: 185000 USD\nEntrega: 21 dias\nGarantia: 12 meses", fontsize=18)
        if mixed:
            target.insert_pdf(source)
        scanned = target.new_page(width=page.rect.width, height=page.rect.height)
        scanned.insert_image(scanned.rect, stream=page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png"))
        return target.tobytes(deflate=True)


@pytest.mark.parametrize("mixed", [False, True])
def test_actual_tesseract_scanned_and_mixed(mixed):
    if not shutil.which("tesseract"):
        pytest.skip("Tesseract local requerido; suite completa en imagen verification")
    pages = isolated_extract(scanned_pdf(mixed), "application/pdf", Settings(_env_file=None))
    assert len(pages) == (2 if mixed else 1)
    assert pages[-1].origin == "ocr" and pages[-1].complete
    assert "1200" in pages[-1].text and "185000" in pages[-1].text
    assert pages[-1].confidence is not None
    assert all(b.origin == "ocr" and b.bbox and b.confidence is not None for b in pages[-1].blocks)
    assert "ocr_requires_review" in pages[-1].quality_warnings
    if mixed:
        assert pages[0].origin == "native" and not pages[0].quality_warnings


def test_native_page_never_calls_ocr():
    class Unexpected:
        def recognize(self, page):
            pytest.fail("OCR ejecutado innecesariamente")
    with pymupdf.open() as document:
        document.new_page().insert_text((40, 60), "Texto nativo perfectamente utilizable")
        assert extract_text(document.tobytes(), "application/pdf", ocr=Unexpected())[0].origin == "native"


def test_ocr_failure_preserves_incomplete_page():
    class Failed:
        def recognize(self, page):
            raise ProcessingError("ocr_failed", "fallo controlado")
    page = extract_text(scanned_pdf(), "application/pdf", ocr=Failed())[0]
    assert page.origin == "ocr" and not page.complete and not page.text
    assert "ocr_failed" in page.quality_warnings


def test_ocr_pixel_limit_precedes_render(monkeypatch):
    with pymupdf.open() as document:
        page = document.new_page()
        with pytest.raises(ProcessingError, match="píxeles"):
            TesseractOCR(max_pixels=100).recognize(page)


@pytest.mark.parametrize("exception,code", [(FileNotFoundError(), "ocr_unavailable"),
    (subprocess.TimeoutExpired("tesseract", 1), "ocr_failed"),
    (subprocess.CalledProcessError(1, "tesseract"), "ocr_failed")])
def test_ocr_local_errors(monkeypatch, exception, code):
    def fail(*args, **kwargs):
        raise exception
    monkeypatch.setattr(subprocess, "run", fail)
    with pymupdf.open() as document:
        with pytest.raises(ProcessingError) as error:
            TesseractOCR().recognize(document.new_page())
        assert error.value.code == code


def test_page_limit_precedes_ocr():
    with pytest.raises(ProcessingError) as error:
        extract_text(scanned_pdf(True), "application/pdf", max_pages=1, ocr=TesseractOCR())
    assert error.value.code == "page_limit"


def test_ocr_text_limit():
    class Excess:
        def recognize(self, page):
            return TextPage(number=1, text="x" * 200, origin="ocr")
    with pytest.raises(ProcessingError) as error:
        extract_text(scanned_pdf(), "application/pdf", max_chars=100, ocr=Excess())
    assert error.value.code == "text_limit"


def test_parser_timeout_reaps_process(monkeypatch):
    original = subprocess.Popen
    processes = []
    def slow(*args, **kwargs):
        child = original([sys.executable, "-c", "import time; time.sleep(30)"], **kwargs)
        processes.append(child)
        return child
    monkeypatch.setattr(subprocess, "Popen", slow)
    started = monotonic()
    with pytest.raises(ProcessingError) as error:
        isolated_extract(b"test", "text/plain", Settings(_env_file=None, parser_timeout=1))
    assert error.value.code == "parser_limit" and monotonic() - started < 10
    assert processes[0].poll() is not None
