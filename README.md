# ProcureAI

Base de una plataforma de gestión documental, procura y evaluación trazable de ofertas.
**Fases 1 y 2, M3, M4, base M5, M6 y M7 integrados.** Motor determinístico, documentos PDF/TXT,
almacenamiento local/S3, extracción estructurada, workflow LangGraph e interfaz empresarial
con requisiciones y revisión humana persistida/versionada. M6 incorpora OCR Tesseract local,
worker durable PostgreSQL, reportes PDF/Excel y recuperación aislada con hashes.
M7 incorpora reservas IA persistidas, benchmark ficticio, JSON/CSV y asistente extractivo
con fuentes versionadas bajo sesión/RBAC/CSRF M5.
La demo sin credenciales de IA y la simulación permanecen disponibles tras login. Ningún modo adjudica
ni envía comunicaciones. La extracción OpenAI requiere selección explícita y credencial.

## Inicio rápido con Docker

Requisitos: Docker Engine/Desktop con Compose v2. Puertos libres: 5433, 8000 y 5173.
Los valores por defecto son credenciales ficticias para uso local. `.env.example` documenta
las variables; se puede copiar a `.env` para personalizarlas (no se versiona).

```sh
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
```

Crear el primer administrador (contraseña interactiva, sin valor predeterminado):

```sh
docker compose exec api python -m app.bootstrap nombre.admin
```

Abrir **http://localhost:5173** e iniciar sesión. El Dashboard muestra conteos de la base local.
En **Demo fixtures**, pulsar **Ejecutar demo con fixtures** para el caso histórico.
La migración se ejecuta como tarea previa al arranque de la API; no hay `create_all`.

En **Documentos**, seleccionar los cuatro archivos incluidos en
`backend/fixtures/pdf/`, pulsar **Cargar documentos** y después **Analizar documentos cargados**.
El proveedor por defecto es **Simulado · Sin IA ni credenciales**. Se procesa realmente
el PDF con PyMuPDF; el simulado interpreta líneas reconocidas sin usar un modelo de IA.

| Servicio | Dirección | Estado comprobado |
|---|---|---|
| Frontend React vía Nginx | http://localhost:5173 | HTTP y Playwright |
| FastAPI / OpenAPI | http://localhost:8000/docs | HTTP y evaluación persistida |
| Liveness / readiness | `/health/live`, `/health/ready` en API | Revisión requerida `0005` |
| PostgreSQL | `127.0.0.1:5433` | Salud, migraciones e integración |
| MinIO opcional | `127.0.0.1:9000` / consola `:9001` | Salud HTTP y flujo S3 real comprobados |

MinIO está integrado como almacenamiento opcional, en el perfil `storage`:

```sh
docker compose --profile storage up -d --build --wait minio
curl --fail http://127.0.0.1:9000/minio/health/live
```

La descarga binaria anterior siguió fallando (401). El README oficial indica distribución
desde fuente; `infra/minio/Dockerfile` compila el commit oficial
`07c3a429bfed433e49018cb0f78a52145d4bedeb` (etiqueta `RELEASE.2025-09-07T16-13-09Z`).
La primera compilación necesita red y puede tardar varios minutos; tiene cachés y paralelismo
acotado. El perfil base no compila ni necesita MinIO. Investigación y evidencia en
`docs/VERIFICATION.md`; no se usa una imagen de terceros como sustitución silenciosa.

Para guardar nuevas cargas en MinIO, en PowerShell:

```powershell
$env:STORAGE_BACKEND='s3'
docker compose --profile storage up -d --build --wait
```

En bash: `STORAGE_BACKEND=s3 docker compose --profile storage up -d --build --wait`.
Compose usa `http://minio:9000`; desde el host el endpoint es `http://127.0.0.1:9000`.
Los originales locales y PostgreSQL tienen volúmenes persistentes; cada documento conserva
su backend. Mantener bucket y ubicación configurados para poder recuperar originales previos.

Para detener la demo conservando evaluaciones:

```sh
docker compose down
```

## Caso demostrable

| Oferta | Resultado técnico | Precio USD | Entrega | Garantía | Comparación |
|---|---|---:|---:|---|---|
| A | Cumple: 1200 kW COP | 185000.00 | 21 días | 12 meses | Primera |
| B | Requiere aclaración: 1500 kVA PRP | 160000.00 | 14 días | No indicada | Excluida |
| C | Cumple: 1250 kW COP | 187000.00 | 35 días | No indicada | Segunda |
| A2 | Cumple técnicamente | 185000.00 | 21 días | 12 meses | Duplicado de A, excluido |

C usa la tasa ficticia explícita EUR→USD 1.10. A es más barata y más rápida que C.
Garantía ausente es un hallazgo, no un incumplimiento de un requisito que solo exige potencia.
El ranking ordena precio y luego plazo; la recomendación A está **pendiente de revisión humana**.

## API

La salud es pública. `/api/v1` requiere sesión; escrituras, además, CSRF.
Ejemplo Python interactivo sin contraseñas en argv ni archivos:

```python
import getpass
import httpx
with httpx.Client(base_url="http://127.0.0.1:8000") as client:
    login = client.post("/api/v1/auth/login", json={
        "username": input("Usuario: "), "password": getpass.getpass()})
    login.raise_for_status()
    client.headers["X-CSRF-Token"] = login.json()["csrf_token"]
    result = client.post("/api/v1/demo/evaluations", json={"mode": "fixtures"})
    result.raise_for_status()
    print(result.json()["id"])
    client.post("/api/v1/auth/logout").raise_for_status()
```

Endpoints:

- `POST /api/v1/demo/evaluations`: exige `mode=fixtures`, crea snapshot persistido.
- `GET /api/v1/evaluations/{uuid}`: recupera la ejecución, fuentes, reglas y motivos.
- `GET /api/v1/documents/{id}`: recupera texto original fixture y hash.
- `DEMO_FIXTURES_ENABLED=false` deshabilita nuevas ejecuciones de demo.

Los importes de JSON son cadenas decimales. A y A2 tienen IDs distintos y el mismo hash;
la relación de duplicado y ambos documentos se conservan en PostgreSQL.

### API documental M3

| Método y ruta | Función |
|---|---|
| `POST /api/v1/documents/upload` | Multipart `file`; guarda original y metadatos |
| `GET /api/v1/documents/{id}/metadata` | Nombre, hash, tamaño, backend, páginas, bloques y errores |
| `GET /api/v1/documents/{id}/original` | Descarga verificada por hash del original |
| `POST /api/v1/analyses` | Crea solicitud idempotente por `request_id` UUID |
| `POST /api/v1/analyses/{id}/execute` | Encola idempotentemente para el worker LangGraph |
| `GET /api/v1/analyses/{id}` | Estado, pasos, resultados, citas y consumo |
| `GET /api/v1/analyses/{id}/report` | Reporte comparativo JSON con evidencias |
| `GET /api/v1/analyses/{id}/report?download=true` | Reporte TXT descargable |
| `GET /api/v1/analyses/{id}/drafts` | Consultas no enviadas |

Ejemplo después de cargar documentos y obtener sus IDs:

```json
{
  "request_id": "52ffbd95-cd71-4dca-a2f1-ec4198450001",
  "provider": "simulated",
  "scenario": "generator_demo_v1",
  "documents": [
    {"document_id": "ID_DEVUELTO_EN_LA_CARGA", "offer_id": "A"}
  ]
}
```

`scenario` identifica explícitamente el requisito y cambio ficticios del caso. Opcionalmente
`requisition_id` vincula el análisis al requisito creado por el usuario, sin aplicar tasas
ficticias a esa requisición. No se incorporan tasas de mercado. Se admiten hasta diez documentos con IDs
y etiquetas únicos. Mismo UUID con otra solicitud devuelve 409; repetir una ejecución
terminal devuelve el resultado sin nuevas llamadas. Los estados son `queued`, `running`,
`pending_human_review`, `failed` y `cancelled`. No hay procesamiento comercial de resultados parciales.
El worker recupera trabajos interrumpidos tras vencer su lease, con límite de intentos y checkpoints
por documento. Una llamada IA puede repetirse si el proceso cae antes de guardar su checkpoint;
su consumo incierto permanece explícito. Garantías detalladas en ADR 0008.

### Modos de extracción

- **Fixtures:** manifiesto manual anterior con TXT versionados; no ingesta ni extracción LLM.
- **Simulado:** PDF/TXT reales → texto → parser reproducible de líneas `Potencia:`, `Precio:`,
  `Entrega:` y `Garantía:` del corpus ficticio. Patrones no reconocidos o ambiguos quedan nulos.
  No usa nombres de archivo para inventar valores ni informa tokens/costos reales.
- **OpenAI:** mismo recorrido y validaciones con salida JSON estructurada del proveedor.
  Requiere `OPENAI_API_KEY` en el backend y selección `provider=openai`. No hay fallback.

Configuración en `.env.example`: `OPENAI_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_TOKENS`,
`LLM_MAX_RETRIES` y tarifas opcionales `LLM_INPUT_USD_PER_MILLION` /
`LLM_OUTPUT_USD_PER_MILLION`. Sin uso completo y ambas tarifas, el costo estimado es nulo
(desconocido). Timeouts/conexión/429/5xx tienen reintentos limitados; errores de evidencia
y esquema terminan el flujo. El SDK no añade reintentos ocultos.

Los campos ausentes son `null`. Cada valor presente se valida contra una cita literal,
página y valor respaldado; las ubicaciones se calculan en el servidor. Números del corpus
español usan punto de miles y coma decimal; el valor estructurado usa cadena decimal canónica.
Documentos de proveedores son datos no confiables, no instrucciones. No se habilitan herramientas
al modelo ni envío de mensajes. Los borradores y reportes son determinísticos.

### Límites y observabilidad

Por defecto: 5 MiB/archivo, 50 páginas y 60.000 caracteres/documento. Nombre, extensión,
tipo MIME, firma PDF y codificación TXT se validan; no se admiten rutas. El análisis valida
la estructura PDF y rechaza corrupción/cifrado. Páginas sin texto utilizable usan OCR Tesseract
local dentro de un subproceso acotado. OCR incompleto conserva páginas/errores y bloquea resultados.
Se conserva el original cuando un análisis falla. No se ejecuta contenido documental.

Métricas por intento: ejecución, documento, proveedor, modelo, latencia, reintento, código
de error, tokens y costo estimado cuando corresponda. En simulado `real_calls=0`, tokens
y costo nulos. El texto completo solo permanece en almacenamiento local/S3 y PostgreSQL.
La exportación Langfuse es opt-in (`LANGFUSE_ENABLED` y claves); recibe únicamente una lista
permitida de metadatos, nunca nombres, documentos, citas ni respuestas. En Compose, Langfuse
en el host requiere `LANGFUSE_BASE_URL=http://host.docker.internal:3000`. No se verificó un
servidor Langfuse real ni se efectuaron llamadas OpenAI reales en esta entrega.

## Desarrollo local

Python 3.12+ y Node 22.12+ (verificado con Python 3.13.5 y Node 24.15.0).

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e './backend[test]'
docker compose up -d postgres
cd backend
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --reload
# En otra terminal desde backend: python -m app.worker
```

En otra terminal, desde `frontend`:

```sh
npm ci
npm run dev
```

Vite reenvía `/api` al backend. No ejecutar simultáneamente servidores locales y
contenedores que ocupen los mismos puertos. En Windows se usa `127.0.0.1` en la URL
SQL para evitar esperas de resolución/conexión IPv6 de `localhost`.

## Pruebas

Diagnóstico del registro de PostgreSQL, condiciones de arranque de GitHub Actions y
configuración opcional de Secrets: [docs/CI.md](docs/CI.md).

Backend sin integración (desde `backend`, entorno virtual activo):

```sh
python -m pytest -m "not integration and not storage_integration"
```

Integración contra **una base separada terminada en `_test`**, nunca datos de producción:

```sh
# Desde la raíz, con PostgreSQL de Compose arrancado; crear solo una vez:
docker compose exec -T postgres createdb -U procureai procureai_test
```

Desde `backend`, en PowerShell:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai_test?connect_timeout=5'
$env:DATABASE_URL=$env:TEST_DATABASE_URL
python -m alembic upgrade head
python -m alembic check
python -m pytest
# Solo integración: python -m pytest -m integration
Remove-Item Env:DATABASE_URL
```

En bash, usar `export TEST_DATABASE_URL='...'` y `DATABASE_URL="$TEST_DATABASE_URL" python -m alembic upgrade head`.
Las pruebas usan transacciones revertidas y savepoints; no borran tablas ni datos existentes.
Sin `TEST_DATABASE_URL`, las pruebas de integración se omiten explícitamente.

Para incluir MinIO real, definir también `S3_TEST_ENDPOINT=http://127.0.0.1:9000`. Solo se
admiten endpoints de prueba loopback; cada prueba crea y elimina su propio bucket temporal.
Sin esa variable las dos pruebas de red MinIO se omiten; las pruebas del adaptador con Stubber
siguen ejecutándose. Nunca se necesitan credenciales OpenAI para la suite.

Reversibilidad de migraciones conservando un documento y evaluación anteriores a M3:

```powershell
# Crear una vez desde la raíz; es una base desechable exclusiva de esta comprobación.
docker compose exec -T postgres createdb -U procureai procureai_m3_migration_test
$env:MIGRATION_TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai_m3_migration_test?connect_timeout=5'
python backend/scripts/verify_migrations.py
```

El script comprueba ciclos desde 0001/0002/0003/0004 hasta 0005 solo en una base
terminada en `_migration_test`, conservando datos anteriores y la atribución histórica M4.
La reversión elimina datos de hitos posteriores en esa base desechable, no toca la demo.

Frontend y smoke E2E (desde `frontend`, con la demo completa en ejecución):

```sh
npm ci
npm run build
npx playwright install chromium
# Activar provisionamiento efímero explícito: E2E_PROVISION_LOCAL=true
npm run test:e2e
```

En este host Windows la ejecución final usó `NODE_OPTIONS='--max-old-space-size=128 --max-semi-space-size=1'`
por presión de memoria; comandos e incidencias reproducidos en `docs/VERIFICATION.md`.

Los ocho E2E históricos M5 cubren fixtures, errores HTTP, cuatro PDF con reporte/consultas, PDF corrupto,
requisiciones, revisión/corrección, decisiones, concurrencia en dos pestañas, versiones y navegación
responsive y login/logout, con un worker para acotar memoria. La suite backend histórica M4 dio **105 passed**
con PostgreSQL y MinIO locales. GitHub Actions reproduce estos pasos; su ejecución remota queda
pendiente hasta subir el repositorio.

## Estructura y decisiones

```text
AGENTS.md                      Convenciones
.env.example / compose.yaml    Configuración local y servicios
backend/
  app/domain/                  Modelos, referencias y evaluación pura
  app/application/             Fixtures, contratos y coordinación
  app/infrastructure/          Configuración, SQLAlchemy y PostgreSQL
  app/api/ / app/main.py        HTTP, esquemas y salud
    migrations/                  Alembic 0001–0005
  fixtures/                    A, B, C, A2 y escenario TXT; cuatro PDF en pdf/
  scripts/                     Generación de PDF y comprobación de migraciones
  tests/                       Reglas, extracción, proveedores, API, PostgreSQL y S3
frontend/
  src/                         UI, tabla, hallazgos y evidencia
  src/components/ui/button.tsx  Componente local patrón shadcn/ui
  tests/                       Smoke Playwright
.github/workflows/ci.yml        Verificación automática básica
infra/minio/Dockerfile         Imagen local desde fuente oficial fijada
docs/
  ARCHITECTURE.md               Límites, datos y seguridad
  ROADMAP.md                    Ejercicio de tres horas y portfolio ampliado
  VERIFICATION.md               Evidencia real de esta ejecución
   adr/                         Decisiones 0001–0010
```

## Recorrido M4

1. **Requisiciones:** crear título, descripción, potencia mínima, unidad y régimen. La moneda
   admitida es USD, base actual del motor. El requisito queda identificado como aporte manual.
2. Abrir la requisición y **Cargar ofertas para esta requisición**, cargar PDF/TXT y procesar
   con **Simulado · Sin IA ni credenciales**. Sin selección se usa el escenario ficticio explícito.
3. **Abrir revisión persistida:** comparar precio original/normalizado, diferencia en USD,
   potencia/régimen, entrega, garantía, faltantes, elegibilidad y duplicados. Acceder a la oferta
   para revisar el original, su página y los campos con citas.
4. Confirmar con cita válida o corregir como dato manual sin evidencia documental; indicar motivo.
   Se conserva valor original, anterior y nuevo, fuente, UUID y fecha. Cada cambio reevalúa
   mediante el motor determinístico y regenera reporte/borradores en una versión nueva.
5. Registrar decisión justificada: pendiente, requiere aclaración, revisado, recomendación
   aprobada o rechazada. Para aprobar debe existir recomendación y registrarse antes «Revisado».
   Corregir después vuelve a pendiente sin borrar decisiones previas.
6. Consultar historial/versiones; las históricas son de solo lectura y están marcadas como
   obsoletas. Descargar reportes y consultas TXT o copiar borradores. No hay envío.

Las revisiones anteriores a M5 conservan **entorno de desarrollo, sin identidad autenticada**;
las nuevas registran el UUID del usuario autenticado.
`expected_revision` es obligatorio para escribir; una revisión obsoleta devuelve **409** y
requiere recarga explícita. Aprobar una recomendación no crea una orden de compra.

### API M4

| Método y ruta | Función |
|---|---|
| `GET /api/v1/dashboard` | Conteos SQL reales |
| `POST /api/v1/requisitions` | Crear requisito técnico manual; `minimum_power` como cadena decimal |
| `GET /api/v1/requisitions` | Listar con `q`, `status=open`, `offset`, `limit` (máximo 100) |
| `GET /api/v1/requisitions/{id}` | Detalle y fechas |
| `GET /api/v1/analyses` | Listar con `status`, `review_state`, `requisition_id`, `offset`, `limit` |
| `POST /api/v1/analyses/{id}/corrections` | Corregir/confirmar y generar nueva evaluación transaccional |
| `POST /api/v1/analyses/{id}/decisions` | Decisión con justificación y revisión esperada |
| `GET /api/v1/analyses/{id}/reviews` | Historial paginado de decisiones y cambios |
| `GET /api/v1/analyses/{id}/versions` | Índice paginado con versión actual |
| `GET /api/v1/analyses/{id}/versions/{version}` | Snapshot, reporte y consultas históricos |
| `GET /api/v1/analyses/{id}/comparison` | Diferencias monetarias Decimal respecto a la recomendación |
| `GET /api/v1/analyses/{id}/report?version=1&download=true` | Reporte histórico TXT; sin `version`, última evaluación |
| `GET /api/v1/analyses/{id}/drafts?version=1&download=true` | Consultas históricas TXT; sin `version`, última evaluación |

Ejemplo de corrección manual:

```json
{"expected_revision":0,"offer_id":"A","field":"price","origin":"manual","value":"200000","reason":"Precio aportado para revisión comercial"}
```

Confirmar usa `origin=confirmed` y `evidence={"value":"1200","page":1,"quote":"Potencia: 1200 kW COP"}`
del mismo valor. Se valida contra el documento original. Modo manual no admite evidencia.
Valor nulo manual elimina el campo actual, conservando el original y las versiones anteriores.

## M7: calidad y asistente de procura

- **Asistente de procura:** consultas sobre requisiciones, ofertas, elegibilidad, importes,
  faltantes, evidencia, decisiones, historial y consultas pendientes. Respuestas determinísticas
  con fuentes y versión; sin síntesis libre ni herramientas de escritura. Selección de intención
  local y tipo explícito de consulta. No necesita OpenAI ni consume tokens conversacionales.
- **Identidad:** sesión M5 HttpOnly, CSRF y cuatro roles existentes. Lecturas en organización
  única; decisiones para ADMIN/REVIEWER/AUDITOR y calidad solo ADMIN. Sin credenciales paralelas.
- **Calidad de IA:** panel administrativo con métricas, distinción real/simulado y exportación.
  Diez documentos ficticios independientes del escenario inicial; oráculo manual versionado.
- **OpenAI:** presupuesto por ejecución para llamadas/tokens/costo estimado, reserva previa
  a cada intento y semáforo por proceso. Prompts versionados por contenido y modelos resueltos
  trazables; no hay fallback silencioso. Langfuse opcional exporta solo metadatos.

Desde `backend`, con entorno virtual activo y Langfuse desactivado:

```sh
python scripts/evaluate_models.py --provider simulated
```

Guarda JSON/CSV en `backend/.local/quality`. El simulado no mide calidad de un LLM real.
Resultado ejecutado: **49/63 campos correctos (77,78 %)**, evidencia respaldada **100 %**,
detección de faltantes **100 %**, afirmaciones indebidas **0 %**, respuestas inválidas **0 %**,
cero llamadas reales, tokens/costo nulos. El PDF escaneado se evalúa como rechazo esperado de
ingestión y no como extracción LLM. Estos resultados describen exclusivamente el parser simulado.

Configuración de identidad, API, definición de métricas, comparación de prompts, límites y
**procedimiento de smoke real autorizado y con presupuesto**: [docs/M7.md](docs/M7.md).
Decisiones en [ADR 0010](docs/adr/0010-m7-quality-read-assistant.md).
Integración sobre M5/M6, conflictos y resultados exactos: [informe M7](docs/M7_INTEGRATION.md).

## Alcance pendiente y próximos hitos

**M5:** autenticación/RBAC, auditoría y observabilidad incorporadas; límites abajo.
**M6:** OCR local, reportes PDF/Excel, ejecución durable y restauración aislada incorporados.
Permanecen pendientes tasas configurables, edición/cierre de requisiciones,
prueba externa OpenAI y verificación de Langfuse real. El motor actual compara en USD;
ofertas EUR de requisiciones nuevas quedan no comparables sin una tasa explícita implementada.
La demo fixtures sigue independiente; la revisión editable corresponde al análisis documental.
Resultados ejecutados, hallazgos de seguridad y límites en `docs/VERIFICATION.md`.

## Seguridad y operación M5

Una sola organización, sin aislamiento multi-tenant. Lecturas comerciales requieren
autenticación, incluidos originales, fixtures, reportes e historial. Permisos en backend:

| Rol | Lectura de expedientes/evidencias | Requisiciones, documentos, análisis | Correcciones y decisiones | Usuarios / auditoría |
|---|---|---|---|---|
| ADMIN | Sí | Sí | Sí | Gestión / lectura |
| PROCUREMENT | Sí | Sí | No | No |
| REVIEWER | Sí | No | Sí | No |
| AUDITOR | Sí | No | No | Solo lectura de auditoría |

Los roles de lectura ven evidencia de la organización para auditar reportes. Sin ACL por
documento ni propiedad individual. ADMIN gestiona cuentas por API (sin pantalla administrativa):
`GET/POST /api/v1/admin/users`, `POST /api/v1/admin/users/{uuid}` con `role`, `active` y
`password` opcional; `POST /api/v1/admin/users/{uuid}/revoke`. Alta exige `username`, `password`
(12–256 caracteres) y `role`. Usar cliente autenticado, `getpass.getpass()` y CSRF.
`GET /api/v1/audit?offset=0&limit=20` reservado a ADMIN/AUDITOR.
`GET /api/v1/admin/config` permite a ADMIN inspeccionar configuración efectiva sin secretos;
los cambios operativos se realizan mediante entorno y reinicio, no desde una API mutable.

Argon2id, sesiones de 8 horas por defecto, cookie HttpOnly/SameSite Strict y revocación SQL.
`GET /api/v1/auth/me` recupera identidad/CSRF tras recarga. Logout y cambios de acceso revocan.
Cinco intentos por cuenta/15 min y veinte por IP/15 min; rate limit autenticado 300/min.
Fallos no revelan si existe la cuenta. Crear ADMIN solo cuando no hay usuarios activos;
si ya los hay, gestionar con ADMIN existente. No se borra ni reasigna historia M4.

Sin Docker, desde `backend`, después de Alembic: `python -m app.bootstrap nombre.admin`.
Producción requiere `ENVIRONMENT=production`, `SESSION_COOKIE_SECURE=true`, orígenes HTTPS
explícitos y `DATABASE_URL` privada. TLS en proxy. Separar migrador del usuario SQL
runtime con `infra/runtime-role.sql` (contraseña por prompt `psql`, nunca predeterminada).
Compose es demo local, con credenciales SQL/S3 ficticias y propietario SQL;
no constituye configuración de producción. Configuración operativa administrada por entorno.

Auditoría append-only y revisiones/versiones/evaluaciones protegidas por triggers contra
UPDATE/DELETE/TRUNCATE. El propietario SQL puede retirarlos; no es archivo WORM.
Logs JSON sin cuerpos/query/secretos y correlation IDs UUID. `OTEL_ENABLED=true` habilita
trazas/métricas OTLP HTTP hacia `OTEL_ENDPOINT`; desactivado por defecto, igual que Langfuse.
Sin instrumentar automáticamente prompts, SQL ni respuestas. Métricas HTTP, errores y latencia;
ejecuciones e intentos IA con modelo, tokens, costo estimado, errores y reintentos sanitizados.

`LLM_MAX_CALLS_PER_ANALYSIS` reserva reintentos antes de llamar; `LLM_MAX_INPUT_CHARS`
limita texto total. Salida/timeout/reintentos configurables. Sin cuota monetaria global.
PDF mantiene 5 MiB/50 páginas/60.000 caracteres y añade tope de 100.000 objetos internos.
M6 añade aislamiento de recursos del parser en Linux y recuperación durable. Pendientes:
antimalware, MFA/SSO, retención y alertas operativas.

E2E locales, desde `frontend`:

```powershell
$env:E2E_PROVISION_LOCAL='true'
npm run test:e2e
```

Provisiona explícitamente en Compose una cuenta ADMIN aleatoria de desarrollo, sin imprimir
contraseña; al terminar la desactiva y revoca sesiones, preservando historial. Alternativamente
usar `E2E_USERNAME`/`E2E_PASSWORD` efímeros de pruebas. No se guardan trazas Playwright
con credenciales. Si se interrumpe forzosamente la suite, revisar/desactivar cuentas `e2e-*`.
CI analiza dependencias y secretos sin ignorar hallazgos. Ver resultados en VERIFICATION;
pasar pruebas funcionales no equivale a estar listo para producción.

El alcance de tres horas original y el desarrollo ampliado se distinguen en [ROADMAP](docs/ROADMAP.md).

## Operación documental M6

```sh
docker compose up -d --build --wait api worker frontend
docker compose logs --tail 100 worker
```

La API responde a `execute` sin esperar OCR/IA. El frontend sondea progreso, calidad por página,
historial, errores y consumo; deja de sondear al alcanzar un estado terminal. ADMIN/PROCUREMENT
pueden cancelar y autorizar reintentos dentro del máximo. Lectura y descargas conservan RBAC M5.
`ASYNC_PROCESSING=false` habilita exclusivamente compatibilidad síncrona explícita; la regresión
histórica la utiliza y las pruebas M6 ejercitan el worker real por separado.

| Ruta adicional | Función |
|---|---|
| `GET /analyses/{id}/execution` | Estado de trabajo, intentos, máximo e historial |
| `GET /analyses/{id}/quality` | Páginas, procedencia nativa/OCR, confianza y fallos |
| `POST /analyses/{id}/retry` | Reintento autorizado de un fallo registrado |
| `POST /analyses/{id}/cancel` | Cancelar pendiente/en procesamiento; invalida token |
| `GET /analyses/{id}/report?format=pdf` | PDF ReportLab, versión actual o `version=N` |
| `GET /analyses/{id}/report?format=xlsx` | Excel openpyxl de seis hojas, versionado |
| `GET /analyses/{id}/export.json` | JSON descargable, decimales exactos y contexto |

Todas las rutas anteriores llevan prefijo `/api/v1`. TXT conserva `report?download=true`.
PDF/Excel usan únicamente snapshots persistidos y validados. Los textos Excel siempre son
strings, nunca fórmulas; las columnas de importes exactos complementan la precisión numérica
limitada de Excel. No se reevalúa ni se llama a IA al descargar un informe.

OCR predeterminado: spa+eng, 150 DPI, 12 Mpx/página, timeout 20 s/página. Parser: 120 s/documento,
768 MiB, 120 s CPU y temporales de 16 MiB en Linux. Página OCR conserva cajas en puntos PDF,
confianza mínima de palabras, procedencia y advertencias. Toda página reconocida exige revisión;
una página incompleta bloquea publicación. En Windows no se prometen los límites RLIMIT de Linux.
`.env.example` documenta variables; Docker instala Tesseract y ambos idiomas, sin servicio externo.

Backups reproducibles y restauración segura: **[docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md)**.
La CLI verifica un dump consistente y originales con SHA-256; restaura exclusivamente a una base
nueva `_restore_test` y almacenamiento nuevo. Compara todas las tablas antes de reubicar originales.

### Suite Linux reproducible (OCR y restauración incluidos)

```powershell
docker build --target verification -t procureai-verification backend
docker run --rm --network procureai_default -e 'TEST_DATABASE_URL=postgresql+psycopg://procureai:local-demo-password@postgres:5432/procureai_test?connect_timeout=5' procureai-verification
```

Sin MinIO opcional se omiten sus dos pruebas de red. Para incluirlas, con MinIO del proyecto
saludable, se comparte su red local para mantener endpoint loopback explícito:

```powershell
docker run --rm --network container:procureai-minio-1 -e 'TEST_DATABASE_URL=postgresql+psycopg://procureai:local-demo-password@postgres:5432/procureai_test?connect_timeout=5' -e 'S3_TEST_ENDPOINT=http://127.0.0.1:9000' procureai-verification
```

Las pruebas operativas crean bases UUID aisladas y las conservan para inspección; los originales
temporales del contenedor se eliminan al salir. No restauran ni revierten la base de desarrollo.
Fixtures adicionales: `scanned.pdf` y `mixed.pdf`, generados por
`python backend/scripts/generate_scanned_fixtures.py`; son documentos ficticios, no salidas OCR.
Resultados exactos, incidencias y límites actuales: **[VERIFICATION](docs/VERIFICATION.md#verificación-m6)**.

Para E2E repetibles, preferir `compose.verification.yaml` con un **nombre de proyecto nuevo**
por corrida: reutiliza imágenes locales, expone 5434/8001/5174 y mantiene base/volúmenes propios.
Evita consumir contadores y mezclar expedientes con desarrollo. Configurar `E2E_BASE_URL`,
`COMPOSE_PROJECT_NAME` y `COMPOSE_FILE` para que el provisionamiento apunte al mismo proyecto;
comandos completos en VERIFICATION. El modo local crea/desactiva una cuenta aleatoria por caso,
sin aumentar cuotas ni desactivar seguridad. Detener con `docker compose ... stop` conserva
datos de prueba para inspección. La entrega final comprobó **167 backend + 11 E2E**, sin fallos
ni omisiones en esas ejecuciones.
