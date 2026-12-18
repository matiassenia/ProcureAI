# UX centrada en el proceso de compra

## Implementación

La requisición es la entrada a la compra. La navegación principal se reduce a **Inicio**,
**Procesos de compra** y **Asistente**. Herramientas y archivo conserva las evaluaciones
anteriores, historial, reportes, carga independiente y fixtures. Calidad de IA se muestra
en esa área solo para Administración; los permisos siguen siendo los del backend.

Cada proceso presenta seis etapas:

| Etapa | Información y acción |
|---|---|
| Requisitos | Descripción, potencia, unidad, régimen y moneda; continuar a cotizaciones |
| Cotizaciones | Originales vinculados, incluso antes de ejecutar; Compras puede cargar un nuevo análisis |
| Análisis | Preparado, en cola, procesando, completado, error o cancelado; iniciar, consultar, cancelar o reintentar según estado y permiso |
| Comparación | Ranking, elegibilidad, faltantes, duplicados y diferencias; abrir evidencia de la oferta elegida |
| Revisión humana | Original, página, cita y correcciones versionadas; registrar revisión o aclaración con motivo |
| Decisión y reportes | Decisión justificada, descargas versionadas y borradores no enviados |

Los estados proceden de las API de requisiciones, análisis y ejecución. «Disponible» indica
que existe una comparación, no que una persona ya la haya revisado. La revisión y decisión
se muestran desde su estado persistido. Una aprobación no crea una orden de compra.
El proceso vuelve a consultar estado y ejecución cada cinco segundos; una falla de
sincronización se informa. Los controles de concurrencia de la revisión se conservan.

La extracción **simulada** o **real/OpenAI** sigue visible. UUID, consumo, infraestructura,
calidad documental y auditoría se encuentran en apartados específicos/desplegables.
Fixtures conserva su modo separado. No hay fallback entre modos.

Compras prepara y ejecuta; Evaluador/Administración revisa y decide; Auditoría consulta.
Los pasos explican la intervención necesaria de otro rol. La verificación del asistente
usa exclusivamente la sesión autenticada existente y sus controles de autorización/CSRF.
No crea otra identidad ni inicia sesión automáticamente.

El asistente dentro del proceso recibe su requisición y análisis; desde la navegación
permite seleccionarlos por nombre y fecha. Los selectores consultan todas las páginas,
incluidos análisis históricos sin requisición. La lista principal mantiene búsqueda y
paginación, y el archivo conserva el filtro por estado de revisión.

## Recorrido de menos de un minuto

1. **Inicio** explica quién prepara, quién revisa y cómo se llega a una decisión.
2. Abrir una compra por nombre en **Procesos de compra**.
3. Leer **Siguiente paso** y el responsable. Las seis etapas indican lo disponible y lo pendiente.
4. Abrir esa etapa; comparación, evidencia, revisión y reportes pertenecen a la misma compra.

El caso Orinoco tiene una entrada específica y comprobaciones para el evaluador; véase
[EVALUATOR.md](EVALUATOR.md). No se modifican ni regeneran sus documentos o resultados.
El objetivo de comprensión en un minuto guía el diseño; no equivale a una medición con
usuarios nuevos. Esa validación de usabilidad queda pendiente.

## Verificación reproducible

Desde `frontend/`:

```powershell
npm ci
npm run build
npm run test:ux
```

`playwright.ux.config.ts` inicia Vite en loopback, puerto 5190. Las pruebas de interfaz
usan respuestas HTTP ficticias aisladas: revisión y decisión no escriben en ninguna base.
Cubren los cuatro roles, las seis etapas, selección contextual, CSRF enviado, sesión
ausente, creación de requisitos, error/cancelación/procesamiento, aclaraciones, modos
real/simulado y preservación de los controles del archivo.

Para probar el backend real de la demo, primero servir el frontend actualizado en el
origen autorizado de esa instancia. No usar un proxy de otro origen ni relajar CORS/CSRF:

```powershell
$env:UX_LIVE='true'
$env:UX_LIVE_URL='http://127.0.0.1:5181'
$env:DEMO_CREDENTIALS='../.demo/procureai-entrega/credentials.json'
npm run test:ux
```

Las cuatro pruebas reales inician y cierran sesión normalmente; solo consultan datos de
compra. Verifican originales, etapas, ausencia de escrituras comerciales y que el análisis
permanece idéntico antes/después. No ejecutan el caso ni guardan decisiones. Las sesiones
y la auditoría de acceso siguen el comportamiento normal de autenticación.

Las capturas se generan en `frontend/test-results/`, con sufijos `desktop.png`,
`mobile.png` y `comparacion-<ancho>.png`. Se comprueba ausencia de desbordamiento
horizontal de la página a 320, 390, 768, 1024 y 1440 px;
las tablas comparativas mantienen desplazamiento interno. Las capturas se inspeccionan
visualmente; no son una comparación automática de píxeles. El modo real se prueba con
respuestas aisladas; no se hacen llamadas OpenAI/Langfuse.

### Resultado de esta mejora

- `npm ci`: correcto, sin vulnerabilidades reportadas.
- Build TypeScript/Vite local y build Docker del frontend: correctos.
- `UX_LIVE=true npm run test:ux`: **19 pruebas aprobadas** en Chromium: 15 con
  respuestas aisladas y 4 con autenticación/backend reales, sin escrituras comerciales.
- Chromium: recorrido y capturas de escritorio y móvil; cuatro roles.
- Demo local `procureai-entrega`: frontend actualizado en `http://127.0.0.1:5181/`.
- Compose válido; Alembic `0005 (head)`; readiness de API y HTTP del frontend correctos.
- La suite histórica que ejecuta análisis y guarda correcciones reales se adapta a las
  nuevas etiquetas, pero no se ejecuta contra la demo existente para preservar el caso.
  Su ejecución completa requiere el entorno aislado indicado en la guía de entrega.

No se cambian esquema, API, reglas de evaluación, credenciales ni datos de negocio.
