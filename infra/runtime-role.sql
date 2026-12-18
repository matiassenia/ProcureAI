-- Ejecutar con psql como propietario de la base MIGRADA. Nombre fijo, sin contraseña predeterminada.
-- Luego: \password procureai_runtime (prompt interactivo), configurar DATABASE_URL de la API.
-- Alembic continúa con la identidad propietaria, nunca la API de producción.
CREATE ROLE procureai_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
GRANT USAGE ON SCHEMA public TO procureai_runtime;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO procureai_runtime;
GRANT INSERT ON users, sessions, rate_buckets, audit_events, documents, evaluations,
    evaluation_documents, analyses, analysis_documents, requisitions, analysis_versions, reviews, analysis_jobs TO procureai_runtime;
GRANT UPDATE ON users, sessions, rate_buckets, documents, analyses, analysis_documents, requisitions, analysis_jobs TO procureai_runtime;
-- No DELETE/TRUNCATE ni UPDATE de historial, sin ownership ni permisos DDL.
