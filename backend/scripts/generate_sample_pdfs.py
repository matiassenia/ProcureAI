"""Generador controlado de documentos ficticios; no ejecuta contenido documental."""
from hashlib import sha256
from pathlib import Path

import pymupdf


def generate(target: Path) -> dict[str, str]:
    if not target.is_dir():
        raise ValueError("El directorio de destino debe existir")
    fixtures = Path(__file__).resolve().parents[1] / "fixtures"
    outputs = {}
    for name in ("A", "B", "C"):
        with pymupdf.open() as doc:
            page = doc.new_page()
            text = (fixtures / f"{name}.txt").read_text(encoding="utf-8")
            page.insert_text((72, 72), text, fontsize=12)
            doc.set_metadata({"title": f"Oferta ficticia {name}", "producer": "ProcureAI — generador de muestras"})
            outputs[name] = doc.tobytes(deflate=True, no_new_id=True)
    outputs["A2"] = outputs["A"]
    hashes = {}
    for name, content in outputs.items():
        (target / f"{name}.pdf").write_bytes(content)
        hashes[name] = sha256(content).hexdigest()
    return hashes


if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1] / "fixtures" / "pdf"
    for name, digest in generate(destination).items():
        print(f"{name}.pdf SHA-256={digest}")
