"""Herramientas editoriales, sin modificar dependencias ni runtime de ProcureAI.

Requiere Markdown e imageio-ffmpeg en un PYTHONPATH editorial externo.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
from pathlib import Path
import re
import subprocess
import textwrap
import wave

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / '.local/presentation'
PUBLIC = ROOT / 'docs/presentation'
MANUALS = ('EVALUATOR', 'USER_MANUAL', 'TECHNICAL_MANUAL')


def prepare_html():
    import markdown

    PRIVATE.mkdir(parents=True, exist_ok=True)
    for name in MANUALS:
        source = ROOT / 'docs' / f'{name}.md'
        md = markdown.Markdown(extensions=['tables', 'fenced_code', 'toc'])
        content = md.convert(source.read_text(encoding='utf-8'))
        title = re.search(r'<h1[^>]*>(.*?)</h1>', content).group(1)
        title_id = re.search(r'<h1 id="([^"]+)"', content).group(1)
        content = re.sub(r'<h1[^>]*>.*?</h1>', '', content, count=1)

        def image(match):
            path = (source.parent / match[1]).resolve()
            encoded = base64.b64encode(path.read_bytes()).decode()
            return f'src="data:image/png;base64,{encoded}"'

        content = re.sub(r'src="([^"]+\.png)"', image, content)

        def link(match):
            href = match[1]
            if href.startswith(('http:', 'https:', '#', 'mailto:')):
                return match[0]
            # Enlaces portables respecto del PDF en docs/pdf/.
            target, _, fragment = href.partition('#')
            uri = (source.parent / target).resolve().as_uri()
            return f'href="{uri}{"#" + fragment if fragment else ""}"'

        content = re.sub(r'href="([^"]+)"', link, content)
        style = '''
        @page { size: A4; margin: 19mm 17mm 20mm; }
        * { box-sizing: border-box; }
        body { color: #192b40; font: 10pt/1.53 Arial, sans-serif; margin: 0; }
        .cover { min-height: 244mm; break-after: page; padding: 22mm 6mm; position: relative;
          border-top: 6px solid #0d766d; background: linear-gradient(140deg,#effaf7,#fff 75%); }
        .brand { font-size: 17pt; font-weight: bold; color: #0c655f; letter-spacing: 2px; }
        .cover h1 { font-size: 32pt; line-height: 1.18; max-width: 145mm; margin: 27mm 0 9mm; }
        .cover .tag { font-size: 14pt; color: #536a7c; max-width: 130mm; }
        .cover .edition { margin-top: 28mm; color: #0c655f; font-weight: bold; }
        .cover .note { font-size: 9pt; margin-top: 12mm; max-width: 130mm; }
        h2 { font-size: 17pt; color: #0b655f; border-bottom: 1px solid #c9dfdb;
          padding-bottom: 3mm; margin: 9mm 0 4mm; break-after: avoid; }
        h3 { font-size: 12pt; color: #153b52; margin: 6mm 0 2mm; break-after: avoid; }
        p, li { orphans: 3; widows: 3; }
        a { color: #0c655f; text-decoration: none; overflow-wrap: anywhere; }
        img { display: block; width: 100%; height: auto; border: 1px solid #d8e3e9;
          border-radius: 4px; margin: 5mm 0; break-inside: avoid; }
        table { width: 100%; border-collapse: collapse; font-size: 8.3pt; margin: 4mm 0; }
        th { background: #eaf5f2; color: #134c49; text-align: left; }
        td, th { border-bottom: 1px solid #d7e2e7; padding: 2.1mm; vertical-align: top; overflow-wrap: anywhere; }
        tr { break-inside: avoid; } thead { display: table-header-group; }
        pre { font: 8pt/1.5 Consolas, monospace; background: #f2f5f8; border-left: 3px solid #0d766d;
          padding: 3mm; white-space: pre-wrap; overflow-wrap: anywhere; break-inside: avoid; }
        code { font: 8.5pt Consolas, monospace; overflow-wrap: anywhere; }
        pre code { font-size: 8pt; }
        .contents { break-after: page; } .contents ul { list-style: none; padding-left: 4mm; }
        .contents > .toc > ul > li > a { display: block; font-weight: bold; margin: 3mm 0; }
        '''
        document = f'''<!doctype html><html lang="es"><head><meta charset="utf-8">
        <title>{title}</title><style>{style}</style></head><body>
        <section class="cover"><div class="brand">PROCUREAI</div><h1 id="{title_id}">{title}</h1>
        <p class="tag">Compras con evidencia.<br>Comparación clara.<br>Decisión humana.</p>
        <p class="edition">EDICIÓN v0.8.0 · 18 DICIEMBRE 2026</p>
        <p class="note">Caso ficticio Orinoco Energy Solutions. Capturas reales de la interfaz local.
        Extracción simulada, sin llamadas OpenAI. Revisión humana obligatoria.</p></section>
        <section class="contents"><h2>Contenido</h2>{md.toc}</section>
        {content}</body></html>'''
        (PRIVATE / f'{name}.html').write_text(document, encoding='utf-8')
        print(f'HTML editorial: {name}')


def timestamp(seconds, separator=','):
    milliseconds = round(seconds * 1000)
    h, remainder = divmod(milliseconds, 3600000)
    m, remainder = divmod(remainder, 60000)
    s, ms = divmod(remainder, 1000)
    return f'{h:02}:{m:02}:{s:02}{separator}{ms:03}'


def build_video():
    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    manifest = json.loads((PUBLIC / 'capture-verification.json').read_text(encoding='utf-8'))
    duration = manifest['scenes'][-1]['end']
    audio = bytearray(round((duration + 1) * 22050) * 2)
    subtitles = []
    timings = []
    transcript = ['# Guion narrado · ProcureAI v0.8.0', '',
                  'Voz local: Microsoft Sabina Desktop (es-MX). Caso ficticio, extracción simulada.', '']
    for index, scene in enumerate(manifest['scenes']):
        source = PRIVATE / f'voice-{index:02}.wav'
        with wave.open(str(source)) as wav:
            original_duration = wav.getnframes() / wav.getframerate()
        available = scene['end'] - scene['start'] - 1.2
        tempo = max(1.0, original_duration / available)
        adjusted = PRIVATE / f'adjusted-{index:02}.wav'
        subprocess.run([ffmpeg, '-y', '-v', 'error', '-i', str(source), '-af', f'atempo={tempo:.6f}',
                        '-ar', '22050', '-ac', '1', '-c:a', 'pcm_s16le', str(adjusted)], check=True)
        with wave.open(str(adjusted)) as wav:
            frames = wav.readframes(wav.getnframes())
        speech_duration = len(frames) / 44100
        start = scene['start'] + .5
        offset = round(start * 22050) * 2
        audio[offset:offset + len(frames)] = frames
        # Bloques de subtítulos de hasta dos líneas; temporización proporcional al audio local.
        chunks = textwrap.wrap(scene['narration'], 105, break_long_words=False)
        weight = sum(len(c) for c in chunks)
        cursor = start
        for chunk in chunks:
            end = cursor + speech_duration * len(chunk) / weight
            subtitles.append((cursor, end, '\n'.join(textwrap.wrap(chunk, 56))))
            cursor = end
        timings.append({'scene': scene['title'], 'start': start, 'speech_seconds': round(speech_duration, 3),
                        'tempo': round(tempo, 4), 'fits_scene': start + speech_duration <= scene['end']})
        transcript += [f"## {timestamp(scene['start'], '.')} · {scene['title']}", '', scene['narration'], '']
    assert all(item['fits_scene'] for item in timings)
    mixed = PRIVATE / 'narration.wav'
    with wave.open(str(mixed), 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(22050)
        wav.writeframes(audio)
    srt = '\n\n'.join(f'{i}\n{timestamp(a)} --> {timestamp(b)}\n{text}' for i, (a, b, text) in enumerate(subtitles, 1)) + '\n'
    (PUBLIC / 'ProcureAI-v0.8.0-Orinoco.es.srt').write_text(srt, encoding='utf-8')
    (PUBLIC / 'SCRIPT.es.md').write_text('\n'.join(transcript), encoding='utf-8')
    # ASS permite reservar una banda fuera de la UI: el subtítulo no tapa botones/evidencia.
    ass = ['[Script Info]', 'ScriptType: v4.00+', 'PlayResX: 1600', 'PlayResY: 1128',
           '[V4+ Styles]', 'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
           'Style: Default,Arial,27,&H00FFFFFF,&H00FFFFFF,&H0015250B,&H0015250B,0,0,0,0,100,100,0,0,1,1,0,2,60,60,24,1',
           '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    def ass_time(t):
        return timestamp(t, '.')[:-1].lstrip('0') if t >= 3600 else timestamp(t, '.')[1:-1]
    for a, b, text in subtitles:
        ass.append(f'Dialogue: 0,{ass_time(a)},{ass_time(b)},Default,,0,0,0,,{text.replace(chr(10), r"\N")}')
    (PRIVATE / 'subtitles.ass').write_text('\n'.join(ass), encoding='utf-8')
    raw = (PRIVATE / 'raw-video-path.txt').read_text(encoding='utf-8').strip()
    target = PUBLIC / 'ProcureAI-v0.8.0-Orinoco.mp4'
    command = [ffmpeg, '-y', '-hide_banner', '-i', raw, '-i', str(mixed),
               '-vf', 'pad=1600:1128:0:0:color=0x0b1525,ass=.local/presentation/subtitles.ass',
               '-map', '0:v:0', '-map', '1:a:0', '-t', f'{duration:.3f}', '-r', '25',
               '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-threads', '2', '-pix_fmt', 'yuv420p',
               '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart',
               '-metadata', 'title=ProcureAI v0.8.0 | Orinoco | Simulado, sin LLM',
               '-metadata:s:a:0', 'language=spa', str(target)]
    with (PRIVATE / 'encode.log').open('w', encoding='utf-8') as log:
        subprocess.run(command, cwd=ROOT, stdout=log, stderr=log, check=True)
    # Decodificación completa: errores de contenedor/códec no se confunden con archivo existente.
    subprocess.run([ffmpeg, '-v', 'error', '-xerror', '-i', str(target), '-f', 'null', '-'],
                   stdout=subprocess.DEVNULL, check=True)
    metadata = subprocess.run([ffmpeg, '-hide_banner', '-i', str(target)], capture_output=True, text=True).stderr
    match = re.search(r'Duration: (\d+):(\d+):(\d+\.\d+)', metadata)
    measured = int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3])
    assert 180 <= measured <= 300
    assert 'h264' in metadata and 'aac' in metadata and '1600x1128' in metadata
    # Contacto visual de cada escena, con subtítulos ya incrustados.
    from PIL import Image, ImageDraw
    sheet = Image.new('RGB', (960, 5 * 368), 'white')
    for i, scene in enumerate(manifest['scenes']):
        frame = PRIVATE / f'frame-{i:02}.png'
        subprocess.run([ffmpeg, '-y', '-v', 'error', '-ss', str(scene['start'] + 10), '-i', str(target),
                        '-frames:v', '1', str(frame)], check=True)
        image = Image.open(frame).resize((480, 338))
        x, y = (i % 2) * 480, (i // 2) * 368
        sheet.paste(image, (x, y))
        ImageDraw.Draw(sheet).text((x + 8, y + 342), f'{i + 1}. {scene["title"]}', fill='#16354b')
    sheet.save(PUBLIC / 'video-contact-sheet.jpg', quality=90)
    (PUBLIC / 'media-verification.json').write_text(json.dumps({
        'duration_seconds': measured, 'resolution': '1600x1128', 'fps': 25,
        'video_codec': 'h264', 'audio_codec': 'aac', 'voice': 'Microsoft Sabina Desktop',
        'voice_locale': 'es-MX', 'narration_local': True, 'burned_spanish_subtitles': True,
        'subtitle_cues': len(subtitles), 'full_decode_passed': True, 'audio_timings': timings,
    }, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Video completo verificado: {measured:.2f} s; {len(subtitles)} subtítulos; voz local.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('target', choices=['html', 'video'])
    args = parser.parse_args()
    prepare_html() if args.target == 'html' else build_video()
