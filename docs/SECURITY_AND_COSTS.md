# Seguridad, errores, costos y limitaciones · v0.8.0

18 de diciembre de 2026 · Aplicable a la implementación existente y a su demostración local.

## Identidad y autorización

- Contraseñas Argon2id; sesiones opacas, hasheadas y revocables en PostgreSQL.
- Cookie HttpOnly, SameSite Strict; duración predeterminada ocho horas. HTTPS requiere Secure.
- Sesión obligatoria para datos comerciales, originales, evidencia, reportes e historial.
- CSRF en escrituras y CORS de orígenes explícitos. La UI no sustituye autorización backend.
- ADMIN administra; PROCUREMENT prepara/ejecuta; REVIEWER corrige/decide; AUDITOR consulta y lee auditoría.
- Organización única con lectura organizacional: no hay multi-tenant, ACL por documento ni propiedad individual.
- Límite de login: cinco intentos por cuenta y veinte por IP en quince minutos; autenticados, 300/min por defecto.
  No desactivar controles para demos o pruebas. Logout/cambios de acceso revocan sesiones.

La tabla de permisos completa se encuentra en el [manual de usuario](USER_MANUAL.md).
MFA/SSO y recuperación de cuenta no están implementados.

## Documentos y evidencia

Documentos y respuestas de extracción son datos no confiables. No se ejecuta contenido documental
ni se habilitan herramientas del LLM. Nombre/extensión/MIME/firma/codificación y límites se validan.
Por defecto: 5 MiB, 50 páginas, 60.000 caracteres y 100.000 objetos PDF internos.

Todo valor extraído conserva documento, página y cita textual; se verifica que la cita exista
y respalde el valor antes del dominio. No se inventan valores ausentes: son nulos. Los aportes
manuales se marcan sin evidencia. No hay conversión implícita kW/kVA ni COP/PRP.

PDF/OCR en subproceso desechable. Límites Linux predeterminados: 120 s por documento, 768 MiB,
120 s CPU y temporales de 16 MiB. OCR Tesseract local spa+eng: 150 DPI, 12 Mpx por página,
20 s por página. Una página OCR incompleta bloquea publicación; cualquier OCR requiere revisión.
Los límites RLIMIT duros no se prometen en Windows. No hay antimalware integrado.

Originales privados local/S3 con SHA-256. Backups no sustituyen una política de retención/cifrado;
ver [backup/restauración](BACKUP_RESTORE.md). No se declara archivo WORM: un propietario SQL
puede retirar los triggers append-only de auditoría/versiones.

## Revisión, concurrencia y ejecución durable

La recomendación necesita revisión humana. Aprobar exige «Revisado», identidad y justificación;
no adjudica ni crea orden. Los borradores no se envían. Correcciones conservan original,
anterior/nuevo, actor y motivo; reevalúan y devuelven el expediente a pendiente.

`expected_revision` y bloqueo SQL evitan sobrescrituras; 409 exige recarga explícita.
El worker escribe bajo token/lease, conserva checkpoints y no publica tras cancelar/perder lease.
La intención de llamada IA queda persistida antes del envío. Una caída puede provocar reenvío
remoto sin conocimiento completo del consumo: no hay garantía exactly-once para OpenAI.

## Manejo de errores

| Error | Comportamiento / respuesta operativa |
|---|---|
| 401 | Sin datos comerciales; volver a autenticar |
| 403 | Denegación RBAC/CSRF/origen; revisar rol/sesión/origen, no sortear el control |
| 409 | Solicitud idempotente incompatible o revisión obsoleta; inspeccionar y recargar |
| 413 / 422 | Límite/formato/validación; revisar detalle sanitizado y documento |
| 429 | Esperar `Retry-After` cuando se informa; reintentos IA acotados por presupuesto |
| Timeout/conexión/5xx del proveedor | Reintentos limitados; no hay fallback a simulado |
| Esquema o evidencia inválidos | Falla sin recomendación parcial; conservar original y diagnóstico |
| OCR incompleto | Bloquear publicación, mostrar calidad/errores |
| Lease perdido/cancelación | Impedir publicación tardía; recuperar solo según política del worker |
| Telemetría opcional caída | No debe invalidar un análisis comercial válido |

El SDK OpenAI no añade reintentos ocultos; los controla la aplicación. No insistir manualmente
en bucle ante 429 ni repetir ejecuciones con credenciales reales sin revisar consumo incierto.

## Observabilidad y privacidad

Logs JSON y correlation IDs, sin cuerpos, query strings, prompts, documentos, respuestas
completas ni credenciales. Métricas por intento: proveedor/modelo, latencia, reintento, error,
tokens/costo si se conocen. Langfuse y OTEL son opt-in y están apagados en la demo.
Langfuse recibe solo metadatos permitidos; tracing automático LangSmith desactivado.

El material compartible contiene corpus ficticio, capturas posteriores al login y reportes.
`.demo/`, cookies, archivos env, grabaciones fallidas y WAV intermedios quedan fuera del paquete.
No comprimir indiscriminadamente el directorio de trabajo: incluir solo entregables enumerados.

## Costos: tres modos distintos

| Modo | Qué sucede | Llamadas reales | Tokens y costo IA |
|---|---|---:|---|
| Fixtures | Manifiesto manual versionado | 0 | No aplican |
| Simulado | Ingestión real PDF/TXT + parser local limitado | 0 | Nulos/no aplican |
| OpenAI | Extracción estructurada externa seleccionada explícitamente | Según intentos | Medidos si el proveedor informa uso; estimados con ambas tarifas |

La demo/video son **simulados**, cero llamadas OpenAI. Esto no significa infraestructura
gratuita: Docker, CPU, OCR y almacenamiento consumen recursos locales. No se midió costo de
alojamiento ni facturación externa. El asistente contextual es determinístico, no usa LLM.

Estimación con uso completo y tarifas configuradas:

```text
costo_USD = (tokens_entrada × tarifa_entrada + tokens_salida × tarifa_salida) / 1.000.000
```

Las tarifas son USD por millón y se configuran con `LLM_INPUT_USD_PER_MILLION` y
`LLM_OUTPUT_USD_PER_MILLION`; no se fija un precio comercial que pueda quedar obsoleto.
Falta de uso, tarifa o consumo interrumpido implica **desconocido/nulo**, nunca cero.
La estimación no equivale a factura. Dinero usa Decimal hasta serialización.

Se reserva consumo antes de **cada intento**, incluidos reintentos. Hay límites por ejecución
de llamadas/tokens/costo y concurrencia por proceso; reservas se reconstruyen de métricas al
recuperar checkpoints. No hay cuota monetaria global distribuida ni conciliación de factura.
La demo fija `LLM_MAX_CALLS_PER_ANALYSIS=0` y clave vacía. No puede probar extracción real.

OpenAI/Langfuse reales requieren autorización expresa. El runner de smoke exige
`--allow-external`; OpenAI además presupuesto monetario y ambas tarifas, solo corpus ficticio.
Procedimiento en [M7](M7.md). Esta edición no ejecutó ese smoke.

## Resultados y limitaciones

- Benchmark simulado histórico: **49/63 campos (77,78 %)**; evidencia y detección de faltantes
  100 %, afirmaciones indebidas 0 %. Describe el parser y ese dataset; no mide un LLM real.
- No se midió ahorro empresarial, exactitud de OpenAI, resistencia universal a prompt injection,
  carga concurrente productiva ni RPO/RTO del entorno.
- Comparación USD; tasa EUR/USD ficticia solo en el escenario autorizado. Sin tasas nuevas
  configurables; sin edición/cierre de requisiciones ni adjudicación/comunicaciones automáticas.
- Browser verificado: Chromium. Responsive comprobado; no certificación WCAG exhaustiva.
- Dependencias Python directas fijadas; transitivas/imágenes por etiqueta no garantizan builds bit a bit.
- Compose local no es configuración productiva. HTTPS externo, CI remoto y Langfuse real no certificados.

Resultados actuales separados de históricos en [RELEASE_v0.8.0.md](RELEASE_v0.8.0.md).
