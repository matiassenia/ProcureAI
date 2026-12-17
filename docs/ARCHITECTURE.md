# Arquitectura

## Estado: fases 1 y 2, M3 y M4

Monolito modular con API FastAPI, contratos Pydantic, persistencia SQLAlchemy 2 y PostgreSQL.
Frontend React/TypeScript/Vite, Tailwind y componentes de estilo shadcn/ui versionados localmente.
Docker Compose proporciona PostgreSQL, migración one-shot, API y frontend. MinIO se
declara en el perfil opcional `storage`; local es el backend documental por defecto.

```text
React → HTTP /api/v1 → aplicación → dominio determinístico
                            └── SQLAlchemy → PostgreSQL
fixtures locales → referencias verificadas → aplicación
PDF/TXT → DocumentStorage (local / S3) → PyMuPDF / UTF-8 → LangGraph
                                                        ├── LLMProvider (simulated / openai)
                                                        ├── validación de evidencia → dominio
                                                        └── metadatos Langfuse (opt-in)
```

### Límites

- `domain`: requisitos, ofertas con fuentes, tipos monetarios y reglas puras.
- `application`: puertos, contratos de extracción, evidencia, LangGraph, reportes y coordinación.
- `infrastructure`: SQL, almacenamiento local/S3, PyMuPDF, OpenAI/simulado y exportación opcional.
- `api`: validación HTTP, errores y contratos de presentación.
- Frontend: no recalcula precios ni elegibilidad; presenta la respuesta del backend.

### Datos y trazabilidad

Cada documento fixture tiene SHA-256 de sus bytes UTF-8, nombre y contenido original.
Cada campo presente incluye una referencia con documento, página (1 en TXT) y cita exacta.
El cargador comprueba que la cita exista y corresponda al valor. La evaluación conserva
el snapshot completo de ofertas, requisito, tipo de cambio y su fuente, versión de reglas,
fecha y motivos. PostgreSQL guarda documentos (incluido A2 como documento distinto),
relaciones de duplicado y evaluaciones. JSON contiene importes como cadenas decimales.
La tabla de evaluaciones es un registro histórico de ejecución, no un sistema completo de
auditoría: control de acceso e inmutabilidad a nivel de base quedan para fase 5.

M3 añade originales PDF/TXT inmutables fuera de SQL y metadatos en `documents`, manteniendo
compatibles las filas anteriores. UUID, nombre original, tamaño, tipo, hash, backend, clave,
fecha de recepción, páginas/bloques y error se conservan. Al recuperar el original se verifica
tamaño y hash. Cada carga tiene identidad propia incluso si comparte hash con otra.
El nombre nunca se usa como ruta de disco u objeto. El backend de cada documento permite
recuperar cargas locales anteriores después de cambiar el backend de nuevas cargas a S3.

`analyses` registra la solicitud tipada, estado, progreso por nodo, intentos, resultado validado,
reporte y borradores. `analysis_documents` conserva selección de ofertas y duplicados. Los
snapshots comerciales mantienen evidencia y fuentes del escenario ficticio explícito.
Las ubicaciones por campo incluyen offsets sobre texto original y cajas PDF cuando la cita
está contenida en un bloque. TXT tiene página lógica 1 sin geometría. No se recortan espacios
de páginas, bloques ni citas. JSON monetario continúa siendo cadenas decimales.

### Reglas

Se exige al menos 1200 kW COP. kVA o PRP requieren aclaración; no se aplican factores
de potencia o de régimen inferidos. Un kW COP explícito inferior al umbral no cumple.
Garantía ausente genera advertencia, sin invalidar un requisito exclusivamente técnico.
Solo ofertas elegibles, no duplicadas y con precio convertido comparable participan en el
ranking por precio USD, plazo (si consta) y ID como desempate estable. Plazo desconocido
queda al final de un empate. No es una adjudicación ni una puntuación comercial ponderada.
Un tipo de cambio ausente impide comparar el precio, pero no altera elegibilidad técnica.
Redondeo monetario a centavos con ROUND_HALF_UP. Tipos de cambio positivos y explícitos.
Duplicado exacto por hash; representante canónico por ID ordenado, independiente del orden
de entrada. Duplicados conservan fuentes, resultado técnico y motivo de exclusión.

### Seguridad inicial

Pydantic estricto en límites relevantes, rechazo de floats monetarios y campos extra,
errores internos opacos y CORS limitado. Cargas acotadas: 5 MiB, 50 páginas y 60.000 caracteres
por documento por defecto; hasta diez documentos por ejecución. Se valida nombre, tamaño,
extensión, MIME, cabecera PDF, UTF-8 y estructura de PDF al procesar. Petición multipart
acotada incluso sin Content-Length; Nginx tiene un límite adicional de cuerpo.
Puertos Compose en 127.0.0.1; credenciales locales ficticias configurables. No es un
servicio listo para exposición pública: autenticación, RBAC, cuotas por usuario, análisis
antimalware, aislamiento del parser, retención y auditoría protegida pertenecen a sus hitos.

PyMuPDF extrae texto, no ejecuta código, JavaScript, enlaces ni adjuntos. PDF dañados,
cifrados, vacíos o con páginas escaneadas sin texto fallan explícitamente. No se realiza OCR
ni se inventa texto. El original se conserva si el análisis falla. El frontend trata texto
y reportes como contenido escapado; la descarga es TXT, no HTML ejecutable.

### Extracción M3 y evolución

`LLMProvider` devuelve candidatos con siete campos obligatorios, cada uno nulo o con valor,
página y cita. El esquema Pydantic y la validación de página, cita literal y valor se aplican
antes del dominio. Un resultado inválido no llega al motor. La ubicación la calcula la
aplicación, no el proveedor. Documentos se serializan como datos no confiables en el mensaje
de usuario; el mensaje de sistema prohíbe seguir sus instrucciones. No se habilitan herramientas,
envío de comunicaciones ni decisiones del modelo.

Modos diferenciados: `fixtures` usa el manifiesto manual; `simulated` usa un parser acotado
de líneas sobre el texto realmente extraído; `openai` usa salidas estructuradas del SDK y
requiere credencial explícita. No existe fallback. La demostración mantiene requisito y tasa
   ficticios versionados (`generator_demo_v1`). M4 añade requisitos mediante requisiciones;
   las tasas configurables permanecen pendientes.

### LangGraph y persistencia

Nodos: ingestión → texto → extracción estructurada → esquema/evidencia → duplicados →
normalización monetaria → evaluación técnica → registro → reporte → borradores → revisión
humana pendiente. Cada nodo tiene transición a `failed`; las propuestas parciales no se publican.
Solo errores transitorios de proveedor reintentan (máximo configurable 0–3 reintentos por
documento), con backoff limitado. El SDK tiene sus reintentos internos desactivados.
Duplicados y normalización usan helpers del motor existente; `evaluate` vuelve a comprobar
esas mismas reglas al producir la evaluación técnica/comparación final, sin duplicar lógica.

El cliente crea una solicitud con UUID idempotente y ejecuta el análisis síncronamente.
Un claim SQL atómico `queued`→`running` evita dobles ejecuciones; estados terminales se
recuperan sin repetir llamadas. Se guarda progreso por nodo y el GET permite consultarlo
durante ejecución. No hay cola ni checkpoints durables: una caída de proceso en `running`
necesita una nueva solicitud explícita. Fallos transitorios de persistencia pueden impedir
guardar el último evento; la API responde 503. No se afirma ejecución exactamente una vez
ante caídas entre una llamada externa y su registro.

### Reportes, consultas y métricas

Reportes JSON/TXT incluyen comparación, elegibilidad, ausencias, duplicados, tasas, citas,
reglas y motivos de recomendación. Los borradores B/C se generan por hallazgos, no por
nombre de proveedor fijo: potencia COP en kW cuando requiere aclaración y garantía cuando
no consta. Todos son `draft_not_sent`; ningún adaptador envía comunicaciones.

Cada intento registra proveedor, modelo, latencia, error, reintento y tokens si están disponibles.
Costo estimado con Decimal únicamente si existen ambos usos y ambas tarifas explícitas.
Simulación: cero llamadas reales, tokens/costo nulos. Fixtures conserva su contrato anterior
de cero uso IA. Los originales y citas no entran en telemetría. Langfuse es una exportación
REST opcional de metadatos permitidos, desactivada por defecto; fallos no invalidan análisis.
Se deshabilita tracing de LangSmith alrededor del grafo para evitar exportación implícita
de contenido. La integración OpenAI se verifica con transporte HTTP controlado; su acceso
real y un servidor Langfuse real quedan sin verificar en ausencia de credenciales/servicio.

### MinIO

El registro Quay continuó respondiendo 401. El upstream documenta distribución comunitaria
desde fuente. Se compila una imagen local desde el commit oficial fijado en el Dockerfile,
sin depender de imágenes binarias de terceros. Salud, consola y S3 se comprobaron localmente.
El backend local y las pruebas sin `S3_TEST_ENDPOINT` no dependen de MinIO. No se declara
una evaluación de seguridad o actualización continua de la versión histórica fijada.

## Requisiciones y revisión persistida M4

ADR 0005 describe el cambio. `requisitions` guarda UUID, título, descripción, requisito tipado,
moneda USD, estado abierta y fechas. Los requisitos creados por usuario se marcan como manuales.
`AnalysisRequest.requisition_id` es opcional para mantener los clientes M3. Cuando está presente,
se usa ese requisito y no las tasas ficticias. Sin él sigue el escenario explícito M3.

`analyses.revision` es el contador de concurrencia; `review_state` es independiente del estado
de procesamiento. `analysis_versions` guarda resultados/reportes/borradores históricos, con
UUID, versión y fecha. La migración copia resultados M3 completos a v1, sin reextracción.
`reviews` conserva actor de desarrollo, motivo, fecha, UUID, revisión, versión de evaluación,
estado y cambios con original/previo/corregido. La v1 y los originales no se editan.

La aplicación bloquea la fila de análisis, comprueba `expected_revision` y guarda todo en una
transacción. Confirmaciones documentales reutilizan el validador de candidatos M3. Datos manuales
tienen fuente nula y procedencia manual; nunca se muestran como citas. Se invoca `evaluate`
después de cada corrección/confirmación. El cambio vuelve a pendiente e invalida la decisión
vigente, sin borrar el historial. Aprobar requiere recomendación y estado previo revisado;
toda decisión exige motivo. No hay orden de compra ni adaptador de envío.

Los GET de reportes y consultas resuelven última versión o versión histórica solicitada.
`is_current` y la marca histórica TXT impiden confundir un artefacto antiguo. La UI muestra
histórico de solo lectura, detecta nuevas revisiones por sondeo y exige recarga ante 409.
El backend calcula diferencias de precio con Decimal; el frontend solo las presenta.

La UI empresarial conserva el componente shadcn/ui Button existente, usa sidebar responsive,
rutas hash recuperables, labels, navegación por teclado y enlace de salto. Dashboard obtiene
conteos SQL, listados usan paginación/filtros y el panel dividido muestra PDF/TXT nativo,
página de evidencia, valores originales/actuales y formulario de revisión. Historial y reportes
se consultan por evaluación desde sus entradas de navegación. No se agregan métricas simuladas.

La persistencia es histórica a nivel de aplicación, no auditoría protegida de administradores SQL.
No hay identidad autenticada, RBAC, edición/cierre de requisiciones, tasas configurables ni OCR.
La moneda de comparación se limita explícitamente a USD hasta ampliar el contrato del motor.
