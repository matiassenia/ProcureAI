# ADR 0004: Documentos, proveedores y workflow M3

Estado: aceptada. Amplía M3 dentro del portfolio, fuera del ejercicio de tres horas.

## Decisión

- `DocumentStorage` y `LLMProvider` son puertos de aplicación. Adaptadores locales,
  S3/MinIO, OpenAI y simulación se ubican en infraestructura. Local es el valor por defecto.
- Los originales son inmutables, identificados por UUID y verificados por SHA-256 al leer.
  PostgreSQL conserva metadatos, páginas, ubicaciones y estados; el original reside en storage.
  Los documentos de fixtures anteriores conservan su contrato y almacenamiento histórico.
- PyMuPDF extrae texto y cajas por página, sin ejecutar JavaScript, adjuntos ni enlaces.
  TXT es UTF-8. Se rechazan archivos inválidos, vacíos, cifrados y PDF sin texto; no hay OCR.
- Un contrato Pydantic de candidatos exige los siete campos, cada uno nulo o con valor,
  página y cita. La aplicación valida esquema, cita literal y presencia del valor en ella
  antes de construir ofertas del dominio. La ubicación se calcula del texto, no del LLM.
- El simulado es un parser acotado de líneas de ofertas ficticias; no es IA ni extractor
  general. OpenAI exige selección explícita y credencial; no hay fallback silencioso.
  Los documentos son datos no confiables en un mensaje de usuario serializado como JSON.
  No se ofrecen herramientas al modelo; informes y consultas se generan determinísticamente.
- LangGraph encadena once nodos explícitos y una salida de error. Se reutilizan las reglas
  del dominio; solo fallos transitorios del proveedor tienen reintentos limitados. El SDK
  OpenAI no añade sus propios reintentos. Errores de esquema/evidencia no se autocorrigen.
- Ejecución síncrona en este monolito, separada en crear/ejecutar/consultar. PostgreSQL
  registra progreso por nodo y un claim atómico evita ejecuciones simultáneas. El UUID de
  solicitud permite creación idempotente; ejecutar un resultado terminal no repite llamadas.
  Una caída de proceso durante ejecución necesita una nueva solicitud; no se afirma una
  cola durable ni recuperación de checkpoints. Evolucionar esto solo al necesitar volumen.
- Todos los resultados terminan pendientes de revisión humana. Los borradores son texto;
  no existe adaptador de envío. Fallos no producen recomendaciones parciales publicadas.
- Telemetría local por intento: proveedor, modelo, tokens si existen, latencia, código de
  error y reintento. Costo Decimal solo con uso y tarifas explícitas; simulado sin costo ni
  llamadas reales. Langfuse es opt-in y recibe solo una lista permitida de metadatos,
  nunca nombres, texto, citas, respuestas ni documentos. Se desactiva tracing de contenido
  de LangSmith durante el grafo. Ningún exportador se activa por defecto.

## Consecuencias

MinIO no bloquea tests ni el inicio local. Los límites de tamaño, páginas, texto y cantidad
de ofertas acotan el recorrido. Sin autenticación todavía, la aplicación permanece local.
Reportes JSON/TXT y una UI mínima se anticipan desde M4/M6 por petición explícita de M3;
esto no completa esas fases. Retención, OCR, revisión editable y RBAC siguen pendientes.
