# Manual técnico · ProcureAI v0.8.0

**Arquitectura, instalación y operación local verificable.**
18 de diciembre de 2026 · [Versión PDF](pdf/TECHNICAL_MANUAL-v0.8.0.pdf).

## 1. Alcance y versión

Esta edición consolida documentación y presentación de la experiencia por procesos de compra.
No modifica servicios, API, esquema ni reglas. La edición documental es **v0.8.0**; los metadatos
preexistentes de los paquetes backend/frontend siguen en **0.7.0**. No se creó tag ni release Git.
Los documentos por hitos conservan valor histórico; para resultados actuales consulte el
[acta de esta edición](RELEASE_v0.8.0.md).

## 2. Arquitectura existente

```text
Navegador · React/TypeScript/Tailwind
                  |
            Nginx /api
                  |
          FastAPI · sesión/RBAC/CSRF
                  |
        Aplicación y puertos de adaptadores
          |                       |
  PostgreSQL                  Originales local/S3
  cola, checkpoints,              |
  versiones, auditoría       PDF/OCR en subproceso
          |
  Worker Python independiente
  LangGraph → extracción validada → dominio puro Decimal
          |
  Comparación → revisión humana → reportes versionados
```

Es un monolito modular con API y worker separados operacionalmente. `backend/app/domain`
no importa FastAPI, SQLAlchemy ni SDK IA. El dominio determina elegibilidad, duplicados,
normalización y ranking. La aplicación coordina transacciones, evidencia y revisión.
Infraestructura implementa PostgreSQL/SQLAlchemy, storage, PyMuPDF, Tesseract, OpenAI y telemetría.

LangGraph conserva la orquestación. El asistente también utiliza un grafo, pero es
extractivo/determinístico y de solo lectura. No existe agente con SQL o herramientas de escritura.
La nueva navegación agrupa recursos existentes alrededor de requisición/análisis; no crea
un nuevo servicio ni una nueva entidad de arquitectura.

### Datos y consistencia

- PostgreSQL guarda requisiciones, documentos, análisis, jobs, métricas, snapshots,
  correcciones, decisiones, usuarios/sesiones y auditoría.
- Originales locales/S3 conservan SHA-256, backend y metadatos; el original se verifica al recuperar.
- Evidencia: documento, página, cita literal y valor respaldado antes de entrar al dominio.
- Dinero con `Decimal`; JSON usa cadenas exactas. No hay equivalencias implícitas kW/kVA o COP/PRP.
- Cada corrección genera evaluación/reportes nuevos. Las decisiones guardan la revisión esperada;
  una escritura obsoleta devuelve 409. Versiones históricas son de solo lectura.
- Alembic **0005 (head)** administra el esquema; no se usa `create_all` al iniciar.

### Cola y recuperación

`POST /api/v1/analyses/{id}/execute` encola por defecto. El worker reclama con lease, heartbeat
y fencing por token. Cancelar o perder lease impide publicar resultados. Conserva checkpoints
JSON por documento y métricas; no serializa ORM, originales ni pickle. `request_id` permite
idempotencia; reutilizarlo con otro cuerpo genera 409.

Una intención IA se registra antes del envío. Si el proceso cae antes del checkpoint,
puede repetirse la llamada remota; consumo incierto queda desconocido, nunca cero.
No se promete exactly-once remoto. `ASYNC_PROCESSING=false` es compatibilidad explícita.

### PDF y OCR

PyMuPDF lee PDF; TXT exige UTF-8. Solo páginas sin texto utilizable pasan a Tesseract local.
Se conservan procedencia, cajas en puntos PDF, confianza y errores. OCR incompleto bloquea
publicación y todo OCR requiere revisión. Parser/OCR se ejecuta en subproceso desechable.
Límites duros de memoria/CPU corresponden a Linux Docker, no al host Windows.

## 3. Requisitos de instalación

Para demo: Docker Engine/Desktop Linux, Compose v2, espacio para imágenes/volúmenes y
puerto libre. La primera construcción requiere red. Solo Nginx publica un puerto loopback.
No se requiere OpenAI, MinIO ni telemetría para el recorrido simulado.

Para desarrollo sin Docker de aplicación: Python 3.12+, Node 22.12+, PostgreSQL y,
si se usa OCR, Tesseract con spa+eng. El entorno histórico verificó Python 3.13 y Node 24.

## 4. Demo aislada recomendada

Desde la raíz, en PowerShell:

```powershell
.\scripts\start-demo.ps1 -Project procureai-video -Port 5182
```

POSIX: `sh scripts/start-demo.sh procureai-video 5182`.
Abra **http://127.0.0.1:5182/**. Credenciales privadas en
`.demo/procureai-video/credentials.json`; secreto SQL en `.demo/procureai-video/demo.env`.
El script protege el directorio, valida Compose, construye, migra, siembra y comprueba salud/HTTP.
Repetir conserva datos. Esta instancia ya contiene la decisión grabada; para una primera
evaluación use otro nombre y puerto disponibles.

`compose.demo.yaml` es standalone: no combinarlo con `compose.yaml`. Tiene red privada
interna, red ingress propia y volúmenes por proyecto: database, documents, credentials, quality.
OpenAI está vacío, presupuesto de llamadas cero y telemetría desactivada.
No ejecute comandos de grabación/prueba contra `procureai-entrega`/5181.

![Análisis real en la instancia aislada](presentation/screenshots/04-analisis.png)

## 5. Desarrollo con Compose base

Puertos del entorno base: 5433 PostgreSQL, 8000 API, 5173 frontend. `.env.example` documenta
la configuración. Copiarla a `.env` es opcional; nunca versionar secretos.

```sh
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec api python -m app.bootstrap nombre.admin
```

El bootstrap pide contraseña interactivamente y solo crea el administrador inicial cuando
corresponde. Abrir `http://127.0.0.1:5173/`. Salud API:
`http://127.0.0.1:8000/health/live` y `/health/ready`; OpenAPI en `/docs`.
Los valores SQL/S3 de ejemplo son locales ficticios; no representan producción.

MinIO opcional: `docker compose --profile storage up -d --build --wait minio`.
El Dockerfile compila fuente oficial fijada por commit; el primer build puede ser largo.
Para nuevas cargas S3 configure `STORAGE_BACKEND=s3` y el endpoint/bucket apropiados.
Los documentos previos conservan su backend; no cambie/elimine storage para recuperarlos.

### Desarrollo Python/Node

Desde la raíz:

```sh
python -m venv .venv
```

Active antes el entorno virtual: PowerShell `.\.venv\Scripts\Activate.ps1`, POSIX
`source .venv/bin/activate`. Luego, desde la raíz: `python -m pip install -e './backend[test]'`.
Desde `backend/`, con `DATABASE_URL` local configurada y PostgreSQL activo:

```sh
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --reload
```

Otra terminal en `backend/`: `python -m app.worker`. En `frontend/`: `npm ci` y `npm run dev`.
Vite reenvía `/api` al backend. No ocupar los mismos puertos con Compose y procesos locales.
Para Windows, usar `127.0.0.1` en la URL SQL evita las esperas IPv6 históricas de `localhost`.

## 6. Configuración y seguridad operativa

Consulte `.env.example` para nombres y valores vigentes. Categorías principales:

| Grupo | Variables representativas |
|---|---|
| Base y storage | `DATABASE_URL`, `STORAGE_BACKEND`, `LOCAL_STORAGE_PATH` |
| Sesión | `ENVIRONMENT`, `SESSION_COOKIE_SECURE`, `CORS_ORIGINS` |
| Ejecución | `ASYNC_PROCESSING`, límites/leases del worker |
| IA | `OPENAI_API_KEY`, `OPENAI_MODEL`, `LLM_MAX_RETRIES`, `LLM_MAX_CALLS_PER_ANALYSIS` |
| Costos | `LLM_INPUT_USD_PER_MILLION`, `LLM_OUTPUT_USD_PER_MILLION` |
| Telemetría opcional | `LANGFUSE_ENABLED`, `OTEL_ENABLED`, endpoints y claves locales |

Producción requiere HTTPS en proxy, cookies Secure, orígenes explícitos y base privada.
Separar migrador de usuario runtime con `infra/runtime-role.sql`. El Compose local usa
propietario SQL y no es un despliegue de producción. ADMIN inspecciona configuración sin
secretos en `GET /api/v1/admin/config`; cambios por entorno y reinicio.

## 7. Diagnóstico y mantenimiento

Para el proyecto del video, desde la raíz, en PowerShell:

```powershell
$env:DEMO_PORT='5182'
docker compose --env-file .demo/procureai-video/demo.env -p procureai-video -f compose.demo.yaml config --quiet
docker compose --env-file .demo/procureai-video/demo.env -p procureai-video -f compose.demo.yaml ps -a
docker compose --env-file .demo/procureai-video/demo.env -p procureai-video -f compose.demo.yaml exec -T api alembic current
docker compose --env-file .demo/procureai-video/demo.env -p procureai-video -f compose.demo.yaml exec -T api alembic check
docker compose --env-file .demo/procureai-video/demo.env -p procureai-video -f compose.demo.yaml exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=5).read().decode())"
docker compose --env-file .demo/procureai-video/demo.env -p procureai-video -f compose.demo.yaml logs --tail 100 api worker
```

En POSIX anteponer `export DEMO_PORT=5182`. Para detener conservando todo:

```sh
docker compose --env-file .demo/procureai-video/demo.env -p procureai-video -f compose.demo.yaml stop
```

Conserve `.demo/` y volúmenes juntos. No usar `down --volumes` como reinicio.
Si falta el archivo local de credenciales pero existe la base, el seed falla para permitir
inspección. No sobrescriba las cuentas. Logs sanitizados y UUID de correlación ayudan al diagnóstico.

Backups: [procedimiento completo](BACKUP_RESTORE.md). Incluyen snapshot SQL consistente,
originales y manifiesto SHA-256. Restauración solo a base NUEVA `_restore_test` y directorio
nuevo; sin `DROP`, `--clean` ni destino desarrollo. Se comparan todas las tablas antes de
reubicar storage. No se declara RPO/RTO productivo medido.

## 8. API principal

Todas las rutas comerciales llevan `/api/v1`, requieren sesión; escrituras requieren CSRF.

| Recurso | Operaciones |
|---|---|
| Identidad | `/auth/login`, `/auth/me`, `/auth/logout` |
| Requisiciones | `/requisitions`, `/requisitions/{id}` |
| Documentos | `/documents/upload`, `/documents/{id}/metadata`, `/documents/{id}/original` |
| Análisis | `/analyses`, `/analyses/{id}`, `/{id}/execute`, `/{id}/execution`, `/{id}/quality` |
| Control | `/analyses/{id}/cancel`, `/analyses/{id}/retry` |
| Revisión | `/analyses/{id}/corrections`, `/{id}/decisions`, `/{id}/reviews`, `/{id}/versions` |
| Reportes | `/analyses/{id}/report?format=pdf`, `format=xlsx`, `/{id}/export.json`, `/{id}/drafts` |
| Asistente | `/ai/status`, `/ai/assistant`, fuentes versionadas autorizadas |
| Administración | `/admin/users`, `/admin/config`, `/audit` según rol |

No confundir abreviaturas `/{id}/…` de la tabla con rutas raíz. JSON monetario conserva
cadenas decimales. `version=N` selecciona evaluación persistida para reportes históricos.

## 9. Verificación reproducible

Frontend desde `frontend/`:

```sh
npm ci
npm run build
npm run test:ux
```

En Windows con memoria acotada, antes del build:
`$env:NODE_OPTIONS='--max-old-space-size=2048'`. La suite UX inicia Vite en 5190 y usa
respuestas aisladas. Sus cuatro casos live se omiten sin `UX_LIVE=true`; para activarlos use
`UX_LIVE_URL=http://127.0.0.1:5182` y `DEMO_CREDENTIALS=../.demo/procureai-video/credentials.json`.
No apunte pruebas al proyecto limpio. La [guía UX](UX_PROCESS.md) describe la cobertura histórica.

Backend desde `backend/`, entorno virtual activo:

```sh
python -m pytest -m "not integration and not storage_integration"
```

Integración exige `TEST_DATABASE_URL` de una base **exclusiva de pruebas, migrada**.
Configure `DATABASE_URL` a esa misma base solo al migrar, ejecute `python -m alembic upgrade head`,
`python -m alembic check` y `python -m pytest -m integration`. Nunca usar una base de demo o producción.
Sin la variable, se omite integración explícitamente. Red S3 exige `S3_TEST_ENDPOINT` loopback.

Linux completo: target `verification` del Dockerfile backend, con Tesseract/clientes PG.
Migraciones reversibles: `backend/scripts/verify_migrations.py` exige una base desechable
terminada en `_migration_test`. Ver comandos y evidencia histórica en
[auditoría anterior](DELIVERY_AUDIT.md) y [verificación por hitos](VERIFICATION.md).

## 10. Reproducir los materiales

Herramientas editoriales locales, fuera del runtime de la aplicación:

- `scripts/presentation/capture.mjs`: Playwright contra 5182, capturas y grabación sin login visible.
- `scripts/presentation/narrate.ps1`: voz española Windows local, sin servicio externo.
- `scripts/presentation/build_materials.py`: HTML editorial, subtítulos y montaje MP4 con FFmpeg.
- `scripts/presentation/print_pdfs.mjs`: impresión Chromium A4 con portada/índice/paginación.
- `scripts/presentation/verify.py`: enlaces locales, PDF, reportes y manifiesto de integridad.

Instrucciones exactas en [material de presentación](presentation/README.md). La captura modifica
el caso de su instancia: exige revisión 0 y registra revisión/aprobación. Para repetir use una
instancia nueva y adapte explícitamente las constantes del script; no resetee la entrega limpia.

## 11. Decisiones y límites

Consulte [arquitectura detallada](ARCHITECTURE.md), [ADR](adr/0008-durable-document-processing-m6.md)
y [seguridad y costos](SECURITY_AND_COSTS.md). Los ADR son la fuente histórica de decisiones;
el índice de archivos en `docs/adr/` conserva los títulos originales.
Pendientes funcionales: tasas nuevas, edición/cierre de compras, multi-tenant, identidad avanzada,
antimalware y validación externa autorizada de OpenAI/Langfuse. No se amplía arquitectura en esta edición.
