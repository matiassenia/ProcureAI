# ADR 0007: Telemetría mínima y límites operativos M5

Estado: aceptada.

## Decisiones

- Logs JSON UTC por lista permitida: evento, método, plantilla de ruta (sin parámetros/query),
  estado, duración y correlation ID UUID. UUID inválido se reemplaza; respuesta devuelve
  X-Correlation-ID. Sin excepciones completas, cuerpos, cookies, Authorization o prompts.
  Mensajes de bibliotecas se sustituyen por `library_event`; se suprime logging HTTP verboso.
  Nginx no registra accesos con query. Validación HTTP no devuelve valores recibidos.
- OpenTelemetry SDK/OTLP HTTP opt-in (`OTEL_ENABLED`, `OTEL_ENDPOINT`), sin instrumentación
  automática de SQL/LLM ni captura de contenido. Spans HTTP, ejecución y metadatos de intentos;
  counters HTTP/errores/ejecuciones/intentos/tokens e histogramas de duración. Sin atributos de
  usuario ni cardinalidad por documento en métricas. Sin stacktraces ni mensajes remotos.
- Langfuse opcional: filtro de claves y valores antes de exportación. Modelo, tokens,
  costo estimado Decimal (si hay uso y tarifas), latencia, errores y reintentos se conservan por
  intento en SQL. Spans de IA incluyen metadatos sanitizados; no prompts ni respuestas.
  No se afirma costo real sin uso reportado. Sin tokens en simulado.
- Límites IA por ejecución: máximo de llamadas reservando documentos × (1 + reintentos),
  caracteres totales, salida por llamada, timeout y reintentos. Rechazo antes
  de crear proveedor si no cabe el presupuesto. No es presupuesto monetario global diario
  ni límite de factura: múltiples ejecuciones autorizadas pueden acumular consumo.
- Documentos no confiables: mantener UUID/clave validada, hash, tamaño, MIME/firma, UTF-8,
  límites de páginas/texto y rechazo de rutas, corrupción/cifrado/escaneados. Añadir límite de
  100.000 objetos PDF y evitar extracción de imágenes al obtener bloques. No ejecutar
  adjuntos/JavaScript/herramientas; separación sistema/datos y validación literal de evidencia.
  Originales en volumen privado/S3, solo API autenticada con no-store/nosniff/CSP.
- CORS explícito, cookies Secure en producción, HSTS en API en ese modo, CSP y security headers
  en Nginx/API. Desarrollo loopback. Liveness sin SQL; readiness comprueba revisión 0004.
- CI ejecuta pip-audit, npm audit y Gitleaks redactado; hallazgos no se ignoran ni
  convierten en éxito. Actualizar dependencias vulnerables y repetir regresión.

## Límites

OTLP se verifica contra receptor HTTP loopback y decodificación protobuf. Langfuse/OpenAI reales
requieren autorización y entorno propios; no se verifican con credenciales reales en M5.
No hay sandbox/timeout duro de CPU o memoria de PyMuPDF, antimalware, límites distribuidos de
borde, alertas/SLO/dashboards operativos ni pentest. Límites de archivos no
garantizan resistencia a todo PDF hostil. Retención de sesiones/contadores y auditoría requiere
procedimiento operativo futuro. Los escáneres no demuestran ausencia de vulnerabilidades.
