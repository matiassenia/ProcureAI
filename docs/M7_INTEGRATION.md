# Integración M7 sobre M5/M6 — 18 de diciembre de 2026

## Historial y alcance

- Rama `feat/m7-ai-intelligence-integrated`, inicialmente limpia en `5581e5d`.
- Base consolidada: `fde0bc2`, correcciones CI `2a41711`/`414ae4d` y merge `5581e5d`.
- M7 recuperado mediante `git cherry-pick 2a32833`; su padre/base es M4 `ea2ebca`.
- `backup/m7-before-integration` conserva `2a32833`.
- Antes de integrar se confirmó que HEAD contiene `0004_security.py`, `0005_operations.py`
  y ADR M5/M6 `0006`–`0009`. Se mantiene una sola head Alembic: **0005**.

Se recuperan proveedores acotados, presupuestos, benchmark/oráculo, runner, métricas,
conversación, fuentes, UI, E2E y documentación M7. La identidad provisional M7 se adapta
a la sesión M5; las reservas en memoria se integran con persistencia M6.

## Conflictos resueltos

**14 archivos con conflicto textual**, resueltos semánticamente:

| Archivos | Resolución |
|---|---|
| `.env.example`, `backend/app/infrastructure/config.py` | Mantener validación productiva M5 y parámetros OCR/worker M6; agregar límites/calidad M7 y validación Decimal. Retirar credenciales paralelas del asistente. |
| `.github/workflows/ci.yml` | Mantener Docker config efímero, readiness, suite Linux OCR/PG, migraciones, auditorías Python/npm, gitleaks y E2E M5/M6. Agregar benchmark simulado y desactivar proveedores externos explícitamente. |
| `backend/Dockerfile` | Mantener Tesseract, clientes PG, usuario sin privilegios y target verification; incorporar datasets y directorio de calidad. |
| `backend/app/main.py` | Conservar autorización global, auditoría, middleware, CORS con cookies/CSRF, salud 0005 y errores opacos; incorporar router M7. |
| `backend/app/application/analyses.py`, `extraction.py` | Combinar reserva M7 con intención persistida previa al envío y fencing M6; conservar checkpoints de páginas/candidatos, métricas e historial. Reconstruir reservas tras recuperación. |
| `backend/app/infrastructure/observability.py` | Conservar sanitización estricta M5; agregar eventos/generaciones/scores M7. Clasificar eventos por valor no nulo, porque el sanitizador conserva claves con nulos. |
| `frontend/src/App.tsx` | Conservar usuario/roles M5, controles y estado cancelado M6; agregar asistente/calidad y restringir panel administrativo. |
| `AGENTS.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/VERIFICATION.md` | Consolidar estado M1–M7 y conservar registros históricos de verificación de ambas ramas. |

Adaptaciones adicionales en archivos sin conflicto textual:

- `ai_routes.py`, `assistant.py`, `api/security.py`: principal desde `request.state.user`,
  sesión opaca M5, CSRF también para conversación POST, rate limit, cuatro roles existentes
  y auditoría `AuditedRoute`. Lecturas de organización única, sin ACL por propietario.
  Calidad solo ADMIN; decisiones ADMIN/REVIEWER/AUDITOR. Identidad nunca desde la pregunta.
- Fuentes: reautorización, snapshot versionado, pertenencia documental y hash del original.
  Usuario inactivo/sesión revocada pierden también acceso M7.
- Frontend usa `secureFetch` con sesión/CSRF, sin entrada bearer. E2E reutiliza fixtures/login
  M5 y espera al worker durable; no se omite por falta de token paralelo.
- `ExecutionBudget.restore` acumula reservas persistidas de intentos terminados/interrumpidos.
  Tokens/costo remotos desconocidos siguen nulos; reservas no se liberan. Intentos históricos
  sin reserva se contabilizan conservadoramente. Sin nueva tabla ni migración.
- ADR M7 renombrado de `0006-m7-quality-read-assistant.md` a
  `0010-m7-quality-read-assistant.md`, actualizado junto con sus referencias.
- `compose.verification.yaml` separa también puertos MinIO para comprobar S3 aislado.

## Funcionalidades preservadas y verificadas

- M1/M2: salud, persistencia, reglas Decimal, A/B/C/A2, duplicados, evidencia y fixtures explícitos.
- M3/M4: PDF/TXT, local/S3, OpenAI controlado/simulado separados, LangGraph, requisitos,
  revisiones/correcciones, concurrencia, decisiones y snapshots históricos.
- M5: login/logout, expiración/revocación, Argon2id, autenticación global, RBAC, CSRF,
  rate limiting, auditoría protegida/append-only, configuración productiva y telemetría filtrada.
- M6: OCR Tesseract real nativo/mixto/escaneado, bloqueo OCR incompleto, subproceso/límites Linux;
  cola, claim/lease/heartbeat/fencing, cancelación, reintentos y recuperación tras SIGKILL;
  checkpoint reutilizado y publicación única; PDF/Excel/JSON/TXT versionados;
  backup/restauración a base nueva con comparación de tablas y hashes originales.
- M7: corpus independiente, métricas JSON/CSV/baselines, presupuestos/semáforo,
  intención/modelo/prompt trazables, conversación extractiva, fuentes versionadas y roles M5.

Pruebas nuevas: matriz de cuatro roles con identidad M5 real y fuentes, CSRF, logout/inactividad,
auditoría sin preguntas, calidad administrativa y tres recuperaciones con límites independientes
de llamadas/tokens/costo. Un adaptador controlado comprueba desde otra conexión que la intención
y su reserva ya están confirmadas antes de entrar al proveedor. Sin llamadas externas.

## Aislamiento

Proyecto Docker nuevo `procureai-m7-integration`, PostgreSQL **17.5**, Tesseract spa/eng.
Puertos: PG **5434**, API **8001**, frontend **5174**, MinIO **9002/9003**.
Volúmenes nuevos `procureai-m7-integration_*`. La instancia preexistente `procureai` y sus
contenedores continúan separados; no se ejecutó reset, DROP ni eliminación de sus datos/volúmenes.

- Base nueva de regresión: `procureai_m7_regression_test`.
- Base nueva de reversibilidad: `procureai_m7_migration_test`, dentro del PostgreSQL aislado.
- E2E usa `procureai` **del proyecto nuevo**, distinta de pytest y del PostgreSQL preexistente.
  Provisionamiento con `COMPOSE_PROJECT_NAME` y `COMPOSE_FILE` explícitos.
- Pruebas operativas crean bases UUID `_test`/`_restore_test` adicionales; se conservan.
- Contenedor de resultado final conservado: `procureai-m7-full-run`, exit code **0**.

Suite final, desde imagen compilada con `docker build --target verification`:

```sh
docker run --name procureai-m7-full-run \
  --network container:procureai-m7-integration-minio-1 \
  -e TEST_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@postgres:5432/procureai_m7_regression_test?connect_timeout=5' \
  -e S3_TEST_ENDPOINT='http://127.0.0.1:9000' \
  procureai-m7-verification python -m pytest -q
```

El namespace MinIO aislado permite endpoint S3 loopback. En PowerShell, usar una sola línea.

## Resultados exactos

| Verificación | Resultado |
|---|---|
| Backend Linux completo M1–M7, PostgreSQL y S3 reales | **191 passed in 116.40s**, 0 fallidas/omitidas; exit 0 |
| Subsuite M7 tras ajustes de integración | **24 passed in 16.17s** |
| Playwright sobre servicios aislados reales | **12 passed (1.3m)**, ninguno omitido |
| Windows inicial, sin integración | **114 passed, 3 skipped, 73 deselected in 6.64s**; OCR/MinIO cubiertos después en Linux |
| `alembic upgrade head` en base nueva | Correcto |
| `alembic heads` | **0005 (head)**, única revisión |
| `alembic check` en regresión y API aislada | **No new upgrade operations detected.** |
| `scripts/verify_migrations.py` en base nueva | **0001/0002/0003/0004 → 0005**, reversibilidad y conservación histórica aprobadas; seis checks sin diferencias |
| Compose normal y override verificación/storage | `config --quiet`, exit 0 |
| HTTP aislado | live: ok; ready: ready con revisión 0005; frontend: HTTP 200 |
| Frontend `npm ci`, `npm run build` | Correctos; 1594 módulos compilados |
| `npm audit --audit-level=high` | **found 0 vulnerabilities** |
| `python -m pip_audit` | **No known vulnerabilities found**; paquete local procureai no auditable por PyPI |
| Gitleaks historial y árbol | **no leaks found** en ambos; historial inicial: 7 commits escaneados |
| `git diff --check` | Sin errores |

Incidencias previas al resultado final:

1. La primera invocación Docker de pytest excedió el timeout de la herramienta (120 s);
   el contenedor continuó y terminó con código 1, sin resumen recuperable por `--rm`.
2. Repetición con contenedor conservado: **2 failed, 186 passed, 2 skipped in 101.91s**.
   Los fallos eran umbrales arbitrarios demasiado holgados en las pruebas nuevas de recuperación
   por tokens/costo: permitían correctamente otra llamada. Se ajustaron para fijar el límite
   exactamente a las reservas persistidas antes de recuperar. MinIO se omitía por falta de
   endpoint; se habilitó una instancia aislada para la ejecución final.
3. Subsuite corregida y suite Linux final dieron los resultados verdes arriba.

## Benchmark: simulado explícito

`python scripts/evaluate_models.py --provider simulated` generó JSON/CSV local:
`backend/.local/quality/938f0bf3-9068-4d10-95c1-b202483bd604.{json,csv}`.

- Dataset `procurement-v1`, SHA-256
  `fce8f08d440d422c4d06453b585324d336791903e6280ebe8f67f6f52038ce4b`.
- Proveedor `simulated`, modelo solicitado/resuelto y prompt `simulated-lines-v1`.
- Exactitud **49/63 = 77,77777777777778 %**; evidencia **100 %**; faltantes **100 %**.
- Afirmaciones indebidas, respuestas inválidas y documentos fallidos: **0 %**.
- Ingestión esperada y duplicados: **100 %**. Media local **5,5025 ms/documento**.
- **0 llamadas reales**, tokens/costos de uso **null**. Reservas reales cero.
- Benchmark de texto nativo: escaneado con rechazo esperado `scanned_pdf`; el OCR operacional
  M6 se verifica separadamente y permanece habilitado en API/worker.
- La suite prueba comparación por campos y rechazo de modos real/simulado o corpus distintos.

## Limitaciones pendientes

- **No se ejecutaron OpenAI ni Langfuse reales, ni pipeline remoto de GitHub.** Adaptadores
  externos verificados con transporte controlado; el benchmark no acredita calidad LLM real.
- Asistente extractivo/determinístico, sin síntesis libre ni memoria semántica. El esquema de
  oferta no aporta nombre nominal de proveedor y no se inventa.
- Reservas por análisis y semáforo por proceso: sin cuotas globales distribuidas ni exactly-once
  remoto. Una caída entre envío y checkpoint puede duplicar consumo externo desconocido.
- Organización única M5; sin multi-tenant/ACL por propietario, SSO/MFA productivos,
  antimalware/sandbox de red completo, retención/firma/cifrado de backup, RPO/RTO productivos,
  tasas configurables ni edición/cierre de requisiciones.
- Garantías duras del parser en Linux/Docker, no equivalentes al host Windows.

Sin push, modificación de tags Git, force-push ni despliegue externo. El cherry-pick se
concluye localmente; se conservan respaldo y registros históricos de verificación.
