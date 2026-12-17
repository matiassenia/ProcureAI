# Verificación real — 17 de diciembre de 2026

**Estado actual M3:** 94 pruebas backend aprobadas con PostgreSQL y MinIO reales; cuatro
E2E aprobados; migraciones reversibles con datos anteriores conservados. OpenAI y Langfuse
se verificaron con transportes controlados, sin llamadas a servicios externos reales.

Las secciones iniciales conservan la evidencia histórica de M1/M2. La sección
**Verificación M3** al final detalla el estado actual y sus incidencias.

## Entorno inspeccionado

Repositorio Git vacío inicialmente, rama `main` sin commits. Windows con PowerShell 5.1.
Python 3.13.5, pip 25.1.1, Node 24.15.0, npm 11.12.1, Git 2.50.0.windows.1,
Docker 28.1.1, Compose 2.35.1 y daemon Docker Desktop Linux operativo.
`uv` y `psql` no estaban instalados en el host. Se usa entorno Python `.venv` y el
cliente PostgreSQL del contenedor. No se modificaron definiciones ni datos de otros proyectos.
Se reinició Docker Desktop para recuperar su daemon tras la incidencia descrita abajo.

## Comprobaciones realizadas

| Comprobación | Resultado real |
|---|---|
| `docker compose config --quiet` | Correcto |
| `docker compose up -d --build --wait` (perfil base) | Correcto: PostgreSQL, migración, API y frontend |
| Migración de la base de demo | `migrate` terminó con código 0; revisión `0001` |
| Alembic en `procureai_test` | `upgrade head`, `downgrade base`, `upgrade head` correctos |
| `alembic check` contra base de pruebas | Sin operaciones pendientes; modelos y esquema coinciden |
| Pytest completo con `TEST_DATABASE_URL` | **37 passed**, ninguna integración omitida |
| `npm ci` y `npm run build` | Correctos, TypeScript y bundle de producción |
| Auditoría npm al instalar | 0 vulnerabilidades reportadas por el registro en esa ejecución |
| Playwright Chromium sobre Compose | **2 passed**: demo real y error HTTP simulado |
| `GET /health/live` | HTTP 200, `status=ok` |
| `GET /health/ready` | HTTP 200, `status=ready`, `schema_revision=0001` |
| `GET /openapi.json` | HTTP 200 |
| Frontend | HTTP 200 en `127.0.0.1:5173` |
| Crear evaluación y recuperarla vía HTTP | Correcto; mismo UUID y snapshot persistido |

Las pruebas backend cubren límites técnicos, no equivalencias, datos faltantes, moneda sin
tasa, redondeo, rechazo de floats/NaN/infinito, fuentes, duplicados y orden estable para
las 24 permutaciones del caso. La integración comprueba documentos, relación A2→A y
conservación de evaluaciones previas. Cada prueba de integración revierte su transacción.

La ejecución de la demo confirmó: A y C elegibles, B pendiente de aclaración, A2 excluida,
C a USD 187000.00, garantías faltantes en B/C y ranking A→C. Uso IA explícito: 0 llamadas,
0 tokens, USD 0.00. No se probó ni se afirma extracción real de IA.

## Incidencias y límites

- **MinIO no arrancó**: Docker Hub respondió `pull access denied` para `minio/minio`;
  Quay respondió `401 Unauthorized` para la imagen configurada y para una segunda
  etiqueta oficial consultada. No se dispone de un chequeo de salud MinIO exitoso.
  El servicio queda en perfil `storage` para no bloquear la demo base. Resolver antes de M3.
- La primera conexión SQL local usando `localhost` excedió el timeout de la herramienta.
  Se cambió a `127.0.0.1` y se añadió `connect_timeout=5`; migraciones y pruebas pasaron.
- En la reconstrucción final Docker Desktop devolvió `rpc error ... EOF` y dejó de
  responder; las comprobaciones HTTP fallaron durante esa caída. `docker desktop status`
  indicó `stopped`; `start` no recuperó el daemon. Se ejecutó `docker desktop restart`,
  seguido de `docker compose up -d --build --wait`, con resultado correcto. Tras recuperar
  los servicios se repitieron Pytest (**37 passed**), Playwright (**2 passed**), readiness
  (**HTTP 200**) y frontend (**HTTP 200**) sobre la última versión. La caída afectó al
  motor Docker compartido del entorno; no se cambiaron contenedores de otros proyectos.
- Se actualizaron Vite a 6.4.6 y PostCSS a 8.5.35 tras avisos de `npm audit` de las
  versiones iniciales; la instalación final reportó cero vulnerabilidades.
- Pytest emite una advertencia de deprecación de Starlette/AnyIO sobre `BlockingPortal`.
  No se oculta; no produce fallo. Revisar al actualizar dependencias.
- El workflow de GitHub Actions está creado; **no se ejecutó en GitHub** ni se realizó
  push, despliegue externo o envío de comunicaciones.

## Distinción de estado

- **Implementado y comprobado**: infraestructura base sin MinIO, motor determinístico,
  fixtures, evidencia, persistencia, UI básica y smoke automatizado.
- **Configurado, sin verificar**: MinIO opcional y ejecución remota del workflow CI.
- **Futuro**: ingestión PDF/S3, PyMuPDF, LangGraph, OpenAI y otros proveedores,
  Langfuse con métricas reales, revisión editable, decisiones humanas, informes,
  consultas en borrador, autenticación/RBAC y auditoría protegida.

La ventana de tres horas del ejercicio y el portfolio ampliado se delimitan en `ROADMAP.md`.
No se afirma haber medido tres horas de desarrollo ni haber completado fases 3–6.

## Verificación M3

### Regresión antes de modificar código

- Se revisaron AGENTS, README, arquitectura, roadmap, ADR 0001–0003, backend, frontend,
  pruebas y Compose existentes.
- `git status --short`: todos los archivos de la entrega anterior continuaban sin seguimiento;
  `main` no tenía commits. Se conservaron; no hubo commit, push ni despliegue externo.
- Pytest inicial contra `procureai_test`: **37 passed**.
- Build TypeScript/Vite inicial correcto y Playwright inicial: **2 passed**.

### Implementación y pruebas actuales

| Comprobación | Resultado real |
|---|---|
| Suite backend completa | **94 passed**, ninguna prueba omitida, 2 advertencias |
| Suite sin PostgreSQL/MinIO/red externa | **81 passed**, 13 pruebas de integración deseleccionadas explícitamente |
| Condiciones de esa ejecución | `TEST_DATABASE_URL` a `procureai_test`; `S3_TEST_ENDPOINT=http://127.0.0.1:9000` |
| MinIO real | Salud y consola HTTP 200, contenedor saludable |
| S3 real | Bucket temporal privado, put/get, rechazo de sobrescritura y limpieza correctos |
| Workflow completo vía API con S3 real | Cuatro PDF, descarga idéntica al original, ranking A→C y revisión pendiente |
| Workflow completo local | Cuatro PDF/TXT, once nodos completados, relación de duplicado persistida |
| Alembic en demo y pruebas | Revisión `0002`; modelos/esquema sin operaciones pendientes |
| Verificador de migraciones | **0001 → 0002 → 0001 → 0002**, documento y evaluación anteriores conservados |
| Compose base | `config --quiet` y `up -d --build --wait postgres api frontend` correctos |
| Compose almacenamiento opcional | `--profile storage up -d --build --wait minio` correcto |
| Frontend | Build TypeScript/Vite local y Docker correctos |
| Playwright final | **4 passed**, sin reintentos consumidos |
| Liveness/readiness | API operativa; readiness HTTP 200 con `schema_revision=0002` |
| Frontend HTTP | 200 en `127.0.0.1:5173` |
| Compatibilidad de dependencias | `pip check`: sin requisitos rotos |

Comando usado para la suite completa, desde `backend` con el entorno virtual:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai_test?connect_timeout=5'
$env:S3_TEST_ENDPOINT='http://127.0.0.1:9000'
python -m pytest
```

Comando final de navegador, desde `frontend`:

```powershell
$env:NODE_OPTIONS='--max-old-space-size=128 --max-semi-space-size=1'
npm run test:e2e -- --retries=1
```

La salida final fue **4 passed (3.9s)**: los cuatro escenarios pasaron en su primer intento
en esa ejecución. También se obtuvo una ejecución anterior de cuatro aprobados sin esa
opción. Los fallos intermitentes previos se describen abajo; no se presenta el entorno
como libre de inestabilidad. `workers=1` queda configurado; los reintentos no se activaron
permanentemente en el proyecto.

El verificador se ejecutó contra `procureai_m3_migration_test`, una base exclusiva y desechable,
mediante `MIGRATION_TEST_DATABASE_URL` y `backend/scripts/verify_migrations.py`. No se
revirtieron las migraciones de la base de demo ni se eliminaron evaluaciones de usuario.

### Cobertura de los requisitos obligatorios

- PDF real y TXT UTF-8, preservación de texto original, páginas, offsets y cajas PDF.
- PDF corrupto, cero bytes, sin texto, cifrado, escaneado y límites de páginas/texto.
- Nombre, extensión, MIME, firma, tamaño y cuerpo multipart con/sin Content-Length.
- Originales locales y S3 inmutables; hash A=A2 y metadatos/identidad separados.
- Cita inexistente, página inexistente, valor no respaldado, número de otro campo, garantía
  en años o negativa: rechazados antes del dominio. Ausencias expresadas como nulos.
- Respuesta LLM inválida, ausencia de credencial sin fallback, timeout y presupuesto de
  reintentos, incluido el uso del SDK OpenAI con transporte HTTP simulado.
- Instrucciones maliciosas en documentos: no alteran los campos explícitos del parser
  simulado; el contrato HTTP OpenAI separa sistema/datos y no ofrece herramientas.
  Esto no afirma haber medido resistencia de un modelo remoto a todas las inyecciones.
- Once nodos LangGraph y ruta de error; un fallo no publica recomendación parcial.
- Regresión A/B/C/A2, normalización Decimal, motivos, fuentes, duplicados y ranking estable.
- Reporte JSON/TXT y descarga en navegador, consultas B/C marcadas `draft_not_sent`.
- UUID idempotente, conflicto de solicitud diferente y repetición terminal sin nuevas llamadas.
- Langfuse desactivado no emite solicitudes; habilitado con transporte controlado filtra
  texto, citas y nombres; una respuesta HTTP de error no invalida el análisis.

### MinIO: investigación y solución comprobada

Se reprodujo el 401 al consultar la etiqueta anterior en Quay. El [README oficial](https://github.com/minio/minio)
consultado indica distribución comunitaria **source-only** y que el repositorio ya no se
mantiene. Esto aporta contexto; no prueba por sí solo la causa técnica del 401 del registro.

Para evitar depender de ese registro se añadió `infra/minio/Dockerfile`, con fuente oficial
fijada por commit `07c3a429bfed433e49018cb0f78a52145d4bedeb`. La API GitHub identifica ese
commit como destino de la etiqueta firmada `RELEASE.2025-09-07T16-13-09Z`.
La imagen `procureai-minio:local-source` compiló y arrancó; salud, consola y operaciones S3
fueron comprobadas. Se limita el paralelismo de Go y se usan cachés de compilación.
La imagen queda opcional: el perfil base y las pruebas sin `S3_TEST_ENDPOINT` usan local
o dobles controlados. No se sustituyó MinIO por otro servidor S3 ni por fixtures.

### Incidencias resueltas y límites reales

1. El primer build de MinIO terminó con `rpc error ... EOF`; hubo una espera de conexión
   a PostgreSQL mientras el daemon se recuperaba. Un build posterior excedió cinco minutos
   de la herramienta; el siguiente aprovechó cachés, terminó y pasó salud. No se afirma una
   causa de OOM del daemon sin diagnóstico suficiente.
2. La prueba de texto encontró recorte de espacios por configuración heredada de Pydantic.
   Se deshabilitó para páginas/bloques y citas; las pruebas de preservación y ubicación pasan.
3. Se observaron `MemoryError`, errores de spawn y fallos de heap de Node/Chromium en el host.
   La inspección mostró solo unos 344 MiB de memoria virtual libre en ese momento.
   Se acotó el smoke a un worker y se ejecutó la verificación final con límite de heap Node.
   La prueba de límite multipart usa un umbral de prueba pequeño sobre el mismo middleware,
   evitando reservar varios MiB innecesarios. No se cambiaron procesos de otros proyectos.
4. La descarga del reporte no produjo inicialmente evento de descarga en navegador, aunque
   el servidor devolvía attachment/HTTP 200. Se hizo explícito `download` en el enlace y el
   escenario final verificó el nombre del archivo descargado.
5. Persisten advertencias de deprecación de Starlette/AnyIO (`BlockingPortal`) y del serializador
   de LangGraph. No se ocultan ni provocan fallos. No se usa serialización durable de objetos
   arbitrarios, checkpointer externo ni ejecución de herramientas.

### Qué no se verificó o no se implementa en este hito

- **OpenAI real:** no se usaron credenciales ni llamadas externas. El SDK, formato de solicitud,
  validación, errores y reintentos se probaron con HTTP controlado. Calidad de extracción y
  aceptación del esquema por el modelo remoto requieren una prueba posterior explícita.
- **Langfuse real:** exportador de metadatos preparado y probado con transporte controlado;
  no se levantó servidor ni se exportaron documentos o datos reales a un servicio externo.
- **Consumo/costos reales IA:** ninguno declarado. Simulado registra cero llamadas reales,
  tokens/costo nulos. Los costos de pruebas usan tarifas ficticias, no facturación OpenAI.
- **CI remoto:** workflow actualizado con regresión, E2E y reversibilidad de migraciones;
  no ejecutado en GitHub porque no hubo push.
- **Recuperación tras caída:** progreso e idempotencia persistidos; ejecución síncrona sin
  cola/checkpoints durables. Un proceso interrumpido en `running` requiere nueva solicitud.
- **Fuera de M3:** OCR, edición/revisión humana persistida, requisitos/tasas configurables,
  autenticación/RBAC, auditoría protegida y reportes PDF. Reportes JSON/TXT, borradores y UI
  mínima se anticiparon explícitamente desde M4/M6; no se completaron esas fases.

Siguiente hito: **M4**, revisión editable basada en evidencia y registro explícito de
confirmaciones humanas, manteniendo la recomendación sin adjudicación ni envío automático.
