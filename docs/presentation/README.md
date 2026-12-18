# Presentación definitiva · ProcureAI v0.8.0

Caso ficticio Orinoco Energy Solutions · Grabación local con Playwright/Chromium.

## Para compartir

- **[Video MP4 narrado y subtitulado](https://github.com/matiassenia/ProcureAI/releases/download/v0.8.0/ProcureAI-v0.8.0-Orinoco.mp4)**: aproximadamente 4:02,
  1600 × 1128, 25 fps, H.264/AAC. La UI ocupa 1600 × 1000 y una banda inferior reservada
  contiene subtítulos en español, sin tapar controles.
- [Subtítulos SRT en español](ProcureAI-v0.8.0-Orinoco.es.srt),
  [guion/transcripción](SCRIPT.es.md) y [contacto visual de las diez escenas](video-contact-sheet.jpg).
- [PDF guía del evaluador](../pdf/EVALUATOR-v0.8.0.pdf),
  [PDF manual de usuario](../pdf/USER_MANUAL-v0.8.0.pdf),
  [PDF manual técnico](../pdf/TECHNICAL_MANUAL-v0.8.0.pdf).
- Reporte ficticio de la evaluación: [PDF](Orinoco-reporte.pdf), [Excel](Orinoco-reporte.xlsx),
  [JSON](Orinoco-reporte.json), [TXT](Orinoco-reporte.txt).

La voz es **Microsoft Sabina Desktop, es-MX**, sintetizada íntegramente en Windows local.
Los subtítulos transcriben la narración; se temporizan por bloques dentro de cada escena.
No hay música ni servicio de voz externo. El video está publicado como asset de la release
v0.8.0; el MP4 local se conserva en `.gitignore`.

## Qué muestra

1. Inicio y orientación por proceso de compra.
2. Requisitos: mínimo 1200 kW COP.
3. Cuatro cotizaciones originales A/B/C/A2.
4. Análisis ya completado, progreso y calidad documental.
5. Comparación A → C, tasa ficticia explícita, incertidumbre B y duplicado A2.
6. Revisión documental con rol Evaluador.
7. Registro humano «Revisado».
8. Aprobación justificada, reportes y borradores no enviados.
9. Asistente contextual con fuentes, versión y cero llamadas IA.
10. Distinción explícita entre simulado y OpenAI real.

El inicio real del análisis ocurrió durante la primera toma de esta sesión. Esa toma se
interrumpió al cambiar de rol sin recargar la identidad UI. La toma final conserva el caso
procesado y lo indica en narración; sí registra revisión y aprobación reales. No se borró
ni reconstruyó la base para fingir un estado inicial. Las tomas intermedias no se comparten.

**Simulado:** ingestión real PDF + parser local, sin LLM. **OpenAI real:** adaptador existente,
selección/credenciales/presupuesto explícitos; no se ejecutó en esta edición. El asistente
contextual es determinístico y no usa OpenAI. Aprobar no adjudica ni crea una orden de compra.

## Procedencia de las capturas

`screenshots/01-inicio.png` a `10-cierre.png` proceden del navegador contra
**http://127.0.0.1:5182/**, proyecto **procureai-video**. Son imágenes reales de la interfaz,
no mockups ni respuestas interceptadas. No se muestran login, contraseñas, cookies o archivos env.
El cambio de rol se autentica por API fuera de pantalla y recarga la aplicación.
En Chromium headless el visor PDF embebido puede quedar vacío; el original sí se recuperó
y verificó por SHA-256. No se sustituyó ese visor por una imagen ficticia.

## Reproducción editorial

Desde la raíz. Las herramientas no se agregan a los paquetes de la aplicación.
Playwright procede de `frontend/node_modules` tras `npm ci` y Chromium instalado.
El Python editorial usa ReportLab/PyMuPDF/Pillow ya presentes en el entorno de trabajo;
para verificar Excel se utiliza openpyxl. Instale Markdown e imageio-ffmpeg en un directorio
temporal fuera del repositorio. El paquete imageio-ffmpeg incluye FFmpeg para montaje local.

Preparación PowerShell en este host (cree un entorno Python con las dependencias backend si no existe):

```powershell
# El padre temporal debe existir; use el directorio temporal de su sistema.
$tools = Join-Path $env:TEMP 'procureai-presentation-tools'
.\.venv\Scripts\python.exe -m pip install --target $tools Markdown==3.10.2 imageio-ffmpeg==0.6.0
$env:PYTHONPATH=$tools
```

Captura: el script está deliberadamente fijado al proyecto `procureai-video` y puerto 5182.
Exige análisis con revisión 0; registra dos decisiones. La instancia actual ya está en revisión 2:
no repetir contra ella ni resetearla. Para otra grabación prepare una instancia nueva, adapte
explícitamente URL y ruta privada de cuentas del script y revise su destino antes de ejecutarlo.
Nunca sustituir por `procureai-entrega`.

```powershell
# Solo sobre la instancia de captura inicial, todavía en revisión 0:
node scripts/presentation/capture.mjs
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/presentation/narrate.ps1
.\.venv\Scripts\python.exe scripts/presentation/build_materials.py video
.\.venv\Scripts\python.exe scripts/presentation/build_materials.py html
node scripts/presentation/print_pdfs.mjs
.\.venv\Scripts\python.exe scripts/presentation/verify.py
```

La impresión PDF utiliza Chromium, A4, portada, índice, cabeceras/pies y paginación.
Los enlaces entre manuales conservan su relación con `docs/` cuando se comparte ese árbol.
Los temporales HTML/WAV/WebM y logs de codificación están ignorados en `.local/presentation/`.

## Evidencia técnica

[Captura](capture-verification.json) · [Montaje y audio](media-verification.json) ·
[Verificación de archivos/enlaces](verification.json) · [SHA-256](SHA256SUMS.txt) ·
[Acta final](../RELEASE_v0.8.0.md).

La verificación decodifica el MP4 completo, verifica duración/códecs, abre PDF/Excel/JSON/TXT,
valida subtítulos y enlaces locales, comprueba imágenes y busca contraseñas locales en texto
compartible. La inspección visual de capturas/contacto complementa los controles automáticos.
