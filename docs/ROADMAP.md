# Hitos y alcance

## Ejercicio de selección: ventana de tres horas

Prioridad: un recorrido vertical pequeño, verificable, con las fases 1 y 2. Esta ventana
es un presupuesto de alcance, no una afirmación de horas medidas ni de producto terminado.

| Hito | Entrega | Criterio verificable |
|---|---|---|
| M0 | Arquitectura, ADR, convenciones | Documentos revisables y entorno inventariado |
| M1 (fase 1) | Compose, API, PostgreSQL, Alembic, UI | Migración aplicada, health y readiness, UI HTTP |
| M2 (fase 2) | Dominio, fixtures A/B/C/A2, comparación | Pruebas de reglas, USD 187000 para C, A2 excluida, A recomendada |
| M2.1 | Recorrido persistido y UI básica | Ejecutar demo, recuperar evaluación, comprobar referencias |

Estado de la entrega inicial: M0, M1 base, M2 y M2.1 comprobados localmente. El bloqueo
inicial de MinIO se resolvió en el desarrollo ampliado M3 mediante compilación desde fuente.
Evidencia histórica y actual en `VERIFICATION.md`.

La demo original de fixtures carga exclusivamente documentos TXT ficticios incluidos. No
incluye ingestión real, extracción PDF/LLM, edición humana ni adjudicación. La UI muestra
la revisión pendiente. Una ejecución histórica registra razones; no registra aún decisiones
humanas. Si el entorno bloquea una comprobación, se registra como pendiente.

## Portfolio ampliado (fuera del ejercicio)

| Hito | Alcance | Criterio de salida |
|---|---|---|
| M3 / fase 3 | S3, PyMuPDF, puerto LLM, OpenAI, LangGraph | PDF real con citas verificadas, reintentos e idempotencia; fixtures siguen sin claves |
| M4 / fase 4 | Dashboard, cargas, revisión y consultas borrador | Usuario revisa campo y evidencia; ningún envío automático |
| M5 / fase 5 | Autenticación, RBAC, auditoría, Langfuse | Autorización probada; costo, tokens, latencia y errores trazables |
| M6 / fase 6 | OCR local, ejecución durable, informes y recuperación | PDF/Excel/JSON/TXT versionados, worker recuperable, restore aislado y E2E |
| M7 | Proveedores acotados, calidad y asistente de procura | Corpus independiente, runner reproducible, consultas autorizadas con fuentes y E2E |

### Entrega M3

Implementados: puertos de almacenamiento y LLM, backend local y S3/MinIO, PDF/TXT con
páginas/bloques, validación de evidencia, OpenAI y simulado explícitos, once nodos LangGraph,
persistencia de estados/resultados, reportes JSON/TXT, borradores y UI mínima de carga/revisión.
MinIO fue comprobado con salud y flujo S3 real. OpenAI se verificó con HTTP controlado, sin
llamadas externas. Langfuse recibe solo metadatos opt-in y se verificó con transporte controlado;
un servicio real queda pendiente. Sin credenciales no se puede verificar calidad de extracción
OpenAI ni facturación real. Esto no se presenta como extracción LLM de la simulación.

Por petición expresa, reportes, borradores y UI mínima se anticiparon desde M4/M6 a M3
(ADR 0004). El ejercicio inicial de tres horas no incluye esta ampliación. Permanecen para
M4 la revisión editable, confirmaciones humanas persistidas, requisitos configurables y dashboard;
M5/M6 conservan auditoría protegida, RBAC, observabilidad operativa e informes PDF/E2E ampliados.

El workflow es síncrono e idempotente para repeticiones terminales, sin recuperación durable
de caídas. Su evolución a cola/checkpoints se decidirá por volumen y necesidad operativa.

Se incorpora CI básico y smoke de UI anticipadamente para comprobar M1/M2. Esto no
completa la fase 6. No se despliega externamente ni se envían comunicaciones.

### Entrega M4

Implementados: interfaz empresarial React/TypeScript/Tailwind con Button basado en shadcn/ui,
sidebar y navegación responsive/accesible, dashboard con contadores SQL, requisiciones manuales,
listados paginados/filtrados, carga vinculada a requisición, comparador y revisión dividida.
Los campos distinguen extraído, confirmado documentalmente y manual sin evidencia.

Persistencia transaccional de correcciones/decisiones con motivos, UUID, fechas, valores
original/previo/corregido y evidencia. Cada corrección/confirmación invoca el motor existente y
genera evaluación, reporte y borradores nuevos. Versiones anteriores accesibles en solo lectura,
descarga TXT y copia de consultas, sin envío. Control de concurrencia con revisión esperada y
bloqueo SQL; 409 exige recarga. La aprobación requiere estado revisado y no crea una orden.

Migración 0003 conserva resultados M3 como v1. Se incorporan pruebas backend, concurrencia
con dos conexiones PostgreSQL y Playwright para los flujos M4, preservando regresión A/B/C/A2.
Resultados ejecutados en `VERIFICATION.md`; decisión de arquitectura en ADR 0005.

Límites explícitos: comparación USD, sin tasas configurables para nuevas requisiciones;
creación/consulta de requisiciones con estado abierta, sin edición/cierre; visor PDF nativo
con descarga alternativa; no hay OCR ni reportes PDF. Los registros se atribuyen al entorno
de desarrollo, sin simular autenticación. M5 incorpora identidad/RBAC y auditoría protegida;
M6 mantiene informes ampliados y automatización operativa. El workflow síncrono conserva
  la limitación de recuperación ante caída de M3. No se amplía silenciosamente a M5/M6.

### Entrega M5

Implementados: usuarios PostgreSQL, Argon2id, sesiones opacas hasheadas y revocables,
expiración, login/logout UI, bootstrap interactivo y gestión administrativa por API.
RBAC global de cuatro roles, CSRF, CORS explícito, security headers y contadores atómicos
de fuerza bruta/rate limiting. Una organización; no se simula aislamiento multi-tenant.

Auditoría transaccional de cambios, acceso y resultados con UUID de correlación, usuario y UTC.
Nuevas revisiones con identidad autenticada; anteriores preservan actor de desarrollo y NULL.
Triggers append-only y script de permisos SQL runtime; originales privados y PDF más acotado.
Logging JSON, OpenTelemetry OTLP HTTP opt-in y Langfuse opcional, metadatos sanitizados y
presupuestos configurables de llamadas/entrada/salida/reintentos IA por ejecución.
CI incorpora análisis de dependencias y secretos. ADR 0006/0007 y evidencia en VERIFICATION.

Completitud limitada: administración por API, configuración por entorno. Pendientes MFA/SSO,
recuperación de cuenta, retención/limpieza, sandbox PDF/antimalware, WORM externo, cuotas
globales, alertas y validación en infraestructura productiva. OpenAI/Langfuse reales siguen
sin probar con credenciales. M6 continúa con informes ampliados y automatización operativa;
M5 no autoriza exposición pública ni declara preparación para producción.

### Entrega M6

Implementados: OCR Tesseract spa+eng solo en páginas sin texto utilizable, geometría/confianza/
procedencia, advertencias y bloqueo de publicación incompleta. Parser PDF/OCR en subproceso
con timeout y límites duros Linux; Docker worker acotado. Fixtures escaneado/mixto explícitos.

Cola PostgreSQL, worker independiente Compose, claims/leases/heartbeat y fencing. Recuperación
tras caída, máximo de intentos, cancelación, reintentos autorizados y checkpoint JSONB de
candidatos por documento bajo la orquestación LangGraph existente. Intenciones IA registradas
antes del envío, consumo incierto explícito y presupuesto acumulado. No exactly-once remoto.

ReportLab/openpyxl: PDF profesional y Excel de seis hojas desde versiones persistidas;
requisición, resumen, comparación, requisitos, tasas, faltantes, duplicados, evidencias y decisiones.
RBAC/versionado/vigencia preservados, strings Excel sin fórmulas e importes numéricos + exactos.
UI incorpora calidad/OCR, progreso, historial, reintentos y descargas PDF/Excel/JSON/TXT.

CLI backup de snapshot consistente + originales + manifiesto SHA-256. Restore a base NUEVA
`_restore_test`, sin borrado; comparación de todas las tablas y reubicación de originales aislados.
Suite Linux Docker `verification` y CI actualizado; pruebas de worker terminado forzosamente,
publicación única, límites, reportes abiertos con parsers y recuperación de usuarios/decisiones/auditoría.
ADR 0008/0009, guía BACKUP_RESTORE y evidencia exacta en VERIFICATION.

Trabajo futuro explícito: retención/cifrado/firma externa de backups y RPO/RTO del entorno,
observabilidad/alertas productivas, antimalware, permisos runtime en destino, tasas configurables,
edición/cierre de requisiciones y las mejoras de identidad M5 pendientes. No se incorpora broker
adicional, adjudicación, envío automático, despliegue externo ni credenciales reales.

### Entrega M7

M7 se desarrolló originalmente sobre M4 y se integra sobre M5/M6 consolidados. Se reutilizan
sesión, CSRF, RBAC y auditoría M5. Las reservas previas a llamadas se persisten en métricas
y se reconstruyen tras recuperación, conservando checkpoints y fencing M6. ADR 0010.

Implementados: límites por ejecución con reserva antes de cada intento, concurrencia OpenAI
por proceso, prompt/modelo versionados, corpus ficticio de diez documentos y oráculo manual,
runner con métricas por campo/evidencia/faltantes/alucinación/estructura/latencia/uso/costo,
comparación de prompts y JSON/CSV. Langfuse agrega eventos de nodos, generaciones y scores,
solo con metadatos permitidos y tolerancia a indisponibilidad.

Asistente extractivo/determinístico en LangGraph, consultas tipadas de solo lectura, fuentes
documentales y versiones autorizadas, reutilización de reglas puras y panel administrativo.
No hay agente generativo, síntesis libre, escritura, aprobaciones ni envío de comunicaciones.
La consulta de proveedores reconoce que el esquema no contiene identidad nominal de proveedor.

Verificación local y resultados exactos en `VERIFICATION.md`. El benchmark ejecutado es
simulado; no se acreditan resultados de OpenAI real. Smoke separado con consentimiento,
corpus ficticio y presupuesto en `M7.md`. No se ejecutaron llamadas OpenAI/Langfuse reales.
Pendientes: cuotas distribuidas, OIDC y verificación externa autorizada.
