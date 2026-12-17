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

Los módulos de documentos, evaluación y revisión comparten proceso y base de datos.
M3 incorpora LangGraph, proveedores LLM, PyMuPDF y S3 por adaptadores; Langfuse es una
exportación opcional de metadatos, desactivada por defecto. No añadir dependencias sin una
integración verificable. No ejecutar código de documentos ni habilitar herramientas del LLM.
- Mantener diferenciados `fixtures`, `simulated` y `openai`; nunca hacer fallback silencioso.
- Evidencia: validar cita, página y valor antes del dominio; texto original sin recortar espacios.
- No registrar prompts, texto documental, respuestas completas ni credenciales en telemetría.
- MinIO es opcional (`storage`); pruebas de red requieren `S3_TEST_ENDPOINT` local explícito.
- Migraciones: `backend/scripts/verify_migrations.py` requiere una base desechable `_migration_test`.
