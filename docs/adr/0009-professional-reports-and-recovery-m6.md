# ADR 0009: Informes versionados y recuperación verificable (M6)

Estado: aceptada.

## Informes

- ReportLab y openpyxl son adaptadores de presentación integrados, sin nuevo motor comercial.
  Leen `analysis_versions`, requisito y decisiones persistidas. Se valida `AnalysisResult`;
  no se llama a IA, OCR ni `evaluate` al exportar. Lock compartido de análisis mantiene una
  vista coherente de versión/decisiones mientras se genera la respuesta.
- PDF en A4 horizontal, encabezados de tabla repetibles, evidencias en fichas legibles y pie
  de página con versión/fecha. Incluye requisición o escenario explícito sin requisición,
  comparación, requisito/fuente, cambios, ausencias, duplicados, motivos y revisión.
- Excel tiene seis hojas diferenciadas, tipos numéricos, formato monetario, filtros y panel
  inmovilizado. Strings se fuerzan a tipo `s`, incluso si empiezan con `=`, `+`, `-`, `@`, tab o CR.
  Controles XML no admitidos se representan como U+FFFD solo en el artefacto. XML normaliza CR a LF.
  Excel limita precisión numérica: columnas textuales exactas de importes conservan el Decimal
  canónico junto a celdas numéricas. JSON sigue usando cadenas decimales exactas.
- Descargas autenticadas bajo RBAC M5; `version`, marca histórica y nombre versionado. Fecha de
  generación es metadato del artefacto, no una nueva evaluación. Estado histórico proviene del
  último evento de esa versión; no hereda aprobaciones de versiones posteriores.

## Backup/restauración

- CLI operativa, sin endpoint web. `pg_dump --format=custom --snapshot` usa el mismo snapshot
  repeatable-read que el inventario SQL. Se copian originales locales/S3 por sus adaptadores,
  verificando tamaño/SHA-256. Fixtures continúan en SQL. Sin borrado/retención concurrente de originales.
- Manifiesto final: versión del formato, fecha, archivos/hashes, identidad/tamaño/hash de originales,
  cantidad y fingerprint de **todas** las tablas. Huellas por fila ordenadas evitan depender del
  orden físico de PostgreSQL y no incluyen secretos en texto claro en el manifiesto.
- `restore` permite solo base NUEVA `*_restore_test`, creada con `CREATE DATABASE TEMPLATE template0`.
  Si existe, falla; nunca hace DROP/clean. El directorio también debe ser nuevo. Primero verifica
  hashes, restaura con `--exit-on-error` y compara todas las tablas, incluyendo usuarios, decisiones,
  evaluaciones y auditoría; después reubica originales a local aislado y vuelve a verificarlos.
  La única transformación posterior del expediente es backend/clave de originales en `documents`.
  Snapshots comerciales históricos permanecen idénticos. Escribe `restore-verification.json`.
- Un fallo deja un destino aislado para inspección, no se limpia automáticamente ni se reutiliza.
  Se preservan cuentas/sesiones: el clon se mantiene aislado y no se expone ni arranca su worker
  automáticamente. La prueba automatizada crea nombres UUID y conserva bases de inspección.

## Límites

SHA-256 verifica integridad/correspondencia, no autenticidad frente a modificación del archivo
y del manifiesto por un administrador. Cifrado, firma externa, almacenamiento remoto de backups,
retención y RPO/RTO requieren política de operación. El dump contiene hashes de credenciales,
sesiones y datos comerciales; protegerlo como la base. No se copia configuración con secretos.
El procedimiento es restauración verificable aislada, no promoción automática a producción.

Para verificar E2E se reutilizan las mismas imágenes con `compose.verification.yaml`, otro
nombre de proyecto y puertos/volúmenes propios. Esto aísla expedientes y contadores persistentes
de desarrollo sin añadir tecnologías. Cada caso local autenticado usa una identidad efímera
propia; mantiene cuotas y RBAC reales en vez de desactivarlos para ejecutar la suite.
