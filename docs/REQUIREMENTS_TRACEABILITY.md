# Matriz de trazabilidad · Orinoco · v0.8.0

18 de diciembre de 2026. **Base de trazabilidad:** caso ficticio, reglas y requisitos técnicos
identificables en el repositorio. No hay un pliego original de Orinoco adjunto que permita
certificar exhaustividad contractual literal; el cotejo con ese documento queda pendiente.
Los IDs R01–R20 son referencias editoriales de esta matriz, no identificadores emitidos por Orinoco.

**Estados:** implementado = capacidad existente; verificado actual = ejecutado para esta edición;
verificado histórico = evidencia de auditoría anterior; pendiente = no demostrado externamente.

| ID | Requisito identificable | Implementación / recorrido | Evidencia y cumplimiento |
|---|---|---|---|
| R01 | Registrar necesidad de compra | Requisiciones tipadas; etapa Requisitos | Implementado; captura 02, caso real consultado; alta cubierta por suite UX |
| R02 | Mínimo 1.200 kW COP | Dominio compara potencia, unidad y régimen | Verificado actual: A/C elegibles, B requiere aclaración |
| R03 | No asumir kW/kVA ni COP/PRP | Reglas determinísticas de incertidumbre | Verificado actual: B conserva 1500 kVA PRP; captura 06 |
| R04 | Cargar y conservar cotizaciones | PDF/TXT, original privado, metadatos SHA-256 | Verificado actual: cuatro originales PDF recuperados y hashes comprobados |
| R05 | Extraer campos técnicos/comerciales | Puertos simulado/OpenAI; PyMuPDF y validación | Simulado verificado actual; OpenAI con HTTP controlado histórico, calidad remota pendiente |
| R06 | Evidencia por campo | Documento, página, cita literal y valor respaldado | Implementado; captura de revisión y pruebas históricas de evidencia inválida |
| R07 | Detectar datos faltantes | Campos ausentes nulos y hallazgos | Verificado actual: garantías B/C ausentes, asistente contextual |
| R08 | Detectar duplicados | SHA-256 con identidades separadas | Verificado actual: A2 duplica A y no participa del ranking |
| R09 | Normalizar moneda sin inventar tasa | Decimal, tasa explícita del escenario | Verificado actual: EUR 170000 × 1,10 = USD 187000.00; tasas nuevas configurables pendientes |
| R10 | Comparar precio/plazo y recomendar | Ranking determinístico entre elegibles comparables | Verificado actual: A → C; diferencia C vs A USD 2000.00 |
| R11 | Generar consultas de aclaración | Borradores B/C determinísticos | Verificado actual: todos `draft_not_sent`; sin envío automático |
| R12 | Revisión y corrección humanas | Cita/manual, motivo, reevaluación/versiones | Revisión guardada actual; corrección/concurrencia verificadas históricamente, controles presentes UX |
| R13 | Decisión humana justificada | Revisado previo a aprobación, identidad autenticada | Verificado actual: revisión 1 y aprobación 2; no adjudicación ni orden |
| R14 | Reportes y trazabilidad histórica | PDF/Excel/JSON/TXT de snapshots persistidos | Descargas actuales correctas; parsers de archivos verificados en esta edición |
| R15 | Interfaz comprensible por compra | Seis etapas, siguiente paso, responsabilidades, nombres | Verificado actual: diez capturas reales y video de cuatro minutos; sin estudio con usuarios nuevos |
| R16 | Asistente contextual con fuentes | LangGraph extractivo/determinístico y RBAC M5 | Verificado actual: faltantes, versión y fuentes; cero llamadas conversacionales IA |
| R17 | Acceso, auditoría y seguridad | Sesión, CSRF, RBAC, triggers append-only | Implementado y verificado históricamente; sesión real usada en captura; sin multi-tenant/MFA |
| R18 | Robustez documental y operación | Worker durable, OCR local, fencing/checkpoints, backups | Implementado; suite backend histórica 191 aprobadas; no se repitió suite operativa completa actual |
| R19 | Costos/calidad observables | Reservas por intento, métricas, benchmark ficticio, Langfuse opt-in | Benchmark simulado histórico 49/63; OpenAI/Langfuse reales pendientes; costo desconocido no es cero |
| R20 | Entrega reproducible y documentada | Compose, Alembic, scripts, manuales y presentación | Verificación actual Compose/0005/HTTP, build, UX, PDF/video y enlaces; sin push/despliegue |

## Evidencia para revisión independiente

- [Manifiesto del recorrido real](presentation/capture-verification.json): modo, ranking,
  revisión, hashes, errores de página y cronología de escenas; sin cookies/credenciales.
- [Comparación real](presentation/screenshots/05-comparacion.png),
  [revisión](presentation/screenshots/06-revision.png),
  [asistente](presentation/screenshots/09-asistente.png).
- [Reporte PDF](presentation/Orinoco-reporte.pdf), [Excel](presentation/Orinoco-reporte.xlsx),
  [JSON](presentation/Orinoco-reporte.json), [TXT](presentation/Orinoco-reporte.txt).
- [Acta actual](RELEASE_v0.8.0.md), [auditoría histórica](DELIVERY_AUDIT.md),
  [evolución de alcance](ROADMAP.md) y [arquitectura](ARCHITECTURE.md).

## Condiciones de aceptación que no deben confundirse

1. Lectura PDF real + parser simulado **no acredita extracción OpenAI real**.
2. Ranking/recomendación **no equivale a adjudicación**; aprobación humana tampoco crea una orden.
3. Un dato manual no adquiere evidencia documental por guardarlo.
4. Un porcentaje de benchmark simulado no es exactitud empresarial ni de un LLM remoto.
5. Una prueba histórica no es una ejecución actual; cada acta identifica fecha/entorno.
6. La ventana original de tres horas y el portfolio ampliado M3–M7 están separados en ROADMAP.
