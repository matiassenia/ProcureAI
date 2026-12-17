from hashlib import sha256
from pathlib import Path

import pymupdf
import pytest

from app.application.errors import ProcessingError
from app.application.evidence import validate_candidate
from app.infrastructure.llm import SimulatedLLMProvider
from app.infrastructure.storage import LocalDocumentStorage
from app.infrastructure.text_extraction import extract_text, validate_upload

PDF_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "pdf"


def pdf_bytes(text=None, scanned=False):
    with pymupdf.open() as doc:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
        if scanned:
            image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), False)
            image.clear_with(255)
            page.insert_image(pymupdf.Rect(10, 10, 30, 30), pixmap=image)
        return doc.tobytes()


def test_pdf_real_pages_and_locations():
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Sin datos comerciales en esta página.")
        doc.new_page().insert_text((72, 72), "Potencia: 1200 kW COP\nPrecio: USD 185000")
        data = doc.tobytes()
    pages = extract_text(data, "application/pdf")
    candidate = SimulatedLLMProvider().extract(pages).payload
    offer = validate_candidate(candidate, "document", "A", sha256(data).hexdigest(), pages)
    assert len(pages) == 2
    assert offer.price.source.page == 2
    location = offer.price.source.location
    assert pages[1].text[location.char_start:location.char_end] == offer.price.source.quote
    assert location.bounding_boxes


def test_txt_preserves_original_text_without_geometry():
    text = "Potencia: 1200 kW COP\nPrecio: USD 185000\n"
    pages = extract_text(text.encode("utf-8"), "text/plain")
    assert pages[0].text == text
    assert pages[0].number == 1
    assert pages[0].blocks[0].bbox is None


@pytest.mark.parametrize("data,mime,code", [
    (b"%PDF-1.7\nCORRUPT", "application/pdf", "corrupt_pdf"),
    (b"", "application/pdf", "corrupt_pdf"),
    (b"\n \t", "text/plain", "empty_document"),
    (b"\xff", "text/plain", "invalid_text"),
])
def test_invalid_documents(data, mime, code):
    with pytest.raises(ProcessingError) as error:
        extract_text(data, mime)
    assert error.value.code == code


def test_empty_and_scanned_pdf_do_not_invent_text():
    for data, code in ((pdf_bytes(), "empty_document"), (pdf_bytes(scanned=True), "scanned_pdf")):
        with pytest.raises(ProcessingError) as error:
            extract_text(data, "application/pdf")
        assert error.value.code == code


def test_encrypted_pdf_is_rejected():
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Datos protegidos")
        data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="test-password")
    with pytest.raises(ProcessingError) as error:
        extract_text(data, "application/pdf")
    assert error.value.code == "encrypted_pdf"


def test_processing_limits():
    with pytest.raises(ProcessingError, match="límite"):
        extract_text(b"a" * 101, "text/plain", max_chars=100)
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Página 1")
        doc.new_page().insert_text((72, 72), "Página 2")
        data = doc.tobytes()
    with pytest.raises(ProcessingError) as error:
        extract_text(data, "application/pdf", max_pages=1)
    assert error.value.code == "page_limit"


@pytest.mark.parametrize("name", ["../A.pdf", "..\\A.txt", "C:\\A.pdf", "a.exe", ".hidden.pdf", "a\n.pdf", "CON.txt", "a.pdf ", "a..pdf"])
def test_rejects_unsafe_names_and_formats(name):
    with pytest.raises(ProcessingError):
        validate_upload(name, b"text", 10)


def test_validates_size_format_and_binary_txt():
    for name, data, limit, mime, code in (
        ("A.txt", b"", 10, "text/plain", "empty_document"),
        ("A.txt", b"123", 2, "text/plain", "document_too_large"),
        ("A.pdf", b"not PDF", 100, "application/pdf", "invalid_pdf"),
        ("A.txt", b"\x00binary", 100, "text/plain", "invalid_text"),
        ("A.txt", b"text", 100, "application/pdf", "format_mismatch"),
    ):
        with pytest.raises(ProcessingError) as error:
            validate_upload(name, data, limit, mime)
        assert error.value.code == code
    assert validate_upload("Oferta válida (1).TXT", b"Oferta", 100, "text/plain") == "text/plain"


def test_four_generated_pdfs_and_exact_duplicate():
    documents = {name: (PDF_DIR / f"{name}.pdf").read_bytes() for name in ("A", "A2", "B", "C")}
    assert documents["A"] == documents["A2"]
    assert len({sha256(value).hexdigest() for value in documents.values()}) == 3
    for data in documents.values():
        assert extract_text(data, "application/pdf")[0].text.strip()


def test_local_storage_roundtrip_immutable_and_path_safety(tmp_path):
    storage = LocalDocumentStorage(tmp_path / "objects")
    key = "a" * 32
    original = pdf_bytes("Oferta ficticia")
    storage.put(key, original, "application/pdf")
    assert storage.get(key) == original
    with pytest.raises(ProcessingError):
        storage.put(key, b"overwrite", "application/pdf")
    assert storage.get(key) == original
    for invalid in ("../../other", "a/b", "X" * 32):
        with pytest.raises(ProcessingError):
            storage.get(invalid)
    storage.delete(key)
    with pytest.raises(ProcessingError):
        storage.get(key)
