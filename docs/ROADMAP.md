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
| M6 / fase 6 | Integración/E2E ampliada, informes, CI/CD, demo | PDF/JSON de informe trazable, pruebas completas y pipeline reproducible |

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
