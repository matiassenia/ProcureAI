# Convenciones de ProcureAI

- Idioma de documentación y UI: español; identificadores de código: inglés.
- Monolito modular: `backend/app/domain` no importa FastAPI, SQLAlchemy ni SDK de IA.
- Reglas comerciales y dinero: funciones determinísticas, `Decimal`, nunca `float`.
- Ninguna equivalencia implícita entre kW/kVA o COP/PRP. La incertidumbre exige aclaración.
- Un valor extraído debe conservar documento, página y cita textual. No inventar datos ausentes.
- Los fixtures son un modo explícito, no una extracción LLM ni una ingestión de PDF.
- No adjudicar ni enviar comunicaciones automáticamente. Revisión humana obligatoria.
- Esquema SQL mediante Alembic, nunca `create_all` al iniciar la aplicación.
- Cambios de arquitectura importantes requieren ADR en `docs/adr`.
- No credenciales reales; `.env` está ignorado. Servicios locales ligados a loopback.
- Pruebas: `cd backend` y `python -m pytest`; frontend: `npm ci`, `npm run build`.
- Integración PostgreSQL: definir `TEST_DATABASE_URL` a una base de pruebas migrada y ejecutar
  `python -m pytest -m integration`. Nunca apuntar pruebas a datos de producción.
- Validar `docker compose config`, migraciones y salud HTTP antes de afirmar que un servicio funciona.
- Distinguir siempre implementación, verificación y trabajo futuro. No ampliar fases sin documentarlo.

## Evolución

Los módulos de documentos, evaluación y revisión comparten base de datos y código; M6
separa el proceso API del worker documental.
M3 incorpora LangGraph, proveedores LLM, PyMuPDF y S3 por adaptadores; Langfuse es una
exportación opcional de metadatos, desactivada por defecto. No añadir dependencias sin una
integración verificable. No ejecutar código de documentos ni habilitar herramientas del LLM.
- Mantener diferenciados `fixtures`, `simulated` y `openai`; nunca hacer fallback silencioso.
- Evidencia: validar cita, página y valor antes del dominio; texto original sin recortar espacios.
- No registrar prompts, texto documental, respuestas completas ni credenciales en telemetría.
- MinIO es opcional (`storage`); pruebas de red requieren `S3_TEST_ENDPOINT` local explícito.
- Migraciones: `backend/scripts/verify_migrations.py` requiere una base desechable `_migration_test`.

## M6: operación durable y exportaciones

- `execute` encola en PostgreSQL por defecto. Worker: `python -m app.worker`; no ejecutar
  `run_analysis` en la API salvo modo síncrono explícito de compatibilidad/pruebas.
- Toda escritura de un worker exige fencing por token/lease. No publicar resultados/versiones
  después de cancelar o perder el lease. Preservar checkpoints y métricas entre intentos.
- Registrar intención de llamada IA antes del envío; un intento interrumpido tiene consumo
  desconocido. Nunca convertir tokens/costos desconocidos en cero ni prometer exactly-once remoto.
- LangGraph conserva la orquestación; checkpoints JSON de candidatos por documento en PostgreSQL.
  No serializar sesiones ORM, bytes originales ni objetos Python con pickle. Ver ADR 0008.
- OCR exclusivamente Tesseract local, solo páginas sin texto utilizable. Geometría en puntos PDF,
  confianza y procedencia explícitas. OCR incompleto bloquea publicación; todo OCR requiere revisión.
- PDF/OCR en subproceso desechable con límites Linux de memoria/CPU/archivo y timeout del padre.
  Las garantías duras de memoria corresponden al entorno Docker Linux, no al host Windows.
- Exportaciones solo desde versiones persistidas/validadas; conservar RBAC, vigencia e historial.
  Texto Excel siempre de tipo string, nunca fórmulas. Decimal hasta la serialización numérica;
  columnas textuales exactas complementan los límites de precisión del formato Excel.
- Backups: snapshot SQL consistente + originales verificados + manifiesto SHA-256. Restaurar
  únicamente a una base NUEVA `_restore_test` y directorio nuevo; nunca `DROP`, `--clean` o
  restauración sobre desarrollo. La prueba compara todas las tablas antes de reubicar storage.
- Suite Linux completa reproducible: target Docker `verification`; incluye Tesseract y clientes PG.
  Las pruebas operativas crean bases UUID aisladas y las conservan para inspección.

## M7: calidad y asistente

- Benchmark ficticio versionado en `backend/datasets`; el oráculo es manual e independiente del parser.
- Exportar proveedor, modelo solicitado/resuelto, hash de dataset, prompt, configuración y modo real/simulado.
- No comparar como equivalentes un benchmark simulado y uno real. Tokens y costos desconocidos son nulos.
- Reservar consumo antes de cada intento real, incluidos reintentos; no descontar errores de uso desconocido.
- El asistente es extractivo/determinístico con LangGraph: no hay agente con SQL ni herramientas de escritura.
- Cada consulta y recuperación de fuente M7 exige principal del backend, RBAC y ámbito del recurso.
- M7 reutiliza exclusivamente la sesión M5, CSRF y los roles ADMIN/PROCUREMENT/REVIEWER/AUDITOR.
- No provisionar credenciales paralelas M7. El ámbito es la organización única de M5.
- Reservas IA persistidas antes del envío, reconstruidas desde métricas al recuperar checkpoints.
- Tracing automático LangSmith desactivado también en conversación. Langfuse solo recibe metadatos permitidos.
- No ejecutar smoke OpenAI/Langfuse real sin autorización expresa. El runner exige `--allow-external`;
  OpenAI exige presupuesto monetario y ambas tarifas. Usar exclusivamente el corpus ficticio.
