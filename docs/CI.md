# Diagnóstico y operación de GitHub Actions

## Incidente del PR M5–M6 — 18 de diciembre de 2026

Rama inspeccionada: `feat/m6-document-processing-reliability`, commit base `fde0bc2`.
El checkout inicial era M7; las correcciones y verificaciones corresponden a la rama M6.

### Causa y evidencia

El error comunicado `postgres Error unauthorized: authentication required` ocurre durante
la descarga de la imagen, antes de iniciar PostgreSQL. Corresponde al acceso/autenticación
del registro, no a la contraseña SQL ni a Alembic. Sin PostgreSQL, el migrador y la API no
pueden arrancar. Además, `if: !cancelled()` en reversibilidad y Playwright permitía ejecutar
esos pasos después de un fallo previo: esa es la causa confirmada de los errores en cascada.

Se ejecutaron ambas resoluciones de imágenes:

```sh
docker compose config --images
docker compose -f compose.yaml -f compose.verification.yaml config --images
```

Antes del cambio ambas mostraban `postgres:17.5-alpine`: su nombre completo es
`docker.io/library/postgres:17.5-alpine`, la **Docker Official Image** pública de PostgreSQL
en Docker Hub. El override no sustituye PostgreSQL. Ahora el nombre completo está explícito
en el Compose base y aparece así en ambas salidas. Las demás imágenes activas son builds
locales de API, migrador, worker y frontend; MinIO permanece en su perfil opcional.

La descarga local funcionó tanto con la configuración habitual como con un `DOCKER_CONFIG`
separado cuyo `config.json` contenía únicamente `{"auths":{}}`. Digest devuelto por el registro:
`sha256:6567bca8d7bc8c82c5922425a0baee57be8402df92bae5eacad5f01ae9544daa`.
No se cambió la versión PostgreSQL 17.5, Alpine ni la ubicación del volumen.

**Límite de la investigación:** no se reprodujo el rechazo del runner. El cliente `gh` no
está instalado en este host y no se obtuvieron los logs completos de Actions. El mensaje
inicial por sí solo no distingue credenciales inválidas, un proxy/mirror o una incidencia
de acceso del registro desde GitHub. No demuestra que la imagen sea privada o inexistente;
tampoco es suficiente para diagnosticar rate limiting (normalmente HTTP 429). La corrección
local está verificada; la resolución del rechazo remoto requiere una nueva ejecución.

### Cambios de CI

- `DOCKER_CONFIG` efímero en `runner.temp`, sin heredar autenticación/helpers del runner.
- Login opcional en Docker Hub mediante Secrets; sin Secrets se permite descarga anónima.
  Un login configurado que falle detiene el flujo; no hay fallback silencioso.
- Validación y listado de imágenes de ambos Compose; descarga de PostgreSQL en un paso
  independiente para separar fallos de registro de fallos de build o de aplicación.
- PostgreSQL debe pasar `up --wait`, `pg_isready` y una conexión SQL TCP autenticada
  (`SELECT 1`) antes de ejecutar la migración de la demo.
- Compose conserva `service_healthy` → migrador y `service_completed_successfully` → API/worker.
  La API solo puede estar ready después de su propia migración; se comprueba por HTTP antes
  de migrar la base de pruebas. Se conserva la comprobación del esquema con `alembic check`.
- Integración, reversibilidad, instalación de Chromium y E2E requieren éxito previo y servicios
  arrancados. PostgreSQL, readiness de API y HTTP de frontend se comprueban de nuevo antes de E2E.
- Se conservan todos los tests, `pip-audit`, `npm audit` y el job Gitleaks con permisos de lectura.
  La compilación/auditoría frontend sigue siendo independiente del arranque de servicios.
- Estado (`ps -a`) y logs se recogen con `failure()`; parada de servicios/volúmenes y eliminación
  de autenticación efímera con `always()`. No publicar `config.json` ni el Compose interpolado
  completo como diagnóstico: pueden contener credenciales.

## Autenticación opcional mediante GitHub Secrets

Esta imagen pública **no requiere autenticación**. Si la política de acceso de Docker Hub
del entorno requiere login, configurar en **Settings → Secrets and variables → Actions**:

- `DOCKERHUB_USERNAME`: usuario de Docker Hub.
- `DOCKERHUB_TOKEN`: token personal de acceso con permiso de lectura.

Definir ambos o ninguno. El workflow pasa el token por `--password-stdin`, no lo registra y
elimina la configuración al terminar. No añadir tokens a YAML, `.env.example`, comandos
versionados ni artefactos. No se necesitan `packages: write` ni permisos adicionales de GitHub.

Los PR desde forks y los eventos de Dependabot normalmente no reciben estos Secrets:
el workflow conserva la descarga pública anónima para ellos. Si esta descarga está bloqueada
por la política de red del runner, se debe resolver ese acceso y revisar el log del paso
«Descargar PostgreSQL oficial». No cambiar a `pull_request_target` para entregar secretos
a código del PR.

## Verificación local realizada

Proyecto nuevo `procureai-ci-fix`, con `compose.yaml` + `compose.verification.yaml`, puertos
5434/8001/5174 y volúmenes propios; no se reutilizaron las bases de desarrollo.

| Comprobación | Resultado |
|---|---|
| Compose base y combinado: `config --quiet`, `config --images` | Correctos |
| Pull de imagen oficial con y sin credenciales Docker locales | Correcto; acceso anónimo confirmado |
| Arranque PostgreSQL con `--wait`, `pg_isready`, consulta SQL | Correcto; PostgreSQL 17.5 |
| Build y arranque API, worker, frontend y migrador | Correctos; migrador salida 0 |
| HTTP `/health/live` y `/health/ready` | 200; esquema `0005` |
| Base aislada `procureai_test`: `upgrade head`, `alembic check` | Correctos |
| Suite Linux, target Docker `verification` | 165 aprobadas, 2 omitidas, 0 fallidas |
| Reversibilidad en `procureai_ci_migration_test` | Ciclos 0001/0002/0003/0004→0005 correctos |
| `npm ci`, `npm run build`, `npm audit --audit-level=high` | Correctos; 0 vulnerabilidades |
| Playwright Chromium, provisionamiento explícito local | 11 aprobadas, 0 fallidas |
| `pip-audit` | Sin vulnerabilidades conocidas; paquete local fuera de PyPI informado |
| Gitleaks v8.24.3: historial y árbol | Sin hallazgos |
| YAML y condiciones de dependencias/diagnóstico/seguridad | Parseo y aserciones correctos |
| Sintaxis Bash de los 19 pasos `run` | `bash -n` correcto en Linux |
| Limpieza del proyecto aislado | `down --volumes` correcto; servicios de desarrollo conservados |
| `git diff --check` | Correcto |

Las dos omisiones de backend son las pruebas de red MinIO que ya requieren
`S3_TEST_ENDPOINT` explícito; no se modificaron los tests ni sus condiciones. Se ejecutó la
misma suite que configura este job de CI, sin MinIO opcional. El primer intento E2E local
falló en setup por rutas `COMPOSE_FILE` relativas a `frontend`; con rutas absolutas a ambos
archivos y `COMPOSE_PROJECT_NAME=procureai-ci-fix`, las once pruebas pasaron.

## Confirmación remota pendiente

Después de que el responsable publique los cambios, revisar una ejecución nueva del PR:

1. Confirmar las imágenes efectivas y que el pull de Docker Hub termina sin `unauthorized`.
2. Si falla, revisar acceso de red/mirrors y disponibilidad de ambos Secrets para ese evento;
   conservar el log exacto y el código HTTP. La descarga anónima local no prueba acceso remoto.
3. Confirmar PostgreSQL saludable, migrador exitoso y readiness de API antes de integración/E2E.
4. En una ejecución de fallo controlado del arranque, confirmar que los pasos dependientes
   figuran como omitidos, el job termina fallido y se ejecutan diagnóstico, auditorías
   independientes y limpieza. La semántica de Actions no se ejecutó localmente.
5. Confirmar suite, migraciones, Playwright y los tres controles de seguridad en Ubuntu 24.04.

No se realizó commit, push ni merge desde esta investigación.
