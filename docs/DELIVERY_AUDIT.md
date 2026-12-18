# Auditoría final de entrega · ProcureAI v0.7.0

Fecha: **18 de diciembre de 2026**. Alcance: limpieza acotada, presentación,
reproducibilidad y evaluación del ejercicio de **Orinoco Energy Solutions**.

## Resultado

La aplicación es demostrable localmente con el caso original, controles de acceso y
revisión humana. La demostración limpia se mantiene separada de las bases de pruebas y
de las instancias anteriores. No se modificaron reglas comerciales ni el esquema SQL.

| Comprobación ejecutada | Resultado |
|---|---|
| Backend completo en Docker Linux, PostgreSQL, Tesseract y MinIO real | **191 aprobadas, 0 fallidas, 0 omitidas** |
| Regresión Playwright/Chromium sobre proyecto nuevo | **12 aprobadas, 0 fallidas** |
| Recorrido de evaluador con cuatro roles, desde caso limpio | **1 aprobada** |
| `npm ci`, `npm run build`, build Docker frontend/backend | Correctos |
| TypeScript con `--noUnusedLocals --noUnusedParameters` | Correcto |
| Alembic `upgrade head`, `check`, `current` | Sin diferencias; **0005 (head)** |
| Ciclos de migración 0001/0002/0003/0004 ↔ 0005 | Conservación histórica y reversibilidad aprobadas |
| `npm audit --audit-level=low` | **0 vulnerabilidades conocidas** |
| `pip-audit` sobre imagen backend de verificación | Sin vulnerabilidades conocidas; paquete local `procureai` no publicado en PyPI |
| `pip check` | Dependencias compatibles |
| Gitleaks 8.24.3, historial Git (8 commits) | Sin secretos detectados |
| Gitleaks, árbol de entrega excluyendo únicamente los secretos locales de `.demo/` y artefactos ignorados habituales | Sin secretos detectados |
| Compose base/demo/override online (solo validación) y shell POSIX `sh -n` | Correctos |
| HTTP demo desde Windows | **200**, cabeceras CSP, nosniff, SameOrigin y Referrer-Policy presentes |
| Readiness API / revisión SQL | **200**, esquema 0005 |
| Benchmark ficticio simulado | **49/63 campos (77,78 %)**, evidencia 100 %, cero llamadas IA |

Las pruebas incluyen autenticación, sesiones, RBAC, CSRF, evidencia y originales,
normalización con Decimal, duplicados, correcciones/versionado, concurrencia, cancelación,
leases del worker, OCR y backup/restauración en bases nuevas. Los fallos y reintentos
documentales se ejercitan solo en los entornos de pruebas.

## Limpieza y ajustes aplicados

- **Presentación:** tipografía de sistema disponible sin descarga externa, suavizado,
  cifras tabulares y contención de paneles/tablas en pantallas estrechas. Capturas de
  escritorio y móvil revisadas; dashboard comprobado a 390 px sin desbordamiento horizontal.
- **Textos y navegación:** se simplificaron rótulos internos («persistidas», identificador
  técnico del escenario, texto de arquitectura en barra lateral). La evidencia, UUID,
  versiones, procedencia y distinción simulado/real siguen accesibles. El listado tiene
  un título diferente del encabezado de página.
- **Permisos en UI:** los roles de lectura ya no ven el formulario de alta de requisiciones
  ni su botón de carga. El backend sigue siendo la autoridad de permisos.
- **Demostración:** scripts PowerShell/POSIX aceptan proyecto y puerto, generan secretos
  propios y separan cuentas por `.demo/<proyecto>/`. El layout anterior se reconoce para
  conservar la instancia `procureai-demo`. No se ejecuta automáticamente el análisis.
- **Reproducibilidad Docker:** rutas de documentos y calidad apuntan a `/data`, escribible
  por `appuser`; el benchmark CLI ya no intenta escribir en el directorio `/app` protegido.
  Frontend compilado con heap de Node limitado a 2048 MB.
- **Código muerto:** revisión F401/F841; retiradas cinco importaciones sin uso en rutas de
  revisión, análisis, jobs y exportaciones. TypeScript sin variables/parámetros no usados.
  No se identificaron dependencias directas cuya eliminación fuera justificable: se
  conservan adaptadores opcionales S3/OpenAI/telemetría y dependencias de compilación/E2E.
- **Documentación:** README distingue desarrollo de demo; guía del evaluador actualizada
  y resultados centralizados aquí. Los informes por hito y ADR se conservan como historial,
  con enlace al estado vigente. No se eliminan evidencias históricas.
- **Artefactos:** no hay temporales, entornos virtuales, `node_modules`, builds ni secretos
  entre los archivos de entrega enumerados por Git. Permanecen ignorados en el host.
  `docs/demo-artifacts/` contiene exclusivamente muestras ficticias intencionales.

## Demo limpia preparada

| Elemento | Valor |
|---|---|
| URL | **http://127.0.0.1:5181/** |
| Proyecto | `procureai-entrega` |
| Base | `procureai_demo`, en PostgreSQL exclusivo del proyecto |
| Credenciales locales | `.demo/procureai-entrega/credentials.json` |
| Configuración privada | `.demo/procureai-entrega/demo.env` |
| Estado SQL comprobado antes y después de reiniciar | **4 usuarios, 1 requisición, 4 documentos, 1 análisis** |
| Estado del análisis | `queued`, `pending_review`, **revisión 0** |

El caso exige al menos 1.200 kW COP. Resultado esperado: **A → C**; C equivale a
USD 187.000 con tasa ficticia explícita EUR/USD 1,10; B requiere aclarar kVA/PRP;
A2 duplica A; B/C no indican garantía. Los borradores permanecen sin enviar.

```powershell
.\scripts\start-demo.ps1 -Project procureai-entrega -Port 5181
```

POSIX: `sh scripts/start-demo.sh procureai-entrega 5181`. Repetir conserva cuentas,
originales y decisiones. Solo el frontend publica un puerto loopback; API, worker y
PostgreSQL están en red interna. OpenAI sin clave ni presupuesto; telemetría apagada.
Recorrido completo y roles: [EVALUATOR.md](EVALUATOR.md).

La instancia previa `procureai-demo` permanece en 5180 con su historial. Los proyectos
de desarrollo y M7 preexistentes se conservaron. No se ejecutaron borrados de bases,
volúmenes, cuentas históricas ni limpieza global Docker.
Al terminar se detuvieron únicamente los contenedores de pruebas creados en esta sesión
(`procureai-final-e2e`, `procureai-final-regression`, `procureai-regresion-final` y MinIO de
pruebas), preservando contenedores y volúmenes para inspección. La demo limpia sigue activa.

## Reproducción de verificaciones

### Regresión de interfaz

Crear **un nombre nuevo por corrida**; no ejecutar las pruebas en `procureai-entrega`.
Ejemplo PowerShell desde la raíz (puerto 5184 libre):

```powershell
.\scripts\start-demo.ps1 -Project procureai-mi-regresion -Port 5184
$env:E2E_BASE_URL='http://127.0.0.1:5184'
$env:E2E_PROVISION_LOCAL='true'
$env:COMPOSE_PROJECT_NAME='procureai-mi-regresion'
$env:COMPOSE_FILE="$PWD\compose.demo.yaml"
$env:COMPOSE_ENV_FILES="$PWD\.demo\procureai-mi-regresion\demo.env"
$env:DEMO_PORT='5184'
# Desde frontend/:
npm ci
npx playwright install chromium
npm run test:e2e
```

La cuenta efímera por prueba se desactiva al terminar, conservando auditoría. Las variables
anteriores corresponden a esa terminal de pruebas; cerrar esa terminal al finalizar.

### Recorrido de entrega

En **otro proyecto nuevo**, configurar desde `frontend/`:

```powershell
$env:E2E_BASE_URL='http://127.0.0.1:PUERTO_DEL_PROYECTO'
$env:DEMO_CREDENTIALS='../.demo/NOMBRE_DEL_PROYECTO/credentials.json'
$env:DELIVERY_OUTPUT='../.local/delivery-artifacts'
npx playwright test --config playwright.delivery.config.ts
```

La prueba exige cuatro documentos y análisis sin iniciar, verifica permisos y CSRF,
ranking, hashes, borradores, revisión, PDF/Excel y asistente. El manifiesto se escribe
solo después de todas las aserciones. La corrida de esta auditoría usó
`procureai-final-e2e`/5182; sus muestras se encuentran en `docs/demo-artifacts/`.
Son evidencia de la corrida de las 14:06 UTC; el último ajuste visual posterior distingue
el título del listado. La regresión final completa usó `procureai-regresion-final`/5184.

### Backend, migraciones y seguridad

Imagen: `docker build --target verification -t procureai-final-verification backend`.
La suite final ejecutó `python -m pytest` con `TEST_DATABASE_URL` apuntando a
`procureai_final_test`, creada expresamente en el PostgreSQL de pruebas, y
`S3_TEST_ENDPOINT=http://127.0.0.1:9000`, compartiendo la red de un MinIO local exclusivo.
El secreto SQL se inyectó mediante `--env-file`, nunca se imprimió ni se versionó.

`backend/scripts/verify_migrations.py` usó `procureai_final_migration_test`;
no se revirtieron migraciones de la demo. Las bases UUID de operación/restauración se
conservan en ese PostgreSQL de pruebas. Para otras corridas, seguir las restricciones y
comandos de [README](../README.md#pruebas) y [BACKUP_RESTORE](BACKUP_RESTORE.md).

Análisis ejecutados: `npm audit --audit-level=low`, `python -m pip_audit`,
`python -m pip check`, `ruff check app scripts --select F401,F841`,
`npx tsc --noEmit --noUnusedLocals --noUnusedParameters`, `git diff --check`.
Ruff/pip-audit se instalaron solo en contenedores desechables de comprobación.
Después de retirar las importaciones sin uso se repitió el análisis estático y la carga
de los módulos afectados; ambos aprobaron. Se reconstruyó y comprobó la salud de la demo.

Gitleaks se ejecutó sobre historial y árbol completo con `--redact`. El árbol **local**
detectó contraseñas de demostración generadas en `.demo/`, como corresponde. Una segunda
pasada montó esa carpeta vacía mediante `--tmpfs /repo/.demo`: el resto del árbol no
presentó hallazgos. No se añadieron excepciones al detector. `.demo/` debe permanecer
local; entregar mediante Git, no comprimiendo indiscriminadamente la carpeta de trabajo.

## Incidencias resueltas durante la auditoría

1. La regresión esperaba un texto anterior sobre requisito manual; se actualizó al texto
   vigente, manteniendo la comprobación de que una requisición nueva no hereda tasas.
2. La simplificación del título duplicó «Evaluaciones» en h1/h2; se corrigió el h2 a
   «Listado de evaluaciones». La regresión completa posterior aprobó.
3. Repetir regresión inmediatamente sobre la misma instancia agotó el límite de login por
   IP y produjo **429**. Se preservó ese estado y se usó otro proyecto para la corrida final.
   No se limpiaron contadores ni se relajaron límites de seguridad.
4. El benchmark CLI falló por permisos en `.local/quality` dentro de `/app`. Las rutas
   Docker ahora apuntan a `/data/quality`; el benchmark volvió a ejecutarse correctamente.

## Pendientes y límites de entrega

- La demo utiliza **parser simulado**, no demuestra calidad de extracción de un LLM real.
  OpenAI/Langfuse externos siguen sin ejecutar y requieren autorización expresa y presupuesto.
- Verificación de navegador realizada con Chromium; otros navegadores y lectores de pantalla
  no se certificaron. Hay capturas y navegación responsive, no una auditoría WCAG exhaustiva.
- Dependencias Python directas fijadas; transitivas e imágenes base por etiqueta pueden
  variar en futuros builds. Frontend sí usa lockfile y `npm ci`. Para reproducibilidad
  bit a bit harían falta un lock Python completo y digests de imágenes.
- El override online preexistente no se desplegó; HTTPS externo y CI remoto no se certifican
  en esta auditoría. No se hizo push ni despliegue externo.
- La demo limpia deja de estarlo después de que un evaluador ejecute/cambie el caso. Para
  otra evaluación inicial usar otro proyecto/puerto; nunca restaurar destruyendo el anterior.
- Los cambios permanecen en el árbol de trabajo, incluidos aportes anteriores a esta sesión;
  falta la revisión humana y el commit de entrega cuando el responsable lo autorice.

Las limitaciones funcionales existentes (moneda USD, sin tasas nuevas configurables,
organización única y sin adjudicación/envío automático) siguen documentadas en README.
