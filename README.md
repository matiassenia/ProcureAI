# ProcureAI

Base de una plataforma de gestión documental, procura y evaluación trazable de ofertas.
**Fases 1 y 2, M3 y M4 implementados.** Motor determinístico, documentos PDF/TXT,
almacenamiento local/S3, extracción estructurada, workflow LangGraph e interfaz empresarial
con requisiciones y revisión humana persistida/versionada.
La demo sin credenciales y la simulación permanecen disponibles. Ningún modo adjudica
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

Abrir **http://localhost:5173**. El Dashboard muestra conteos de la base local.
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
| Liveness / readiness | `/health/live`, `/health/ready` en API | HTTP 200; revisión `0003` |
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

```sh
curl --fail http://127.0.0.1:8000/health/ready
curl --fail -X POST http://127.0.0.1:8000/api/v1/demo/evaluations \
  -H 'Content-Type: application/json' -d '{"mode":"fixtures"}'
```

En PowerShell puede usarse:

```powershell
$result = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/demo/evaluations -ContentType 'application/json' -Body '{"mode":"fixtures"}'
$result.evaluation
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/evaluations/$($result.id)"
Invoke-RestMethod http://127.0.0.1:8000/api/v1/documents/A2.txt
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
| `POST /api/v1/analyses/{id}/execute` | Ejecuta LangGraph síncronamente |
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
`pending_human_review` y `failed`. No hay procesamiento comercial de resultados parciales.
Una caída de proceso en `running` requiere crear una nueva solicitud; no se afirma una cola durable.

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
la estructura PDF y rechaza corrupción, cifrado, vacío o páginas escaneadas sin texto.
Se conserva el original cuando un análisis falla. No hay OCR ni ejecución de contenido.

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
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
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

El script comprueba 0001→0003→0001→0003 y 0002→0003→0002→0003 solo en una base
terminada en `_migration_test`, conservando datos anteriores y versionando resultados M3.
La reversión elimina datos de hitos posteriores en esa base desechable, no toca la demo.

Frontend y smoke E2E (desde `frontend`, con la demo completa en ejecución):

```sh
npm ci
npm run build
npx playwright install chromium
npm run test:e2e
```

En este host Windows la ejecución final usó `NODE_OPTIONS='--max-old-space-size=128 --max-semi-space-size=1'`
por presión de memoria; comandos e incidencias reproducidos en `docs/VERIFICATION.md`.

Los siete E2E cubren fixtures, errores HTTP, cuatro PDF con reporte/consultas, PDF corrupto,
requisiciones, revisión/corrección, decisiones, concurrencia en dos pestañas, versiones y navegación
responsive, con un worker para acotar memoria. La suite backend final M4 dio **105 passed**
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
   migrations/                  Alembic 0001–0003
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
   adr/                         Decisiones 0001–0005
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

Las revisiones se identifican como **entorno de desarrollo, sin identidad autenticada**.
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

## Alcance pendiente y próximo hito

**Próximo: M5**, autenticación/RBAC y auditoría protegida. Permanecen pendientes OCR,
tasas configurables, edición/cierre de requisiciones, informes PDF, ejecución durable tras caída,
prueba externa OpenAI y verificación de Langfuse real. El motor actual compara en USD;
ofertas EUR de requisiciones nuevas quedan no comparables sin una tasa explícita implementada.
La demo fixtures sigue independiente; la revisión editable corresponde al análisis documental.
M4 no completa M5/M6. Resultados ejecutados y límites en `docs/VERIFICATION.md`.

El alcance de tres horas original y el desarrollo ampliado se distinguen en [ROADMAP](docs/ROADMAP.md).
