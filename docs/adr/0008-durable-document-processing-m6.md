# ADR 0008: OCR local y procesamiento durable sobre PostgreSQL (M6)

Estado: aceptada. Sustituye la ejecución síncrona por defecto de ADR 0004.

## Decisiones

1. Mantener monolito modular y una base PostgreSQL. `analysis_jobs` funciona como cola durable;
   API y worker son procesos/contenedores distintos con el mismo código y originales compartidos.
   No se justifica Redis/Celery u otro broker para este volumen y una sola unidad transaccional.
2. `POST execute` encola idempotentemente. Estados del trabajo: `pending`, `processing`,
   `completed`, `failed`, `cancelled`; análisis: `queued`, `running`, `pending_human_review`,
   `failed`, `cancelled`. El completado técnico sigue exigiendo revisión humana independiente.
3. Claims con `FOR UPDATE SKIP LOCKED`, token UUID, lease de 120 s y heartbeat cada lease/3.
   Un lease expirado es recuperable con un nuevo token. Cada guard bloquea y lee el token real
   antes de confirmar cambios. Cancelar invalida el token. El heartbeat solo renueva un lease
   todavía vigente; nunca resucita uno expirado. El trabajo anterior puede terminar
   CPU/red ya iniciada, pero pierde permiso de publicar. No se promete cancelación remota.
4. Máximo tres claims por trabajo por defecto, incluyendo recuperaciones y reintentos humanos.
   Interrupciones se recuperan automáticamente al expirar el lease; fallos registrados requieren
   `POST retry`, autorizado a ADMIN/PROCUREMENT con CSRF. Cancelado/completado son terminales.
   El historial guarda claims, errores y autorizaciones. Revocar una sesión no cancela un trabajo.
5. **Checkpoint de aplicación por documento**, JSONB, con páginas/bloques OCR/nativos y candidatos ya recibidos. LangGraph
   vuelve a ejecutar ingestión y validación/reglas determinísticas y reutiliza páginas y candidatos
   persistidos. La publicación de v1, el estado terminal y la finalización del trabajo comparten
   transacción y fencing. PK de versiones + estado terminal impiden publicaciones duplicadas.
   No se utiliza `PostgresSaver`: el estado actual del grafo contiene sesiones/filas ORM, bytes,
   Decimal y modelos. Persistir ese estado arbitrario ampliaría el formato/serialización y
   duplicaría el control transaccional. No corresponde un segundo checkpointer de LangGraph
   mientras no se reformule su estado como contrato JSON puro. El checkpoint SQL cubre el paso
   no determinístico/costoso; PyMuPDF/OCR pueden repetirse si se cae antes del commit de sus páginas.
6. Registro de intención antes de **cada** llamada IA en modo durable; resultado/uso después.
   Un corte entre envío, recepción, métrica y checkpoint puede repetir una llamada externa.
   `started` persistido significa intento en curso o interrumpido: tokens y costo desconocidos;
   `real_calls` cuenta llamadas intentadas, incluyendo las inciertas, no facturación confirmada.
   El límite acumulado cuenta también esas intenciones y todos los intentos anteriores.
   No existe transacción distribuida con OpenAI ni garantía exactly-once remota.
7. Tesseract con idiomas spa+eng, TSV por líneas, mínimo de confianza de sus palabras y cajas
   transformadas de píxeles a puntos PDF. Texto nativo se conserva como tal. Una página con
   menos de 12 caracteres alfanuméricos o exceso de U+FFFD solicita OCR (incluye páginas vacías).
   No se combina silenciosamente texto nativo deficiente con texto reconocido.
8. OCR: 150 DPI, 12 millones de píxeles/página, 20 s/página; parser: 120 s/documento, 768 MiB
   de espacio de direcciones, CPU 120 s y archivo temporal de 16 MiB en Linux. Límites de
   bytes/páginas/caracteres se mantienen; TSV limitado a 8 MiB. Un proceso desechable limita
   también PyMuPDF; el timeout mata el grupo de procesos en Linux. Worker Compose: 1 CPU/1536 MiB.
   En Windows hay timeout del padre, pero no RLIMIT ni garantía equivalente para descendientes;
   Docker Linux es el entorno operativo verificado. No es sandbox completo ni antimalware.
9. Páginas OCR conservan `origin`, `confidence`, `complete` y `quality_warnings`. Fallos OCR
   guardan la página incompleta y bloquean cualquier recomendación. OCR exitoso obliga a
   revisión (`clarification_required`), incluso con confianza alta: confianza no es veracidad.

## Garantías y límites

- Entrega **al menos una vez** dentro del presupuesto de claims, sin garantía de orden/FIFO.
  Lecturas/resultados finales solo disponibles tras publicación; snapshots intermedios no son reportes.
- Un fallo SQL puede impedir persistir consumo recibido; una intención previa permanece incierta.
  Reconciliar facturación remota requiere información del proveedor, no estimaciones inventadas.
- Los originales son inmutables. Reintentar usa la misma solicitud/checkpoint; para corregir un
  documento/candidato inválido se necesita carga y solicitud nuevas o revisión de un resultado final.
- Se preserva el modo síncrono explícito para compatibilidad y regresión; no ofrece recuperación
  durable ni registro previo al envío. Compose utiliza siempre el worker por defecto.
- Pruebas: worker terminado forzosamente en segunda llamada, recuperación de primer candidato,
  intento incierto conservado, un solo v1, fencing, cancelación, límites y presupuesto acumulado.
