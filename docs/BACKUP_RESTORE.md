# Backup y restauración aislada

La CLI `python -m app.backup` se incluye en la imagen API/worker con clientes PostgreSQL 17.
Usa las variables habituales de SQL y storage; no acepta contraseñas en argumentos propios.
`pg_dump`/`pg_restore` reciben la contraseña mediante `PGPASSWORD`, no en argv.

## Preparación

- PostgreSQL migrado a `0005`, originales accesibles y espacio libre para dump + originales.
- Cliente pg_dump de la misma versión mayor del servidor o compatible más nuevo.
- Crear un directorio local de backups con permisos de escritura para UID del contenedor (1000).
  No ubicarlo bajo Git. `.gitignore` excluye `backups/`.
- El backup puede convivir con nuevas cargas/decisiones: snapshot SQL consistente, originales
  inmutables. No ejecutar procesos externos que borren originales durante la copia.

PowerShell desde la raíz (la creación de `backups` se realiza una sola vez):

```powershell
Test-Path -LiteralPath '.'
New-Item -ItemType Directory -Path 'backups' # omitir si ya existe
docker compose run --rm --no-deps -v "${PWD}/backups:/backups" api python -m app.backup backup /backups/snapshot-m6
docker compose run --rm --no-deps -v "${PWD}/backups:/backups" api python -m app.backup verify /backups/snapshot-m6
```

`snapshot-m6` debe ser nuevo. El resultado exitoso indica estado `verified` y cantidad de
documentos. Artefactos: `database.dump`, `originals/*.bin`, `manifest.json`. Un backup sin
manifiesto o con hashes diferentes se considera incompleto; no se promueve automáticamente.
Para S3, la misma CLI usa el backend registrado en cada documento; no copia un bucket ajeno.

## Restaurar a un destino nuevo

Elegir un nombre único terminado en `_restore_test`. Este ejemplo usa exclusivamente la
contraseña ficticia local de Compose; para otros entornos configurar la variable de forma privada.
La cuenta necesita crear bases y restaurar esquema/triggers; el rol runtime no tiene esa facultad.

```powershell
$env:RESTORE_DATABASE_URL='postgresql+psycopg://procureai:local-demo-password@postgres:5432/procureai_m6_drill_restore_test?connect_timeout=5'
docker compose run --rm --no-deps -e RESTORE_DATABASE_URL -v "${PWD}/backups:/backups" api python -m app.backup restore /backups/snapshot-m6 --storage /backups/restored-m6
Remove-Item Env:RESTORE_DATABASE_URL
```

La herramienta:

1. Verifica manifiesto, hashes y tamaños antes de crear el destino.
2. Crea la base; si ya existe, falla sin tocarla. También rechaza directorios existentes.
3. Restaura sin `--clean` y con errores fatales.
4. Compara cantidades/fingerprints de todas las tablas antes de cualquier transformación.
5. Comprueba correspondencia 1:1 de originales y documentos subidos.
6. Reubica todos los originales a local aislado, cambia solo backend/clave y verifica bytes/hash.
7. Escribe `restore-verification.json` con tablas verificadas y cantidad documental.

No sobrescribe desarrollo. Un intento fallido conserva su base nueva para diagnóstico;
el próximo intento utiliza otro nombre y otro directorio. No hay limpieza destructiva automática.

## Inspección HTTP del clon

Opcional, con API aislada en otro puerto y **sin worker del clon**:

```powershell
docker compose run --rm --no-deps -p '127.0.0.1:8010:8000' -e 'DATABASE_URL=postgresql+psycopg://procureai:local-demo-password@postgres:5432/procureai_m6_drill_restore_test?connect_timeout=5' -e 'LOCAL_STORAGE_PATH=/backups/restored-m6' -v "${PWD}/backups:/backups" api
```

Comprobar `/health/ready` en `127.0.0.1:8010` (0005). Con una cuenta de pruebas restaurada,
consultar evaluación/versiones/reviews/auditoría y originales. Mantener aislamiento de red:
se restauran también usuarios/sesiones; no conectar el clon a proveedores IA reales.
Los metadatos de snapshots históricos conservan el storage original por trazabilidad;
las descargas resuelven `documents` reubicado y verifican el mismo hash.

## Prueba automatizada reproducible

```powershell
docker build --target verification -t procureai-verification backend
docker run --rm --network procureai_default -e 'TEST_DATABASE_URL=postgresql+psycopg://procureai:local-demo-password@postgres:5432/procureai_test?connect_timeout=5' procureai-verification python -m pytest tests/test_m6_operations.py
```

Crea bases UUID separadas, siembra usuario, evaluación fixtures, análisis PDF, versión, decisión
y auditoría. Compara todas las tablas restauradas y detecta alteración de un original.
Incluye worker terminado forzosamente, recuperación y publicación única. Conserva solo las bases
nuevas de la prueba para inspección; el contenedor elimina sus archivos temporales al salir.
No elimina bases, volúmenes ni registros existentes de desarrollo.

## Operación pendiente

Definir frecuencia y retención según RPO/RTO; copiar fuera del equipo y cifrar usando mecanismos
del entorno autorizado. El manifiesto no es una firma: requiere custodia externa si se necesita
autenticidad contra un administrador. Esta entrega prueba recuperación, no una estrategia de
alta disponibilidad ni una promoción productiva automatizada.
