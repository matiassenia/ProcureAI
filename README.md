# ProcureAI · v0.8.0

### Compras con evidencia. Comparación clara. Decisión humana.

ProcureAI reúne requisitos, cotizaciones, análisis y revisión en un **proceso de compra**.
Convierte documentos en una comparación trazable y conserva la evidencia que respalda cada
dato. La recomendación se somete a una persona: no hay adjudicación ni envío automático.

**[Guía para evaluadores](docs/EVALUATOR.md)** ·
**[Video narrado · 4 min](https://github.com/matiassenia/ProcureAI/releases/download/v0.8.0/ProcureAI-v0.8.0-Orinoco.mp4)** ·
**[Entregables y verificación](docs/RELEASE_v0.8.0.md)**

## El problema empresarial

Comparar cotizaciones exige leer condiciones heterogéneas, detectar datos ausentes, comprobar
equivalencias técnicas y justificar por qué una oferta es preferible. Una hoja de cálculo
sin fuentes puede ocultar duplicados, conversiones injustificadas y decisiones sin historial.

## La solución

Un expediente de compra con seis etapas y un asistente contextual:

**Requisitos → Cotizaciones → Análisis → Comparación → Revisión humana → Decisión y reportes.**

La interfaz muestra el siguiente paso y su responsable. Cada dato extraído conserva documento,
página y cita. Las reglas comerciales son determinísticas; los cambios humanos quedan
versionados. El asistente consulta el mismo proceso y cita fuentes sin modificarlo.

![Proceso Orinoco: requisitos y seis etapas](docs/presentation/screenshots/02-requisitos.png)

## Inicio rápido

Requisitos: Docker Desktop/Engine Linux, Compose v2 y puerto 5180 libre. Desde la raíz:

```powershell
.\scripts\start-demo.ps1
```

Linux/macOS: `sh scripts/start-demo.sh`. Abrir **http://127.0.0.1:5180/**.
El primer build requiere red para imágenes/dependencias. El script valida Compose, migra,
precarga cuatro PDF ficticios y espera salud/HTTP. Contraseñas generadas localmente en
`.demo/procureai-demo/credentials.json`; no compartir ese archivo.

Ingrese como Compras (`demo.procurement`), abra el caso Orinoco e inicie el análisis si está
preparado. Para guardar revisión y decisión, cambie a Evaluador (`demo.reviewer`).
Los usuarios de Auditoría y Administración están descritos en la guía.
Repetir el script conserva datos; una evaluación nueva necesita otro proyecto y puerto.

La instancia del video es **procureai-video / 5182** y contiene la decisión demostrada.
La instancia limpia preexistente **procureai-entrega / 5181** se conserva sin usarla para este trabajo.

## Caso Orinoco: resultados verificables

Requisito: generador de al menos **1.200 kW COP**.

| Oferta | Resultado | USD normalizados | Entrega | Observación |
|---|---|---:|---:|---|
| A | Cumple | 185000.00 | 21 días | Garantía 12 meses; recomendada |
| B | Requiere aclaración | 160000.00 | 14 días | 1500 kVA PRP; garantía ausente |
| C | Cumple | 187000.00 | 35 días | EUR 170000; garantía ausente |
| A2 | Duplicado de A | 185000.00 | 21 días | Excluida del ranking |

Ranking **A → C**. Tasa **ficticia explícita del caso**: EUR/USD 1,10. No se asumen
equivalencias kW/kVA ni COP/PRP. Las requisiciones nuevas no heredan esa tasa.

![Comparación con evidencia, faltantes y duplicados](docs/presentation/screenshots/05-comparacion.png)

**La demo es simulada, sin LLM.** Los PDF se leen realmente con PyMuPDF; un parser local
reconoce líneas del corpus ficticio. OpenAI es un modo separado, explícito, sin fallback;
no se ejecutaron llamadas OpenAI/Langfuse reales. Fixtures es un tercer modo de manifiesto manual.

## Funcionalidades existentes

- Procesos por nombre con requisitos tipados, cotizaciones y análisis asociados.
- Originales PDF/TXT privados, hashes, páginas/citas y validación de evidencia.
- Extracción simulada u OpenAI explícitas; OCR Tesseract local cuando falta texto utilizable.
- Comparación con Decimal, duplicados, faltantes y borradores de aclaración no enviados.
- Worker durable con cola PostgreSQL, leases, cancelación, recuperación y checkpoints.
- Revisión/corrección con motivo, control de concurrencia, decisiones e historial versionado.
- Reportes PDF/Excel/JSON/TXT desde versiones persistidas.
- Asistente contextual extractivo/determinístico con fuentes, sesión y permisos existentes.
- Sesiones, RBAC de cuatro roles, CSRF, auditoría y telemetría opcional de metadatos.
- Benchmark ficticio y límites/reservas de consumo IA por intento.

![Asistente contextual con versión, fuentes y cero llamadas IA](docs/presentation/screenshots/09-asistente.png)

## Arquitectura

```text
React / TypeScript → Nginx → FastAPI → aplicación → dominio puro (Decimal)
                               |              |
                         PostgreSQL       storage local / S3
                         cola/versiones        |
                               |          PDF / OCR aislado
                         worker Python
                         LangGraph → validación → evaluación → revisión humana
```

Monolito modular con API y worker independientes. El dominio no depende de HTTP, ORM ni
SDK IA. Alembic administra el esquema; revisión actual **0005**. Los ADR documentan las
decisiones existentes. Esta edición documental no añade funcionalidades ni cambia arquitectura.

## Verificación real

| Evidencia | Resultado y alcance |
|---|---|
| Captura actual Playwright con backend real | Diez escenas; seis etapas y asistente; 4 hashes correctos; ranking A → C; revisión/aprobación; cuatro reportes; 0 errores de página; 0 llamadas IA |
| Frontend actual | `npm run build` correcto; suite UX final: **19 aprobadas, 0 omitidas** (15 aisladas + 4 roles contra backend real) |
| Operación actual de la instancia de video | Compose válido, Alembic 0005, readiness/HTTP correctos |
| Auditoría histórica previa | **191 backend + 12 E2E + 1 recorrido de entrega** aprobados; no se atribuyen a una nueva corrida completa |
| Benchmark simulado histórico | **49/63 campos (77,78 %)**; evidencia 100 %; no mide OpenAI |

Detalle, incidencias, verificación de archivos y límites en
**[RELEASE_v0.8.0.md](docs/RELEASE_v0.8.0.md)**. Auditoría histórica:
[DELIVERY_AUDIT.md](docs/DELIVERY_AUDIT.md). No se acredita CI remoto ni producción.

## Pruebas

Desde `frontend/`:

```sh
npm ci
npm run build
npm run test:ux
```

Desde `backend/`, con entorno virtual y dependencias instaladas:

```sh
python -m pytest -m "not integration and not storage_integration"
```

Integración requiere `TEST_DATABASE_URL` a una base **exclusiva de pruebas y migrada**.
Nunca apuntar a demos ni producción. Instalación Python, Compose base, worker, migraciones,
OCR/S3 y operación completa en el [manual técnico](docs/TECHNICAL_MANUAL.md).

## Limitaciones explícitas

Organización única; sin ACL por documento ni multi-tenant. Motor de comparación USD,
sin tasas nuevas configurables; requisiciones sin edición/cierre. Parser simulado limitado
al corpus; OpenAI/Langfuse reales pendientes de autorización y verificación. Asistente
determinístico, sin síntesis libre ni escritura. Sin adjudicación/envío automático.
Pendientes MFA/SSO, antimalware y operación productiva. No se midió ahorro empresarial.
El soporte verificado de navegador es Chromium; no hay certificación WCAG exhaustiva.

## Manuales y material listo para compartir

| Documento | Lectura | PDF |
|---|---|---|
| Guía del evaluador | [Markdown](docs/EVALUATOR.md) | [PDF](docs/pdf/EVALUATOR-v0.8.0.pdf) |
| Manual de usuario | [Markdown](docs/USER_MANUAL.md) | [PDF](docs/pdf/USER_MANUAL-v0.8.0.pdf) |
| Manual técnico | [Markdown](docs/TECHNICAL_MANUAL.md) | [PDF](docs/pdf/TECHNICAL_MANUAL-v0.8.0.pdf) |
| Seguridad, costos y límites | [Documento](docs/SECURITY_AND_COSTS.md) | — |
| Trazabilidad Orinoco | [Matriz](docs/REQUIREMENTS_TRACEABILITY.md) | — |

[Video MP4 narrado y subtitulado](https://github.com/matiassenia/ProcureAI/releases/download/v0.8.0/ProcureAI-v0.8.0-Orinoco.mp4) ·
[Subtítulos SRT](docs/presentation/ProcureAI-v0.8.0-Orinoco.es.srt) ·
[Guion y reproducción](docs/presentation/README.md) ·
[Arquitectura detallada](docs/ARCHITECTURE.md) · [Backup/restore](docs/BACKUP_RESTORE.md) ·
[CI](docs/CI.md) · [Alcance original y ampliado](docs/ROADMAP.md).

v0.8.0 identifica esta edición de documentación/presentación; los metadatos de paquetes
preexistentes siguen en 0.7.0. El video está publicado como asset de la release v0.8.0;
el MP4 local se conserva en `.gitignore`. No se acredita despliegue externo de la aplicación.
