"""PDF escaneado y mixto ficticios, reproducibles; no son salidas de OCR."""
from pathlib import Path
import pymupdf


def generate():
    destination = Path(__file__).resolve().parents[1] / "fixtures" / "pdf"
    if not destination.is_dir():
        raise ValueError("Directorio de fixtures no disponible")
    for mixed, name in ((False, "scanned"), (True, "mixed")):
        with pymupdf.open() as source, pymupdf.open() as target:
            page = source.new_page()
            page.insert_text((60, 100), "Potencia: 1200 kW COP\nPrecio: USD 185000\nEntrega: 21 días\nGarantía: 12 meses", fontsize=18)
            if mixed:
                cover = target.new_page()
                cover.insert_text((60, 100), "Oferta ficticia - anexo escaneado en la pagina siguiente", fontsize=16)
            scan = target.new_page(width=page.rect.width, height=page.rect.height)
            scan.insert_image(scan.rect, stream=page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png"))
            target.save(destination / f"{name}.pdf", deflate=True)


if __name__ == "__main__":
    generate()
