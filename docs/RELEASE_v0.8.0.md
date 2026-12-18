# Informe final de documentación y presentación · v0.8.0

**Fecha:** 18 de diciembre de 2026. **Alcance:** documentación, capturas, PDF y presentación
de la experiencia centrada en procesos de compra. No se incorporaron funciones ni cambios
de arquitectura. Los cambios funcionales que ya estaban en el árbol de trabajo pertenecen
al trabajo preexistente; no se eliminaron ni se atribuyen a esta edición editorial.

## Entregables listos para compartir

| Entregable | Ubicación |
|---|---|
| Presentación principal | [README](../README.md) |
| Guía rápida reclutadores | [Markdown](EVALUATOR.md) · [PDF](pdf/EVALUATOR-v0.8.0.pdf) |
| Manual de usuario | [Markdown](USER_MANUAL.md) · [PDF](pdf/USER_MANUAL-v0.8.0.pdf) |
| Manual técnico | [Markdown](TECHNICAL_MANUAL.md) · [PDF](pdf/TECHNICAL_MANUAL-v0.8.0.pdf) |
| Seguridad, manejo de errores, costos y límites | [SECURITY_AND_COSTS](SECURITY_AND_COSTS.md) |
| Requisitos Orinoco y evidencia | [REQUIREMENTS_TRACEABILITY](REQUIREMENTS_TRACEABILITY.md) |
| Video de recorrido completo | [MP4 narrado y subtitulado](https://github.com/matiassenia/ProcureAI/releases/download/v0.8.0/ProcureAI-v0.8.0-Orinoco.mp4) |
| Subtítulos y guion | [SRT](presentation/ProcureAI-v0.8.0-Orinoco.es.srt) · [Transcripción](presentation/SCRIPT.es.md) |
| Capturas reales | Diez PNG en `docs/presentation/screenshots/`; [contacto del video](presentation/video-contact-sheet.jpg) |
| Reportes ficticios descargados | [PDF](presentation/Orinoco-reporte.pdf) · [Excel](presentation/Orinoco-reporte.xlsx) · [JSON](presentation/Orinoco-reporte.json) · [TXT](presentation/Orinoco-reporte.txt) |
| Evidencia reproducible | [Captura](presentation/capture-verification.json) · [Media](presentation/media-verification.json) · [Archivos/enlaces](presentation/verification.json) · [Hashes](presentation/SHA256SUMS.txt) |
| Herramientas editoriales | `scripts/presentation/`; [instrucciones](presentation/README.md) |

## Implementación editorial

- README orientado a problema empresarial, solución, caso demostrable, inicio rápido,
  arquitectura, capacidades, evidencia real y límites; enlaces a manuales.
- Manuales alineados a seis etapas, responsables, estados reales y asistente contextual.
- PDF A4 con portada, índice, imágenes reales, tablas, cabeceras/pies y páginas numeradas.
- Grabación Playwright real de aproximadamente **4:02**; 1600 × 1128, 25 fps, H.264/AAC.
  Voz española local Microsoft Sabina Desktop y subtítulos incrustados en banda separada.
- Simulado, fixtures y OpenAI explícitamente diferenciados; ninguna afirmación de calidad
  OpenAI se deriva del parser simulado.
- Matriz de trazabilidad con cobertura y pendientes. No se dispone del pliego original de
  Orinoco para certificar cotejo contractual literal; se documentó la base disponible.

## Verificación ejecutada en esta edición

| Comprobación | Resultado |
|---|---|
| Crear proyecto Docker aislado `procureai-video` / 5182 | Correcto, redes y volúmenes propios |
| `docker compose … config --quiet` | Correcto |
| Construcción de imágenes demo | Correcta; capas existentes reutilizadas |
| Frontend HTTP en loopback | 200 al arrancar |
| API `/health/ready` | `ready`, revisión SQL 0005 |
| Alembic `current` y `check` | `0005 (head)`; sin operaciones pendientes |
| `npm run build` | TypeScript/Vite correcto |
| `npm ci` | Correcto; 147 paquetes auditados, cero vulnerabilidades reportadas por npm |
| Suite UX inicial sin live | 15 aprobadas, 4 omitidas explícitamente |
| Suite UX final con live en 5182 | **19 aprobadas, 0 fallidas, 0 omitidas**; cuatro roles reales |
| Captura con backend real | Diez escenas, cero errores JavaScript de página |
| Reglas y originales | A → C; B aclaración; A2 duplicado; C USD 187000.00; 4 hashes correctos |
| Revisión/decisión | Estado final `recommendation_approved`, revisión 2; actor Evaluador |
| Consultas a proveedores | Borradores conservados sin envío |
| IA externa | `provider=simulated`, `real_calls=0`; OpenAI/Langfuse no ejecutados |
| Material generado | Apertura/validación PDF, imágenes, reportes, subtítulos, MP4 y enlaces locales en el manifiesto adjunto |
| PDF definitivos | Guía 6 páginas, usuario 10 páginas, técnico 9 páginas; A4, imágenes válidas y enlaces portables |
| Enlaces documentales | 30 Markdown, 119 enlaces locales sin roturas; enlace externo GitHub/MinIO accesible |
| Video definitivo | 242,08 segundos, 39 bloques SRT; decodificación completa sin errores |

Los resultados de backend completo, regresión operativa y seguridad de la
[auditoría v0.7.0](DELIVERY_AUDIT.md) se conservan como **históricos**: 191 backend,
12 E2E y un recorrido de evaluador aprobados. No se repitió esa suite completa en esta edición
documental. Tampoco se atribuyen a esta sesión los análisis históricos de dependencias/secretos.

## Incidencias y decisiones de presentación

1. La primera toma ejecutó correctamente el análisis, pero el cambio de rol por API dejó
   la identidad UI anterior sin recarga y el botón de decisión deshabilitado. Se corrigió
   el script de captura agregando recarga. La toma final completa pasó todas las aserciones.
   No se modificó la aplicación para resolverlo. La narración aclara que el análisis ya estaba
   completado; no se reconstruyó una base para simular un inicio limpio.
2. El visor PDF embebido puede quedar vacío en Chromium headless. Se conserva la captura real;
   los originales se descargaron y verificaron por hash. La guía ofrece descarga alternativa.
3. Los binarios FFmpeg/Pandoc no estaban en PATH. Se utilizó FFmpeg del paquete editorial
   imageio-ffmpeg, instalado fuera del repositorio. Los PDF se imprimen con Chromium;
   no se añadieron dependencias al producto.
4. Una instalación `npm ci` simultánea a la impresión retiró temporalmente módulos de
   Playwright y falló el cierre del navegador. Terminada la instalación, se repitió la
   impresión secuencial completa correctamente; no se conservó esa corrida como verificación.

## Instancias y privacidad

**`procureai-entrega` no recibió comandos, sesiones ni cambios de esta tarea.** No se
reiniciaron sus servicios ni se accedió a sus credenciales o recursos comerciales.
`procureai-video` sigue disponible en **http://127.0.0.1:5182/** con el caso procesado y decidido.
Credenciales exclusivamente locales en `.demo/procureai-video/credentials.json`.

La captura autentica por API sin pantallas de contraseña; no guarda trazas ni estados de sesión
en el material público. Se excluyen `.demo/`, `.local/`, volúmenes y temporales de cualquier
entrega. El corpus/reportes son ficticios. El video está publicado como asset de la release
v0.8.0; el MP4 local se conserva en `.gitignore`. No se acredita despliegue externo de la aplicación.

## Límites y trabajo futuro

La edición de material y la release del video son v0.8.0; los paquetes preexistentes conservan
versión 0.7.0. OpenAI/Langfuse reales requieren autorización/presupuesto y siguen pendientes.
No se midió ahorro de negocio ni usabilidad con usuarios nuevos. Se conserva organización
única, comparación USD, sin tasas nuevas configurables, edición/cierre, adjudicación ni envío.
No se certifica producción ni auditoría WCAG completa. El MP4 es evidencia de una demo simulada.

Los archivos listos para compartir están enumerados arriba y en el manifiesto SHA-256,
sin incluir los secretos del host. El enlace público del MP4 apunta al asset de la release existente.
