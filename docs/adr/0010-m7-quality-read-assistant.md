# ADR 0010: evaluación versionada y asistente extractivo autorizado M7

Estado: aceptado. Fecha: 2026-12-18.

## Contexto

M7 se desarrolló sobre M4 y se integra sobre M5/M6 consolidados, con identidad global,
RBAC, CSRF, auditoría protegida, OCR, worker durable y versiones históricas.
M7 necesita comparar extracción y consultar procura con fuentes, sin convertir al modelo
en autoridad comercial ni introducir un acceso indirecto sin permisos.

## Decisión

1. Conservar `LLMProvider` como puerto. OpenAI sigue usando JSON Schema estricto,
   validación Pydantic/evidencia posterior y SDK sin reintentos ocultos. El prompt registra
   versión y hash de contenido; se conservan modelo solicitado y modelo resuelto por intento.
   Un semáforo compartido por límite y proceso acota solicitudes; reservas conservadoras
   por ejecución limitan llamadas, tokens y, con tarifas explícitas, costo Decimal.
   Los intentos sin consumo conocido no recuperan reserva. No se agregan SDK de otros proveedores.
2. Dataset declarativo ficticio, con oráculo manual, versión y SHA-256. PDF tabular,
   multipágina y escaneado se materializan realmente con PyMuPDF; el escaneado se rasteriza.
   Evaluador independiente del motor comercial. Los errores de ingestión no se puntúan
   como respuestas del LLM. Se exportan resultados JSON/CSV y regresiones por campo.
3. Asistente **extractivo determinístico**, con grafo `route_read_query → authorized_query`.
   El selector de intención es local y acotado, con alternativa explícita de tipo de consulta
   en UI. Las respuestas contienen datos y explicaciones fijas, no prosa generada por LLM.
   Las comparaciones vuelven a invocar el motor puro sobre el snapshot seleccionado.
   No se agrega base vectorial, ejecución de SQL arbitrario, herramientas LLM ni escritura.
4. Identidad exclusivamente desde sesión M5: ADMIN/PROCUREMENT/REVIEWER/AUDITOR.
   La consulta POST conserva CSRF y rate limit, con permiso de lectura para todos los roles.
   Decisiones requieren ADMIN/REVIEWER/AUDITOR, calidad ADMIN. El ámbito corresponde a
   la organización única M5, sin inventar ACL por propietario ni credenciales paralelas.
5. Rutas M7 de recuperación de evaluación y documento autorizan nuevamente en servidor.
   Documento debe pertenecer al snapshot permitido; se comprueba el hash del original.
   UI obtiene originales con sesión M5 y abre un Blob, sin incluir credenciales en URL.
   Las respuestas usan `Cache-Control: no-store`.
6. Artefactos de calidad locales, sin nueva tabla ni migración: el benchmark no altera datos
   de compras. En Compose tienen volumen `quality_data`. La UI administrativa solo lee
   resultados y exporta; ejecutar un modelo real exige CLI con consentimiento explícito.
7. Langfuse opcional usa REST ya disponible: trazas, eventos de nodos, generaciones y scores,
   con lista de metadatos permitidos. Costos estimados como cadenas en metadatos, sin prompts,
   documentos, preguntas, identidades, citas o respuestas. Fallos HTTP no bloquean el workflow.

## Consecuencias y límites

- M7 funciona sin OpenAI y reconoce datos faltantes. La conversación no simula una llamada LLM:
  declara `deterministic_read_only`, cero llamadas y tokens/costo no aplicables.
- No hay síntesis libre, memoria semántica, consultas multiintención ni proveedor generativo
  conversacional. Las consultas ambiguas pueden exigir selección de tipo. El esquema de oferta
  no tiene nombre de proveedor; el asistente no lo inventa.
- Se conserva login, expiración y revocación M5; no se añade federación OIDC.
- Las reservas de llamadas/tokens/costo se registran en intenciones persistidas antes del envío,
  con guard de lease/token. Se reconstruyen al recuperar, sin liberar consumo desconocido;
  intentos históricos sin reserva agotan conservadoramente el límite. Checkpoints evitan
  repetir documentos terminados. No se necesita migración: métricas JSONB y revisión 0005.
- Límites de concurrencia son por proceso; cuotas distribuidas/mensuales por organización y
  facturación efectiva quedan fuera. La reserva en bytes UTF-8/JSON más holgura es conservadora;
  no sustituye las cuotas de cuenta del proveedor. Costos son estimados con tarifas aportadas.
- El corpus pequeño permite regresión y no acredita calidad estadística de ningún modelo real.
  El benchmark conserva su modalidad nativa sin OCR y rechazo `scanned_pdf`; el flujo
  operacional mantiene OCR M6 y sus pruebas independientes. Contenido ficticio malicioso sigue siendo
  dato no confiable; una cita literal por sí sola no prueba veracidad semántica de una oferta.
- No hay entrega garantizada ni cola de telemetría. La compatibilidad con Langfuse real y el
  comportamiento de OpenAI real requieren el smoke separado y autorizado.
