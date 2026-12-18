# Verificación real — 17–18 de diciembre de 2026

> Evidencia histórica por hito. La verificación vigente de entrega se centraliza en
> [DELIVERY_AUDIT.md](DELIVERY_AUDIT.md); recorrido en [EVALUATOR.md](EVALUATOR.md).

**Estado histórico M6:** **167 pruebas backend aprobadas, 0 fallidas, 0 omitidas** en Docker Linux
con PostgreSQL, Tesseract y MinIO reales. **11 E2E aprobadas, 0 fallidas, 0 omitidas** en un
proyecto Compose aislado. Migraciones 0005 reversibles; backup/restauración completa verificada
también por CLI: 14 tablas y 17 originales, sin modificar desarrollo. OpenAI/Langfuse mediante
transportes controlados; no se utilizaron credenciales ni servicios IA reales.

Las secciones iniciales conservan la evidencia histórica de M1/M2. La sección
**Verificación M3/M4/M5** conserva evidencia histórica; **Verificación M6** al final detalla el estado actual.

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

## Verificación M4

### Regresión inicial y entorno

- Revisados AGENTS.md, README, arquitectura, roadmap, verificación histórica y ADR 0001–0004,
  implementación, pruebas, configuración y estado Git. Repositorio limpio inicialmente,
  commit base `5647cb2` (`feat: implement procurement platform and AI document workflow`).
- El primer `python -m pytest` utilizó Python del sistema y falló por ausencia de `pymupdf`.
  Se utilizó el entorno `.venv` existente: **81 passed, 13 skipped** sin servicios de integración.
- Docker Desktop estaba detenido y el smoke inicial devolvió cuatro conexiones rechazadas.
  Se ejecutó `docker desktop start` y se iniciaron servicios Compose del proyecto.
- Antes de modificar implementación: **92 passed, 2 skipped** con PostgreSQL migrado a 0002;
  las omisiones correspondían exclusivamente a MinIO opcional. Build TypeScript/Vite correcto
  y **4 E2E passed** sobre servicios reales. No se reescribió el motor determinístico.

### Resultados finales ejecutados

| Comprobación | Resultado real M4 |
|---|---|
| Backend completo | **105 passed**, ninguna omitida, dos advertencias de dependencias |
| PostgreSQL | Integración en `procureai_test`, esquema 0003 |
| MinIO | Perfil `storage` iniciado, salud HTTP 200; pruebas S3 y workflow API reales aprobados |
| Concurrencia PostgreSQL | Dos sesiones/conexiones simultáneas: una guarda, otra detecta conflicto; un solo registro de decisión |
| Frontend instalación | `npm ci` correcto; registro informó cero vulnerabilidades |
| Frontend local | `npm run build` correcto, TypeScript y Vite |
| Frontend Docker | Build correcto con la última UI; servicio HTTP 200 |
| Playwright Chromium | **7 passed (10.1s)**, un worker, sin reintentos |
| Compose | `config --quiet`, build de api/migrate/frontend y arranque `--wait` correctos |
| Migración demo | Tarea `migrate` con salida 0; readiness 0003 |
| Alembic check | Sin operaciones pendientes en base de pruebas y contenedor API |
| Reversibilidad | 0001→0003→0001→0003 y 0002→0003→0002→0003 aprobadas |
| Conservación al migrar | Documento/evaluación anteriores y resultado M3 conservados; resultado M3 copiado a v1 sin reextracción |
| HTTP | Liveness/readiness, frontend, OpenAPI y salud MinIO correctos |
| Dependencias Python | `pip check`: sin requisitos rotos |
| Diferencias Git | `git diff --check` correcto; sin commit ni push |

Suite final desde `backend`, usando `.venv`:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai_test?connect_timeout=5'
$env:S3_TEST_ENDPOINT='http://127.0.0.1:9000'
python -m pytest
```

Se ejecutó además la suite sin endpoint S3 tras M4: **103 passed, 2 skipped**. No requiere
servicios de IA externos. Las pruebas de integración habituales revierten su transacción;
la prueba con dos conexiones confirma un registro propio y lo elimina explícitamente al terminar.

El verificador de migraciones se ejecutó con `MIGRATION_TEST_DATABASE_URL` sobre la base
desechable `procureai_m3_migration_test`, reutilizada para la comprobación de M4. No se
revirtieron las bases de demo/pruebas ni se eliminaron datos de usuario. Los E2E crean datos
ficticios en la demo local y conservan esos análisis para poder inspeccionarlos.

### Cobertura M4

- Creación/consulta de requisiciones, UUID, fechas, requisito tipado y procedencia manual.
- Rechazo de floats, NaN, campos extra, moneda no soportada y datos inválidos.
- Búsqueda, paginación, filtros y contadores SQL; vinculación de análisis a requisición.
- Requisito específico aplicado por el motor; ninguna tasa ficticia aplicada a compras nuevas.
- Carga/procesamiento PDF y regresión A/B/C/A2: ranking A→C, C USD 187000, B requiere
  aclaración y A2 excluida como duplicado. PDF corrupto conservado con error explícito.
- Correcciones manuales, confirmación documental y rechazo de página/cita/valor inexistentes.
- Conservación de bytes originales y v1; original/previo/corregido, evidencia, UUID, motivo y fecha.
- Reevaluación automática: cambiar precio A a 200000 recomienda C; cambiar potencia A a 1100
  la excluye técnicamente; completar garantía de C actualiza los borradores.
- Estados humanos, justificación obligatoria, aprobación precedida por revisión y rechazo.
- Corrección posterior invalida el estado vigente y conserva decisiones previas.
- Conflicto 409 con revisión obsoleta, tanto API como dos pestañas en navegador; bloqueo real
  comprobado además con dos conexiones PostgreSQL concurrentes.
- Reportes/borradores versionados: actuales por defecto, históricos explícitos y marcados,
  histórico de solo lectura, descarga de TXT y copia de borrador sin envío.
- Dashboard, sidebar, navegación a todas las áreas M4 y pantalla móvil de 390 px sin overflow
  horizontal global. Controles con labels, foco y enlace de salto; no se afirma auditoría WCAG.
- Recuperación después de cita inválida, entrada inválida y HTTP 503 controlado. No se publica
  una recomendación parcial después de errores de procesamiento.

### Incidencias corregidas y límites

- Una aserción inicial esperaba `185000.00` como precio extraído, pero el parser preserva
  `185000`; se compara con el snapshot original. El precio normalizado conserva centavos.
- El mapeo genérico de sufijo `not_found` daba 404 a evidencia inválida. Se limitaron los 404
  a recursos inexistentes; evidencia inválida devuelve 422 y no modifica revisión/versiones.
- Un E2E nuevo usaba `getByLabel` exacto sobre un select y agotó el timeout. Se cambió al
  selector por rol/nombre accesible; prueba específica y suite completa posteriores aprobadas.
- Persisten las dos advertencias previas de Starlette/AnyIO y serialización LangGraph.
- Comparación solo USD. No se implementó editor de tasas; EUR de requisiciones nuevas queda
  no comparable. Requisiciones: creación/consulta y estado abierta, sin edición ni cierre.
- La revisión corresponde a análisis documentales. La demo fixtures conserva su contrato
  histórico independiente; no se presenta como ingesta ni extracción LLM.
- El visor es nativo del navegador y tiene descarga alternativa. Se verificaron iframe/enlace,
  original recuperado y página de evidencia; no se afirma OCR ni renderizado pixel-perfect.
- Sondeo de revisiones implementado; el conflicto 409 y recuperación manual se comprobaron
  en dos pestañas. No se simula identidad autenticada: actor de entorno de desarrollo.
- No hay autenticación/RBAC ni auditoría protegida contra acceso SQL (M5), reportes PDF,
  recuperación durable de caídas, envío, despliegue externo, OpenAI real ni Langfuse real.
- CI está configurado para ejecutar las suites ampliadas por descubrimiento; no se ejecutó
  en GitHub. No hubo commit, push, credenciales reales ni comunicaciones externas.

## Verificación M5

### Regresión inicial, antes de modificar implementación

- Revisados AGENTS.md, ADR 0001–0005, README, arquitectura, roadmap, evidencia histórica,
  backend/frontend, migraciones, pruebas, Compose y CI. Árbol Git inicialmente limpio.
- `.venv/Scripts/python.exe -m pytest` sin variables: **81 passed, 24 skipped**, dos
  advertencias. Las omisiones fueron PostgreSQL/MinIO opcionales, no éxitos simulados.
- Suite completa con `TEST_DATABASE_URL=.../procureai_test` y
  `S3_TEST_ENDPOINT=http://127.0.0.1:9000`: **105 passed**, dos advertencias.
- `npm ci`: instalación correcta y cero vulnerabilidades reportadas. `npm run build`
  correcto. Playwright inicial sobre servicios Compose reales: **7 passed (10.7s)**.

### Resultados finales ejecutados

| Comprobación | Resultado real M5 |
|---|---|
| Backend completo | **133 passed**, ninguna omitida; 33.33 s, sin advertencias en esa ejecución |
| Seguridad M5 | 26 pruebas nuevas; sesiones, fuerza bruta, cuatro roles, CSRF, auditoría y flujo multirrol |
| Observabilidad M5 | 2 pruebas nuevas; exportación OTLP HTTP/protobuf real a loopback y sanitización |
| PostgreSQL | `procureai_test`, revisión 0004; Alembic check sin cambios pendientes |
| MinIO | Salud HTTP 200; pruebas S3 y workflow real aprobados |
| Migraciones desechables | 0001→0004→0001→0004, 0002→0004→0002→0004, 0003→0004 aprobadas |
| Conservación M4 | Revisión previa conserva `development_environment` y `user_id=NULL` |
| Integridad SQL | UPDATE/DELETE/TRUNCATE rechazados en auditoría, reviews, versiones y evaluaciones |
| Frontend | `npm ci`, build TypeScript/Vite local y build Docker correctos |
| Playwright final | **8 passed (17.8s)**, un worker, sin reintentos; login real en flujos M3/M4 |
| Compose | `config --quiet` y `up -d --build --wait api frontend` correctos, migrador salida 0 |
| Salud HTTP | API live/ready 200, readiness 0004; frontend 200; fixture directo sin login 401 |
| Dependencias Python | `pip check` correcto; `pip-audit` final sin vulnerabilidades conocidas |
| Dependencias frontend | `npm audit --audit-level=high`: cero vulnerabilidades reportadas |
| Secretos | Gitleaks v8.24.3: tres commits y árbol de trabajo, sin hallazgos; salida redactada |
| Diferencias Git | `git diff --check` correcto |

Tras incorporar la consulta administrativa de configuración efectiva sin secretos
(`GET /admin/config`), se repitió la suite específica: **26 passed (8.78s)**, incluyendo
denegación a los otros tres roles. API/migrador reconstruidos y servicios saludables nuevamente.

Suite completa, desde `backend` y entorno virtual:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai_test?connect_timeout=5'
$env:S3_TEST_ENDPOINT='http://127.0.0.1:9000'
python -m pytest
```

La base de migraciones es exclusivamente `procureai_m3_migration_test`; no se revierten bases
de demo ni de usuarios. Las pruebas habituales revierten transacciones. La prueba de concurrencia
con dos conexiones conserva ahora su registro en `_test`: M5 no deshabilita triggers para borrar
historial. Los E2E conservan documentos/análisis ficticios y desactivan/revocan su cuenta
aleatoria al terminar. No imprimen contraseñas ni guardan trazas de navegador con secretos.

### Cobertura comprobada

- Contraseña persistida como Argon2id, cookie HttpOnly/SameSite Strict, login, recuperación
  de identidad/CSRF tras recarga, logout y rechazo del token anterior.
- Contraseña errónea e inexistente con respuesta idéntica; sesiones expiradas, revocadas y
  usuario desactivado rechazados. Contadores persistidos: umbral por cuenta, bloqueo incluso
  con contraseña correcta durante ventana y rate limit autenticado con Retry-After.
- Todos los endpoints registrados de negocio reciben 401 sin autenticación, incluidos
  originales, evaluaciones, reportes, historial, upload y revisión directa.
- ADMIN administra/revoca; PROCUREMENT ingesta y ejecuta pero no decide; REVIEWER revisa y
  aprueba pero no ingesta; AUDITOR lee reportes/evidencias/historial pero no modifica.
  Flujo real multirrol con cuatro PDF y ranking A→C, revisiones atribuidas al REVIEWER.
- CSRF ausente rechazado; Origin ajeno en login rechazado. Configuración productiva insegura
  y wildcard CORS rechazados. UUID de correlación inválido reemplazado y security headers presentes.
- Nuevas decisiones con UUID de usuario del servidor, correlación y eventos de auditoría.
  Historial comercial y versiones permanecen después de intentos de mutación SQL.
- Contraseñas, identificadores de sesión, query y cuerpos no aparecen en logs capturados;
  validación HTTP no refleja inputs secretos. Formatter no exporta mensajes crudos de bibliotecas.
- OTLP opt-in envía `/v1/traces` y `/v1/metrics` a receptor HTTP loopback; protobuf decodificado
  contiene plantilla de ruta/métricas y excluye parámetro confidencial, query y Authorization.
- Presupuesto IA cero rechaza antes del proveedor, sin intentos ni consumo remoto. Regresión
  de esquema/evidencia, tokens/costo estimado/reintentos y Langfuse con transporte controlado.
- Regresión completa de reglas Decimal, PDF/TXT, S3, versiones, correcciones y decisiones,
  concurrencia SQL, navegación responsive, descargas y ausencia de adjudicación/envío automático.

### Hallazgos e incidencias resueltos

1. El primer análisis Python detectó **49 entradas de vulnerabilidad en nueve paquetes**,
   incluyendo duplicados de avisos, dependencias heredadas y versión inicial OTel.
   Se actualizaron FastAPI 0.168.3, Starlette 1.10.0, LangGraph 1.3.4, multipart 0.0.36,
   OTel SDK/exportador 1.46.2 y pytest 9.0.3; el entorno usa pip 26.3.1.
2. Quedaban cuatro avisos de `orjson` 3.13.0 sin corrección publicada. `pip show` confirmó
   `Required-by` vacío: era residuo de LangGraph anterior y no dependencia de la versión nueva.
   Se desinstaló el paquete huérfano del entorno local. Auditoría posterior sin hallazgos;
   la imagen Docker nueva tampoco lo instala. No se añadieron excepciones al escáner.
3. La actualización de Starlette usa `httpx2` en TestClient: la prueba de logs detectó query
   confidencial en ese logger. Se incluyeron `httpx2/httpcore2` en supresión de logging verboso;
   regresión posterior aprobada. Se desactivan proxy headers en Uvicorn para no confiar en IP
   reenviada por el cliente, y se restringe Resource OTel a metadatos explícitos del servicio.
4. La comprobación nueva de historia M4 inicialmente referenciaba un análisis eliminado por
   la reversión desechable a 0001. Se recreó su padre en 0003 antes de sembrar la revisión;
   ciclo posterior completo aprobado, sin cambios en datos de demo.
5. Gitleaks analiza historial y árbol con exclusiones limitadas a dependencias instaladas,
   metadatos Git y artefactos generados. No se excluyen fuentes, fixtures ni documentación.

### Limitaciones y riesgos pendientes

- **No se declara listo para producción.** Compose usa HTTP loopback y propietario SQL de
  desarrollo. Configuración productiva rechaza cookies/orígenes inseguros, pero TLS, separación
  runtime/migrador (`infra/runtime-role.sql`), permisos operativos y despliegue endurecido deben
  verificarse en el entorno destino. El script de rol está documentado; no se aplicó al servicio local.
- El propietario/superusuario SQL puede retirar triggers. No hay WORM, firma externa ni
  garantía de auditoría ante caída/indisponibilidad SQL. La auditoría HTTP es posterior al
  commit comercial; cambios ORM tienen además evento en la misma transacción.
- Una sola organización con lectura compartida de evidencias entre roles; sin aislamiento
  multi-tenant/por propietario. ADMIN tiene facultades de operación comercial documentadas.
- Límites por ventana fija, sin protección distribuida de borde. Nginx comparte IP upstream;
  el control por IP puede bloquear varios operadores de la demo. La cuenta mantiene contador
  independiente. No se ensayó resistencia a DDoS ni ataques de tiempo con mediciones estadísticas.
- Sin MFA/SSO, recuperación por correo, UI administrativa o política de inactividad deslizante.
  Gestión por API y bootstrap interactivo implementados; bootstrap manual con TTY no se ejercitó
  como E2E de terminal. No se revoca una ejecución ya en curso al revocar la sesión.
- PDF sin sandbox/timeout duro de CPU/memoria ni antimalware. Límites de bytes, páginas,
  caracteres/objetos y ausencia de herramientas no garantizan resistencia a todo archivo hostil
  o toda prompt injection. No hay validación adversarial contra un modelo remoto real.
- Presupuestos IA por ejecución, sin cuota monetaria global/diaria ni conciliación de factura.
  Costo desconocido si faltan tokens o tarifas. No se usaron claves OpenAI ni Langfuse reales.
- OTLP comprobado localmente; sin plataforma de observabilidad productiva, alertas o SLO.
  Langfuse real permanece sin verificar; integración opcional probada con HTTP controlado.
- Retención/limpieza de sesiones y contadores pendientes. Auditoría crece con solicitudes y
  progreso del workflow; requiere política de capacidad y retención protegida. Workflow sigue síncrono.
- Auditorías de dependencias son una instantánea de la base de avisos, no un pentest ni análisis
  de imágenes/SBOM completo. Transitividades no están congeladas con hashes en un lock Python.
- CI actualizado, pero no ejecutado remotamente en GitHub. Sin commits, push, despliegues externos,
   credenciales reales ni comunicaciones automáticas. M6 y los límites anteriores siguen abiertos.

## Verificación M6

Ejecuciones locales del 17 de diciembre, con registros UTC del 18 de diciembre de 2026.

### Regresión previa a cambios

- Revisados AGENTS.md real del repositorio, README, arquitectura, roadmap, VERIFICATION,
  ADR 0001–0007, backend/frontend, migraciones, pruebas, Compose y CI.
- `git status --short` mostró cambios M5 ya existentes, incluidos archivos sin seguimiento.
  Se conservaron; no hubo commit, push ni reescritura del trabajo anterior.
- Primera suite con `TEST_DATABASE_URL` y `S3_TEST_ENDPOINT`: **131 aprobadas, 2 fallidas,
  0 omitidas**. Ambos fallos eran conexión rechazada a MinIO detenido. Se inició exclusivamente
  el servicio del proyecto con `docker compose --profile storage up -d --wait minio`.
- Regresión antes de modificar implementación: **133 aprobadas, 0 fallidas, 0 omitidas**
  (31,62 s). Build frontend correcto. E2E: **8 aprobadas, 0 fallidas, 0 omitidas** (21,4 s).
- La primera invocación E2E sin provisionamiento explícito se detuvo en global setup;
  no ejecutó casos. Se repitió con `E2E_PROVISION_LOCAL=true`, como exige M5.

### Resultados finales

| Comprobación | Resultado ejecutado |
|---|---|
| Backend completo Docker Linux | **167 aprobadas, 0 fallidas, 0 omitidas**, 120,07 s |
| Pruebas M6 añadidas | **34**: jobs 9, OCR 11, operaciones 6, reportes 8 |
| Tesseract real | PDF escaneado y mixto; texto, confianza, geometría y procedencia verificados |
| Límites | Bytes/páginas/texto/objetos PDF, píxeles OCR, errores/timeout local y parser interrumpido/recolectado |
| Worker real | Proceso terminado forzosamente durante segunda llamada; primer candidato/páginas recuperados |
| Consumo tras interrupción | Tres registros: éxito A, intención C incierta, éxito C recuperado; ningún cero inventado |
| Publicación | Una sola v1; recuperación, claim exclusivo, token antiguo/cancelado bloqueado y máximo de intentos |
| Reportes | PDF abierto con PyMuPDF; Excel abierto con openpyxl, seis hojas y celdas numéricas |
| Fórmulas Excel | Seis prefijos no confiables probados; todas las celdas textuales string, ninguna fórmula |
| RBAC/versionado | Descargas sin sesión rechazadas, histórico marcado, reintento/operación denegados a AUDITOR |
| Regresión A/B/C/A2 | A→C, C USD 187000, B requiere aclaración, A2 duplicada; reglas y revisiones previas conservadas |
| Restore automatizado | Base nueva UUID `_restore_test`, todas las tablas idénticas antes de reubicación y hashes documentales correctos |
| Restore CLI adicional | **14 tablas, 17 originales, 5 decisiones y 7 versiones**; backup/verify/restore `verified` |
| Salud del clon restaurado | HTTP 200; readiness `0005` en proceso API aislado, sin worker del clon |
| Migraciones | Ciclos 0001/0002/0003/0004→0005 aprobados en `_migration_test`; `alembic check` sin operaciones |
| Compose | Base y override de verificación válidos; API/worker/frontend construidos, migrador salida 0 |
| HTTP desarrollo | Liveness/readiness/frontend/MinIO HTTP 200; readiness `0005` |
| Frontend | `npm ci`, TypeScript/Vite local y Docker correctos |
| E2E final aislado | **11 aprobadas, 0 fallidas, 0 omitidas**, salida Playwright `1.3m`; un worker, sin reintentos |
| Dependencias | `pip check` correcto; `pip-audit`: sin vulnerabilidades conocidas; paquete local no disponible en PyPI informado como tal |
| Frontend dependencias | `npm audit --audit-level=high`: cero vulnerabilidades |
| Secretos | Gitleaks v8.24.3 en árbol e historial (3 commits): sin hallazgos, salida redactada |
| Diferencias Git | `git diff --check` correcto; sin commit/push |

La suite completa reproducible utiliza Python 3.13.18/Tesseract 5.5.0/clientes PG 17 en Linux,
PostgreSQL 17.5 y MinIO local. En Windows se comprobaron también regresión y pruebas nuevas;
las dos pruebas OCR real y restore con pg_dump se omiten allí si faltan los ejecutables. Esas
omisiones **no** corresponden a la ejecución final Linux: allí se ejecutaron las 167 sin omisiones.

### Comandos principales ejecutados

Desde `backend`, con `.venv/Scripts/python.exe` (ruta `../.venv/Scripts/python.exe`):

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai_test?connect_timeout=5'
$env:S3_TEST_ENDPOINT='http://127.0.0.1:9000'
python -m pytest
$env:DATABASE_URL=$env:TEST_DATABASE_URL
python -m alembic upgrade head
```

Desde la raíz, usando el entorno virtual:

```powershell
python -m pip install -e './backend[test]'
python backend/scripts/generate_scanned_fixtures.py
docker compose config --quiet
docker compose --profile storage up -d --wait minio
docker compose up -d --build --wait api worker frontend
docker build --target verification -t procureai-verification backend
docker run --rm --network container:procureai-minio-1 -e 'TEST_DATABASE_URL=postgresql+psycopg://procureai:local-demo-password@postgres:5432/procureai_test?connect_timeout=5' -e 'S3_TEST_ENDPOINT=http://127.0.0.1:9000' procureai-verification python -m pytest
$env:MIGRATION_TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai_m3_migration_test?connect_timeout=5'
python backend/scripts/verify_migrations.py
docker compose exec -T api alembic check
python -m pip check
python -m pip_audit
git diff --check
docker run --rm -v "${PWD}:/repo" zricethezav/gitleaks:v8.24.3 detect --source=/repo --redact --no-banner
docker run --rm -v "${PWD}:/repo" zricethezav/gitleaks:v8.24.3 detect --no-git --source=/repo --redact --no-banner --config=/repo/.gitleaks.toml
```

Desde `frontend`: `npm ci`, `npm run build`, `npm audit --audit-level=high`.
Se usó Chromium existente de Playwright. E2E final, con base y volúmenes propios:

```powershell
# Desde raíz. El nombre del proyecto debe ser nuevo para cada corrida aislada.
docker compose -p procureai-m6-e2e-20261218 -f compose.yaml -f compose.verification.yaml config --quiet
docker compose -p procureai-m6-e2e-20261218 -f compose.yaml -f compose.verification.yaml up -d --no-build --wait postgres api worker frontend
# Desde frontend:
$env:E2E_PROVISION_LOCAL='true'
$env:E2E_BASE_URL='http://127.0.0.1:5174'
$env:COMPOSE_PROJECT_NAME='procureai-m6-e2e-20261218'
$env:COMPOSE_FILE='C:\dev\boludesesPiolasCat\procureai\compose.yaml;C:\dev\boludesesPiolasCat\procureai\compose.verification.yaml'
npm run test:e2e
```

`COMPOSE_FILE` usa separador `;` en Windows y `:` en Linux. Las rutas absolutas se adaptan al
checkout. Puertos de prueba: PostgreSQL 5434, API 8001 y frontend 5174, todos loopback. Se
reutilizan imágenes locales; no se desactivan autenticación, CSRF, rate limit, OCR ni worker.
La cuenta aleatoria se desactiva/revoca al terminar; se conservan datos para inspección.

La corrida inicial aislada (`procureai-m6-e2e-20261218`) pasó 11 casos en 49,8 s. Tras el
ajuste final de heartbeat se repitió sobre `procureai-m6-final-20261218`: 9 aprobadas/2 fallidas
por el límite acumulado de solicitudes de la cuenta compartida. Se aislaron identidades por
caso (sin relajar cuotas) y se repitió en **`procureai-m6-verified-20261218`**, cambiando únicamente
`-p` y `COMPOSE_PROJECT_NAME` en los comandos anteriores: **11 aprobadas**, salida `1.3m`.
La cuenta global queda para el escenario de login; cada escenario autenticado provisiona su
propia cuenta aleatoria y la desactiva/revoca en `finally`, conservando identidad e historial.

CLI adicional sobre el proyecto E2E, no desarrollo:

```powershell
docker compose -p procureai-m6-e2e-20261218 -f compose.yaml -f compose.verification.yaml exec -T api python -m app.backup backup /tmp/procureai-m6-backup-20261218
docker compose -p procureai-m6-e2e-20261218 -f compose.yaml -f compose.verification.yaml exec -T api python -m app.backup verify /tmp/procureai-m6-backup-20261218
docker compose -p procureai-m6-e2e-20261218 -f compose.yaml -f compose.verification.yaml exec -T -e 'RESTORE_DATABASE_URL=postgresql+psycopg://procureai:local-demo-password@postgres:5432/procureai_m6_cli_20261218_restore_test?connect_timeout=5' api python -m app.backup restore /tmp/procureai-m6-backup-20261218 --storage /tmp/procureai-m6-restored-20261218
```

Las tres operaciones devolvieron `verified` y `documents=17`. Se arrancó un proceso Uvicorn
adicional con `DATABASE_URL` del clon y `LOCAL_STORAGE_PATH` restaurado, solo en 127.0.0.1:8010
dentro del contenedor de pruebas; `/health/ready` respondió 200/0005. Consultas SQL confirmaron
14 tablas/17 originales/5 decisiones/7 versiones. Los datos de desarrollo no se restauraron,
eliminaron ni revirtieron. El proyecto E2E se detiene conservando sus volúmenes y archivos.

### Incidencias detectadas y corregidas

1. Recarga ORM de fencing descartaba un checkpoint aún sucio antes del commit. Las pruebas
   nuevas dieron **23 aprobadas, 3 fallidas, 3 omitidas** en Windows. El guard ahora lee columnas
   SQL bajo lock, sin refrescar ni sobrescribir cambios pendientes. La prueba de proceso terminado
   forzosamente comprueba reutilización real, no solo existencia de una columna de checkpoint.
2. Primera imagen `verification` no podía copiar tests porque `.dockerignore` los excluía.
   Se corrigió y se dio storage/cache de pruebas escribible al usuario no root. La primera corrida
   Linux encontró **14 aprobadas, 7 fallidas y 8 errores de fixture**: storage no escribible y
   PDF escaneado de prueba sin comprimir superando correctamente 5 MiB. Se corrigieron los
   fixtures/configuración; la suite completa posterior aprobó sin omisiones.
3. OpenXML normaliza CR a LF. Se ajustó la aserción de conservación de texto a esa normalización;
   se sigue exigiendo tipo string y ausencia de fórmulas para todos los prefijos probados.
4. El verificador histórico de migraciones no era reentrante: un análisis sembrado en una
   ejecución anterior conservaba `result=NULL`. La siembra ahora actualiza explícitamente esa
   fila solo después de bajar a 0002 en la base desechable. Todos los ciclos posteriores pasaron.
5. Los E2E iniciales M6 dieron **9 aprobadas/2 fallidas**: fixture mixto repetía campos y usaba
   `Precio: 185000 USD`, fuera del contrato simulado. Se añadió portada nativa sin campos y
   formato explícito `Precio: USD 185000`, sin ampliar el parser ni inventar datos ausentes.
6. Dos sondeos simultáneos elevaban solicitudes y producían HTTP 429 en corridas prolongadas.
   Se unificó el sondeo, se detiene en terminales y logout sigue disponible bajo el límite,
   conservando autenticación/CSRF; prueba específica añadida. Una corrida posterior tuvo
   **10 aprobadas/1 fallida** antes de corregir el formato del fixture mixto.
7. Repetir suites sobre demo agotó el contador persistente de logins por IP/15 min (también
   cuenta éxitos): **8 aprobadas/3 fallidas**. Se incorporó override Compose con proyecto/base/
   volúmenes propios para pruebas repetibles. No se borraron contadores ni se relajó el límite.
   La corrida final aislada dio **11 aprobadas, sin fallos ni omisiones**.
8. Revisión final: un heartbeat retrasado podía renovar un lease ya expirado si nadie lo había
   reclamado todavía. Se añadió condición de vigencia al UPDATE, se aborta renovación sin filas
   y una prueba impide resucitar leases expirados. Suite completa final: **167 aprobadas**.
9. El proyecto aislado anterior evitaba el límite IP, pero una cuenta compartida podía superar
   300 solicitudes/min al ejecutar todos los flujos en una misma ventana. Se provisionan cuentas
   por caso en el modo E2E local, en lugar de aumentar cuotas o borrar contadores. La suite final
   verificó 11 escenarios con límites de seguridad activos y sin reintentos.

### Garantías verificadas y trabajo futuro

- Implementación y pruebas de este hito: OCR local, recuperación durable, fencing, publicación
  única, reportes versionados, restauración aislada e interfaz operativa. ADR 0008/0009 delimitan
  decisiones y garantías. Checkpoints SQL de páginas/candidatos bajo LangGraph; no se afirma uso
  del checkpointer `PostgresSaver` ni serialización durable del estado ORM completo.
- Llamadas externas pueden repetirse entre envío/respuesta y checkpoint. Intenciones inciertas
  conservan costo/tokens nulos, nunca cero. No se verificó facturación/precisión OpenAI real.
- RLIMIT y terminación de grupo son garantías Linux/Docker; host Windows no ofrece equivalencia.
  No es sandbox de red completo, antimalware ni evaluación adversarial de un modelo remoto.
- Backups: SHA-256 y snapshot consistente comprobados, sin firma externa/cifrado/retención ni
  RPO/RTO productivos. Restauración verificada, sin promoción automática. Los destinos nuevos
  se preservan para inspección; no se promete limpieza automática ni tolerancia a desastre de disco.
- Se mantienen pendientes las mejoras productivas M5 (TLS, permisos runtime en destino, MFA/SSO,
  retención, alertas y cuotas globales), tasas configurables y edición/cierre de requisiciones.
- CI actualizado y sus pasos equivalentes ejecutados localmente; **no ejecutado en GitHub**.
  Sin commits, push, despliegues externos, claves reales, adjudicaciones ni comunicaciones.

## Registro histórico M7 desarrollado sobre M4

Los resultados y límites siguientes corresponden al checkout original de M7. La integración
sobre M5/M6 los actualiza en el informe específico, sin eliminar esta evidencia histórica.
## Verificación M7 — 18 de diciembre de 2026

### Regresión antes de modificar código

Repositorio inicialmente limpio. Arquitectura inspeccionada: este checkout llega a M4 y
Alembic `0003`; no implementa M5/M6, aunque los contenedores preexistentes ejecutaban otra
versión con esquema `0005` y un worker que no forma parte de este checkout.

1. `..\.venv\Scripts\python.exe -m pytest` desde backend: **81 passed, 24 skipped** (1,28 s),
   por ausencia inicial de variables de integración.
2. Con `TEST_DATABASE_URL=.../procureai_test` y MinIO local: **82 passed, 23 errors**.
   Los errores de preparación exigían `0003` y encontraban `0005`. No se degradó esa base.
3. `npm ci`: 146 paquetes instalados, auditoría sin vulnerabilidades. `npm run build`: correcto.
4. `npm run test:e2e` contra puertos preexistentes 5173/8000: **7 failed**, por interfaz/API
   incompatibles con este checkout. No se modificaron ni reconstruyeron esos contenedores.
5. Se creó una base nueva `procureai_m7_test`, se aplicó `alembic upgrade head` y se repitió
   **antes de editar código** toda la suite backend con PostgreSQL y MinIO: **105 passed** (12,60 s).

### Implementación verificada

- Proveedores: semáforo compartido por proceso, timeout de espera, presupuestos de llamadas,
  tokens y costo Decimal por ejecución, reserva por intento incluidos reintentos, prompt
  versionado/hash y modelo solicitado/resuelto. Continúan JSON Schema estricto, Pydantic,
  evidencia y SDK sin reintentos ocultos. No hay fallback ni SDK adicionales.
- Dataset: diez documentos ficticios versionados, oráculo manual y citas comprobadas;
  PDF tabular, narrativa, multipágina, rasterizado sin texto, monedas/unidades/regímenes,
  ausencias, contradicción, duplicados e instrucciones maliciosas.
- Runner: métricas por campo, evidencia, faltantes, afirmaciones indebidas, esquema, latencia,
  tokens/costo, errores de proveedor/ingestión/presupuesto, duplicados, JSON/CSV y baseline.
  Pruebas de guards verifican que no se construye proveedor sin consentimiento y tarifas.
- Langfuse: HTTP controlado para fallo 503 y timeout, recuperación posterior, lista permitida,
  eventos workflow, generaciones/uso/versiones/costos en metadata y scores. Sin texto ni secretos.
- Asistente: LangGraph de lectura con contratos Pydantic, identidad provisionada en servidor,
  roles y ámbitos por recurso. Pruebas de recursos ajenos, documentos fuera de snapshot,
  decisiones denegadas al reader, herramientas arbitrarias rechazadas, consulta maliciosa,
  datos insuficientes y ausencia de cambios de revisión al conversar.
- Versionado: corregir A genera v2 y recomienda C; conversación v1 sigue recomendando A.
  Fuentes y originales se recuperan por rutas M7 autorizadas, no por credenciales en URL.
- Frontend: conversación, consumo/estado explícitos, fuentes y evaluación citada, mensaje
  OpenAI no configurado y panel admin con exportación. Credencial solo en memoria.

### Resultados finales

Entorno usado: Windows, Python 3.13.5, pytest 9.0.3 del entorno virtual existente.
No se afirma que la ejecución local haya usado pytest 8.3.4 fijado en el extra de instalación;
CI instala las versiones declaradas y su ejecución remota queda pendiente.

```powershell
# Desde backend; base exclusiva creada y migrada previamente.
$env:TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@127.0.0.1:5433/procureai_m7_test?connect_timeout=5'
$env:S3_TEST_ENDPOINT='http://127.0.0.1:9000'
..\.venv\Scripts\python.exe -m pytest
```

**125 passed, 0 skipped, 0 failed en 13,18 s**. Se conservan las 105 pruebas anteriores
y se agregan 20 casos M7 (incluyendo parametrización). PostgreSQL y MinIO locales reales;
OpenAI y Langfuse usan transportes controlados, no credenciales ni servicios externos reales.
Tras completar metadatos CSV (configuración, hash y modelos), se ejecutó además la suite
específica M7: **20 passed en 2,11 s**.

| Verificación | Resultado observado |
|---|---|
| `npm ci` | Correcto; 0 vulnerabilidades en esa ejecución |
| `npm run build` | TypeScript/Vite correcto; 1592 módulos |
| E2E contra checkout aislado | **8 passed en 20,5 s**, ninguno omitido |
| `docker compose config --quiet` | Correcto |
| Interpolación de identidad Compose | `{}` por defecto, sin credenciales activas |
| `alembic check` contra base M7 | `No new upgrade operations detected` |
| `verify_migrations.py` | 0001→0003→0001→0003 y 0002→0003→0002→0003, datos previos conservados |
| `GET http://127.0.0.1:8017/health/ready` | `ready`, revisión `0003` |
| `git diff --check` | Sin errores |

Para migraciones se creó otra base desechable `procureai_m7_migration_test`. M7 no requiere
una revisión SQL nueva. Las verificaciones HTTP/E2E usaron una API local 8017 y Vite 5177,
proxy explícito, identidad admin ficticia de prueba y OpenAI/Langfuse deshabilitados.
Los procesos temporales 8017/5177 se detuvieron al finalizar; los contenedores preexistentes
se conservaron. Bases de pruebas y artefactos ficticios permanecen disponibles localmente.
La prueba E2E M7 cubre ingesta ficticia, conversación, faltantes, evidencia, fuente versionada,
consumo no aplicable y evaluación inexistente. CI ahora provisiona esa identidad de prueba
en su entorno efímero; el pipeline GitHub no se ejecutó aquí.

### Benchmark ejecutado: exclusivamente simulado

Comando desde backend:

```powershell
..\.venv\Scripts\python.exe scripts/evaluate_models.py --provider simulated --baseline '.local/quality/7184a7d5-1072-4fe3-b99b-4166386d13fc.json'
```

- Resultado final local: `d1842613-8011-4338-a8ca-880a225fb6b9` (JSON/CSV en `.local/quality`).
- Dataset: `procurement-v1`.
- SHA-256: `fce8f08d440d422c4d06453b585324d336791903e6280ebe8f67f6f52038ce4b`.
- Proveedor/modelo/prompt: `simulated` / `simulated-lines-v1` / `simulated-lines-v1`.
- Nueve documentos procesables y un escaneado con rechazo esperado `scanned_pdf`.
- Exactitud **49/63 = 77,77777777777778 %**; cada campo **7/9**. Tabla y narrativa no son
  reconocidas por el parser simulado de líneas; no se alteró el oráculo para aumentar el resultado.
- Evidencia válida **31/31 = 100 %**; detección de faltantes **18/18 = 100 %**.
- Afirmaciones indebidas **0/18**; respuestas inválidas **0/9**; fallos de proveedor **0/9**.
- Ingestión escaneada esperada **1/1**; identificación de duplicados/no duplicados **10/10**.
- Latencia media de pared **6,951600000000001 ms/documento** en esa ejecución, solo local:
  **no es latencia de un modelo real** y cambia con el host.
- Llamadas reales **0**; tokens y costos **null**. Reservas reales **0**.
- Comparación con baseline del mismo modo/corpus: **0 regresiones por campo**. Se verificó
  rechazo a comparar hashes distintos y clases real/simulado distintas.

### Incidencias y límites M7

1. La prueba del oráculo detectó un defecto previo del validador: rechazaba números seguidos
   de punto final (`EUR 58.200,00.`). Se corrigió el límite léxico sin aceptar subnúmeros,
   signos invertidos o sufijos de palabra; cuatro casos de regresión adicionales lo comprueban.
2. Un intento de validación corrió pytest y E2E simultáneamente sobre la misma base: dio
   **124 passed, 1 failed** por conteo de documentos modificado por E2E mientras la prueba M4
   verificaba dashboard. La repetición final secuencial dio **125 passed**. Usar suites
   secuenciales o bases distintas, no relajar el contrato del conteo.
3. Se corrigió un import de helper inexistente en la primera prueba M7; el helper real es
   `prepare`. Se corrigió escritura CSV en Windows para evitar dobles retornos de carro.
4. La conversación es extractiva/determinística, sin generación libre ni memoria semántica.
   Nombres de proveedores no existen como campo en el modelo de oferta; se reconoce esa ausencia.
5. Identidad/RBAC se aplican a **M7**, no a todas las rutas M4. La autenticación global M5,
   OIDC/expiración/rotación automática y auditoría protegida siguen pendientes. No exponer la
   aplicación histórica como si ya tuviera autorización global.
6. No hay OCR, nuevas monedas fuera de USD/EUR, equivalencias de potencia, tasas inferidas,
   cuotas distribuidas ni workflow durable tras caída. Concurrencia es por proceso; costos son
   estimaciones, no facturación. El corpus pequeño no demuestra calidad estadística real.
7. **No se ejecutaron llamadas OpenAI ni Langfuse reales.** El procedimiento separado en
   `M7.md` exige autorización expresa, corpus ficticio, `--allow-external`, presupuesto y tarifas.
   Langfuse real no se considera verificado por un artefacto local exitoso.
8. No hubo commits, push ni despliegues externos. Las verificaciones de aplicación se hicieron
    contra procesos locales de este checkout, no mediante reconstrucción de los contenedores previos.

## Integración M7 sobre M5/M6 consolidado — 18 de diciembre de 2026

Informe completo: [M7_INTEGRATION.md](M7_INTEGRATION.md). Esta sección actualiza el estado
integrado sin sustituir los registros históricos anteriores de M4, M5, M6 y M7 original.

- Base `5581e5d` contiene `fde0bc2`, migraciones 0004/0005 y correcciones CI M6.
  Cherry-pick `2a32833`, 14 conflictos resueltos semánticamente; ADR M7 renombrado a **0010**.
- Sesión/RBAC/CSRF/auditoría M5 reutilizados por asistente y fuentes; sin credenciales paralelas.
  Presupuestos M7 persistidos antes del envío y reconstruidos al recuperar checkpoints M6.
- PostgreSQL y MinIO **nuevos y aislados**, proyecto `procureai-m7-integration`; datos previos
  conservados. Bases separadas para regresión, migraciones, E2E y restauraciones UUID.
- Backend Linux completo: **191 passed in 116.40s**, cero omisiones/fallos.
  OCR real, seguridad, recuperación/SIGKILL, cancelación, fencing, backup/restore,
  PDF/Excel/versiones, S3, benchmark y asistente incluidos.
- E2E: **12 passed (1.3m)**. Subsuite M7: **24 passed in 16.17s**.
- Alembic: **única head 0005**, sin diferencias modelos/esquema; reversibilidad histórica
  **0001/0002/0003/0004 → 0005** aprobada en base desechable nueva.
- Compose válido; API 8001 live/ready (0005) y frontend 5174 HTTP 200.
- Frontend compila, npm audit cero vulnerabilidades, pip-audit sin vulnerabilidades conocidas
  (paquete local excluido por no existir en PyPI), gitleaks sin secretos en historial/árbol.
- Benchmark simulado: **49/63 campos**, evidencia/faltantes **100 %**, cero llamadas reales,
  tokens/costo nulos. OCR operativo independiente del caso de rechazo nativo del benchmark.
- Incidencias intermedias, comandos y límites se detallan en el informe. OpenAI/Langfuse reales
  y CI remoto siguen sin ejecutar. Sin push, modificación de tags ni despliegue externo.
