"""Verifica la entrega editorial y genera un inventario SHA-256 sin secretos."""
from __future__ import annotations

from datetime import datetime, timezone
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

import fitz
from PIL import Image, ImageDraw
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / 'docs/presentation'
PRIVATE = ROOT / '.local/presentation'
DOCUMENTS = [ROOT / 'README.md'] + list((ROOT / 'docs').rglob('*.md'))


def normalize_pdf_links():
    """Elimina rutas del host que Chromium materializa al imprimir HTML local."""
    for path in (ROOT / 'docs/pdf').glob('*-v0.8.0.pdf'):
        doc = fitz.open(path)
        changed = False
        for page in doc:
            for link in page.get_links():
                value = link.get('uri') or link.get('file', '')
                if value.startswith('file:'):
                    parsed = unquote(urlparse(value).path).lstrip('/')
                    target = Path(parsed)
                elif re.match(r'^/?[A-Za-z]:[/\\]', value):
                    target = Path(value.lstrip('/'))
                else:
                    continue
                if not target.is_relative_to(ROOT):
                    raise AssertionError('Enlace PDF fuera del árbol de entrega')
                relative = os.path.relpath(target, path.parent).replace('\\', '/')
                page.delete_link(link)
                page.insert_link({'kind': fitz.LINK_LAUNCH, 'from': link['from'], 'file': relative})
                changed = True
        if changed:
            temporary = PRIVATE / path.name
            doc.save(temporary, garbage=4, deflate=True)
            doc.close()
            path.write_bytes(temporary.read_bytes())
        else:
            doc.close()


def main():
    normalize_pdf_links()
    # Crear los destinos de evidencias antes de recorrer enlaces; se completan al terminar.
    verification = PUBLIC / 'verification.json'
    sums = PUBLIC / 'SHA256SUMS.txt'
    verification.touch(exist_ok=True)
    sums.touch(exist_ok=True)
    missing = []
    checked = 0
    external = set()
    for source in DOCUMENTS:
        text = source.read_text(encoding='utf-8')
        # Evitar tratar ejemplos dentro de fences como hipervínculos del documento.
        text = re.sub(r'```.*?```', '', text, flags=re.S)
        for href in re.findall(r'!?\[[^\]]*\]\(([^\s)]+)(?:\s+"[^"]*")?\)', text):
            if href.startswith(('https://', 'http://', 'mailto:')):
                external.add(href)
                continue
            target, _, fragment = unquote(href).partition('#')
            path = (source.parent / target).resolve() if target else source
            checked += 1
            if not path.exists():
                missing.append(f'{source.relative_to(ROOT)} -> {href}')
            elif fragment and path.suffix == '.md':
                headings = re.findall(r'^#{1,6}\s+(.+)$', path.read_text(encoding='utf-8'), re.M)
                slugs = {re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-') for h in headings}
                if fragment not in slugs:
                    missing.append(f'Ancla: {source.relative_to(ROOT)} -> {href}')
    assert not missing, '\n'.join(missing)
    external_results = []
    for url in sorted(external):
        with urlopen(Request(url, headers={'User-Agent': 'ProcureAI-documentation-verifier'}), timeout=30) as response:
            assert response.status == 200
            external_results.append({'url': url, 'http_status': response.status})
    scripts = ROOT / 'scripts/presentation'
    for script in scripts.glob('*.py'):
        ast.parse(script.read_text(encoding='utf-8'), filename=script.name)
    for script in scripts.glob('*.mjs'):
        subprocess.run(['node', '--check', str(script)], check=True)
    accounts = json.loads((ROOT / '.demo/procureai-video/credentials.json').read_text(encoding='utf-8'))['users']
    passwords = [a['password'] for a in accounts]
    pdfs = []
    thumbnails = []
    for path in (ROOT / 'docs/pdf').glob('*-v0.8.0.pdf'):
        doc = fitz.open(path)
        assert len(doc) >= 3
        images = 0
        for index, page in enumerate(doc):
            text = page.get_text()
            assert len(text.strip()) > 40, f'Página vacía: {path.name}:{index + 1}'
            assert not any(secret in text for secret in passwords)
            assert 'C:\\dev\\' not in text
            assert 590 < page.rect.width < 600 and 840 < page.rect.height < 845
            images += len(page.get_images())
            for link in page.get_links():
                if link.get('file'):
                    assert not re.match(r'^[A-Za-z]:', link['file']), 'Ruta absoluta PDF'
                    assert (path.parent / link['file'].split('#')[0]).exists(), link
            pix = page.get_pixmap(matrix=fitz.Matrix(.32, .32), alpha=False)
            image = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
            thumbnails.append((path.stem, index + 1, image))
        assert images > 0
        pdfs.append({'file': str(path.relative_to(ROOT)).replace('\\', '/'), 'pages': len(doc), 'images': images,
                     'portable_links': True, 'a4': True, 'nonempty_pages': True})
        doc.close()
    sheet = Image.new('RGB', (5 * 210, ((len(thumbnails) + 4) // 5) * 300), '#eaf0f4')
    draw = ImageDraw.Draw(sheet)
    for index, (title, number, image) in enumerate(thumbnails):
        x, y = index % 5 * 210, index // 5 * 300
        sheet.paste(image, (x + 9, y + 5))
        draw.text((x + 6, y + 276), f'{title.split("-")[0]} / {number}', fill='#16354b')
    sheet.save(PRIVATE / 'pdf-contact-sheet.jpg', quality=92)
    report_pdf = fitz.open(PUBLIC / 'Orinoco-reporte.pdf')
    assert len(report_pdf) > 0
    assert '187000' in ''.join(page.get_text() for page in report_pdf).replace(',', '').replace('.', '')
    workbook = load_workbook(PUBLIC / 'Orinoco-reporte.xlsx')
    assert len(workbook.sheetnames) == 6
    assert not any(cell.data_type == 'f' for sheet in workbook for row in sheet for cell in row)
    workbook.close()
    report = json.loads((PUBLIC / 'Orinoco-reporte.json').read_text(encoding='utf-8'))
    assert report
    assert (PUBLIC / 'Orinoco-reporte.txt').read_text(encoding='utf-8').strip()
    screenshots = list((PUBLIC / 'screenshots').glob('*.png'))
    assert len(screenshots) == 10
    for path in screenshots:
        with Image.open(path) as image:
            assert image.size == (1600, 1000)
            image.verify()
    media = json.loads((PUBLIC / 'media-verification.json').read_text(encoding='utf-8'))
    assert 180 <= media['duration_seconds'] <= 300 and media['full_decode_passed']
    srt = (PUBLIC / 'ProcureAI-v0.8.0-Orinoco.es.srt').read_text(encoding='utf-8')
    cues = re.findall(r'(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\n(.+?)(?=\n\n|\Z)', srt, re.S)
    def seconds(value):
        h, m, s = value.replace(',', '.').split(':')
        return int(h) * 3600 + int(m) * 60 + float(s)
    previous = 0
    for start, end, text in cues:
        a, b = seconds(start), seconds(end)
        assert previous - .002 <= a < b <= media['duration_seconds']
        assert len(text.splitlines()) <= 2
        previous = b
    assert len(cues) == media['subtitle_cues']
    for path in [ROOT / 'README.md', *ROOT.joinpath('docs').rglob('*.md'), *PUBLIC.glob('*.json'), *PUBLIC.glob('*.txt'), *PUBLIC.glob('*.srt')]:
        text = path.read_text(encoding='utf-8')
        assert not any(secret in text for secret in passwords), f'Secreto local detectado en {path.name}'
    result = {'version': '0.8.0', 'verified_at': datetime.now(timezone.utc).isoformat(),
              'markdown_documents_checked': len(DOCUMENTS), 'local_links_checked': checked,
              'broken_local_links': [], 'external_links': sorted(external),
              'external_links_network_checked': True, 'external_link_results': external_results,
              'editorial_python_ast_and_node_syntax': True, 'manual_pdfs': pdfs,
              'real_screenshots': len(screenshots), 'report_formats_opened': ['pdf', 'xlsx', 'json', 'txt'],
              'xlsx_sheets': 6, 'xlsx_formulas': 0, 'subtitle_cues_checked': len(cues),
              'video_duration_seconds': media['duration_seconds'], 'video_full_decode_passed': True,
              'local_account_passwords_absent_from_shareable_text': True,
              'video_bytes': (PUBLIC / 'ProcureAI-v0.8.0-Orinoco.mp4').stat().st_size,
              'note': 'Inspección visual complementaria; no se afirma escaneo antimalware ni funcionamiento de servicios de los sitios enlazados.'}
    verification.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    # Inventario de todos los docs, README y scripts editoriales; no secretos ni temporales.
    files = [ROOT / 'README.md', *ROOT.joinpath('docs').rglob('*'), *ROOT.joinpath('scripts/presentation').glob('*')]
    files = sorted(p for p in files if p.is_file() and p != sums and '__pycache__' not in p.parts)
    sums.write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}\n' for p in files), encoding='utf-8')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f'Inventario SHA-256: {len(files)} archivos compartibles.')


if __name__ == '__main__':
    main()
