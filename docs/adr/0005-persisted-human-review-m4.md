# ADR 0005: Requisiciones y revisión humana versionada (M4)

Estado: aceptada.

## Contexto

M3 ya verifica originales, extracción y evaluación determinística. M4 debe permitir revisión
editable sin modificar originales, perder evaluaciones previas o atribuir evidencia documental
a datos aportados por una persona. Autenticación y autorización corresponden a M5.

## Decisión

- Mantener el motor `evaluate`, su ranking por precio/plazo y las interfaces de documentos y
  proveedores. Extender `Sourced` con procedencia: `extracted`, `confirmed` o `manual`.
  Extraído/confirmado exige fuente; manual exige fuente nula. La extracción M3 continúa
  validando candidatos antes de llegar al dominio. Confirmar reutiliza ese mismo validador
  de página, cita literal, valor, contexto y unidad. No se recorta texto original.
- Requisiciones con UUID, título, descripción, requisito técnico tipado, moneda, estado y
  fechas. Reutilizar `Requirement`, `PositiveDecimal`, unidad y régimen. El requisito se
  identifica expresamente como `manual_requirement`, sin fingir documento de proveedor.
  La moneda admitida es USD, única base del motor actual. Sin tasas configurables, otras
  monedas de ofertas quedan no comparables. Las tasas ficticias se limitan al escenario
  de demo explícito; nunca se trasladan implícitamente a una requisición.
- Añadir `analysis_versions` con resultado, reporte y borradores. La versión 1 conserva la
  extracción inicial; cada corrección/confirmación crea una nueva versión mediante el motor.
  `analyses` conserva el resultado actual y su estado de procesamiento M3. La migración 0003
  copia análisis M3 completados a versión 1 sin reextraerlos ni alterar sus snapshots.
- `reviews` registra UUID, revisión, versión de evaluación, motivo, fecha, estado y cambios.
  Cada cambio conserva valor originalmente extraído, anterior y corregido, incluida evidencia
  y procedencia. Actor fijo `development_environment`; no aceptar identidades del cliente.
- Usar revisión optimista obligatoria `expected_revision` y bloqueo SQL `FOR UPDATE`.
  Comprobar la revisión después de adquirir el bloqueo. Snapshot, reporte, borradores,
  estado y registro de revisión se confirman en una transacción. Una revisión obsoleta
  recibe 409; ningún reintento sobrescribe cambios automáticamente.
- Separar estados humanos de los estados de procesamiento. Pendiente, requiere aclaración,
  revisado, recomendación aprobada y rechazada. Todas las decisiones exigen motivo.
  Aprobar exige recomendación existente y estado revisado. Una corrección invalida la
  decisión vigente y vuelve a pendiente, conservando el historial. Las decisiones quedan
  ligadas a una versión y no crean órdenes de compra ni operaciones externas.
- Reportes/borradores actuales resuelven la última versión. Consulta histórica explícita
  con `version`, `is_current` y marca histórica en TXT. Descargas de reportes llevan versión
  en el nombre. La UI histórica es de solo lectura y sondea revisiones nuevas sin reemplazar
  silenciosamente el formulario abierto. Copia/descarga de consultas, sin envío.
- React/TypeScript/Tailwind y componente Button basado en shadcn/ui existente. Sidebar,
  navegación por hash sin dependencia adicional, listados paginados, contadores SQL reales,
  comparador y panel dividido con visor nativo PDF/TXT y descarga alternativa. La UI no
  realiza aritmética monetaria: las diferencias se calculan en backend con Decimal.

## Consecuencias y límites

No hay cambios en reglas comerciales ni nuevo motor genérico. Historial persistente no
equivale a auditoría protegida contra acceso SQL: RBAC/inmutabilidad protegida quedan en M5.
Las requisiciones son creación/consulta, estado inicial abierta; no incluyen edición, cierre,
tasas configurables ni políticas adicionales. La revisión persiste sobre análisis documentales;
la demo histórica de fixtures mantiene su recorrido independiente. No se incorporan OCR,
informes PDF, colas durables, comunicaciones ni despliegues externos.
