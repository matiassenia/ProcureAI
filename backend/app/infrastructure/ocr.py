"""OCR local: sin red, una imagen acotada por página, TSV con geometría."""
import csv
import os
from pathlib import Path
import subprocess
import tempfile

import pymupdf

from app.application.document_contracts import TextBlock, TextPage
from app.application.errors import ProcessingError


class TesseractOCR:
    def __init__(self, *, language="spa+eng", dpi=150, max_pixels=12000000, timeout=20):
        self.language, self.dpi, self.max_pixels, self.timeout = language, dpi, max_pixels, timeout

    def recognize(self, page) -> TextPage:
        scale = self.dpi / 72
        if (int(page.rect.width * scale) + 1) * (int(page.rect.height * scale) + 1) > self.max_pixels:
            raise ProcessingError("ocr_resolution_limit", "La página supera el límite de píxeles OCR.")
        with tempfile.TemporaryDirectory(prefix="procureai-ocr-") as directory:
            image = Path(directory) / "page.png"
            output = Path(directory) / "recognition"
            page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY, alpha=False).save(image)
            try:
                subprocess.run(["tesseract", str(image), str(output), "-l", self.language, "--dpi", str(self.dpi), "tsv"],
                               check=True, timeout=self.timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               env={**os.environ, "OMP_THREAD_LIMIT": "1"})
            except FileNotFoundError as exc:
                raise ProcessingError("ocr_unavailable", "Tesseract local no está instalado.") from exc
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
                raise ProcessingError("ocr_failed", "OCR incompleto o fuera de tiempo; requiere revisión humana.") from exc
            tsv = output.with_suffix(".tsv")
            if not tsv.exists() or tsv.stat().st_size > 8 * 1024 * 1024:
                raise ProcessingError("ocr_output_limit", "La salida OCR excede el límite permitido.")
            lines = {}
            with tsv.open(encoding="utf-8", newline="") as stream:
                for row in csv.DictReader(stream, delimiter="\t", quoting=csv.QUOTE_NONE):
                    if row["level"] != "5" or not row.get("text", "").strip():
                        continue
                    key = tuple(row[k] for k in ("block_num", "par_num", "line_num"))
                    lines.setdefault(key, []).append(row)
            blocks = []
            for words in lines.values():
                left = min(int(w["left"]) for w in words)
                top = min(int(w["top"]) for w in words)
                right = max(int(w["left"]) + int(w["width"]) for w in words)
                bottom = max(int(w["top"]) + int(w["height"]) for w in words)
                blocks.append(TextBlock(text=" ".join(w["text"] for w in words) + "\n", origin="ocr",
                    confidence=max(0, min(float(w["conf"]) for w in words)),
                    bbox=(left / scale, top / scale, right / scale, bottom / scale)))
            confidence = min((b.confidence for b in blocks), default=0)
            warnings = ["ocr_requires_review"]
            if confidence < 80:
                warnings.append("ocr_low_confidence")
            if not blocks:
                warnings.append("ocr_no_text")
            return TextPage(number=page.number + 1, text="".join(b.text for b in blocks), blocks=blocks,
                            origin="ocr", confidence=confidence, quality_warnings=warnings, complete=bool(blocks))
