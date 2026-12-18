# Manual de usuario · ProcureAI v0.8.0

**Compras con evidencia y revisión humana.**
18 de diciembre de 2026 · [Versión PDF](pdf/USER_MANUAL-v0.8.0.pdf).

## 1. Acceso y responsabilidades

Inicie la instancia siguiendo la [guía rápida](EVALUATOR.md). Ingrese con una cuenta
proporcionada por el administrador. Las contraseñas locales de demo se generan por instancia.
No incluya credenciales en capturas ni reportes. **Cerrar sesión** revoca la sesión actual.
Si vence, vuelva a ingresar; el asistente no crea una identidad alternativa.

| Rol | Consultar | Preparar y ejecutar | Corregir y decidir | Administración/auditoría |
|---|---|---|---|---|
| ADMIN | Sí | Sí | Sí | Ambas |
| PROCUREMENT | Sí | Sí | No | No |
| REVIEWER | Sí | No | Sí | No |
| AUDITOR | Sí | No | No | Auditoría |

Todos pertenecen a una sola organización. Los permisos los aplica el backend, aunque un
control no se muestre en pantalla. La administración de cuentas es por API.

## 2. Orientación: una compra, seis etapas

La navegación principal contiene **Inicio**, **Procesos de compra** y **Asistente**.
**Herramientas y archivo** conserva evaluaciones históricas, carga independiente, fixtures
y, para Administración, calidad de IA. Seleccione procesos por nombre y análisis por fecha.
El panel **Siguiente paso** explica la acción y quién debe realizarla.

![Requisitos y navegación por etapas](presentation/screenshots/02-requisitos.png)

Los estados «Disponible» o «Completado» del análisis no significan «Revisado» por una
persona. Se conserva por separado el estado de revisión y la decisión. En móvil, la
comparación se desplaza horizontalmente dentro de la tabla.

## 3. Requisitos

Compras puede desplegar **Crear un proceso de compra** en el listado. Complete título,
descripción, potencia mínima, unidad, régimen y moneda admitida (USD). Use valores
decimales con punto en formularios numéricos. Al guardar, continúe dentro del proceso.
Crear el requisito no inicia un análisis. El requisito se identifica como aporte manual.

El sistema permite creación y consulta, pero no edición/cierre de requisiciones. No
supone equivalencias kW/kVA ni COP/PRP. Si el documento es ambiguo, se requiere aclaración.

## 4. Cotizaciones

Entre en **Cotizaciones**. Consulte los originales del análisis seleccionado o despliegue
**Cargar cotizaciones e iniciar un nuevo análisis**. Seleccione PDF o TXT UTF-8, cargue
los documentos y complete las etiquetas de oferta requeridas por el formulario.
Use etiquetas únicas dentro de cada análisis. El límite es diez documentos por solicitud.

![Originales de las cotizaciones del caso](presentation/screenshots/03-cotizaciones.png)

Límites predeterminados: 5 MiB por archivo, 50 páginas y 60.000 caracteres por documento.
Los PDF cifrados/corruptos y formatos no admitidos se rechazan. El nombre del archivo no
se usa para inventar datos. Se conservan original, hash e identidad, incluso para duplicados.

### Elegir el modo con conocimiento

- **Simulado · Sin IA ni credenciales:** lectura real PDF/TXT y parser reproducible del corpus
  ficticio. Un documento arbitrario puede producir campos ausentes; no es un LLM.
- **OpenAI:** extracción estructurada externa, solo con configuración y selección explícitas.
  Su consumo y calidad reales no se verificaron en esta entrega. No hay fallback silencioso.
- **Fixtures:** herramienta histórica con manifiesto manual y TXT versionados; no carga ni
  extracción LLM. No confundir sus resultados con una extracción documental.

Las compras nuevas no reciben la tasa ficticia EUR/USD del caso Orinoco. Una oferta EUR
puede quedar no comparable porque no hay gestión de tasas nuevas en la interfaz.

## 5. Análisis

En el caso precargado pulse **Iniciar análisis**. En cargas nuevas, siga las acciones de
procesamiento del formulario y consulte luego esta etapa. La API encola; el worker procesa
en segundo plano. La vista consulta estado, intentos, calidad por página y consumo.
Al terminar correctamente, abra **Comparar ofertas**.

![Análisis completado y calidad documental](presentation/screenshots/04-analisis.png)

Compras/Administración pueden cancelar o autorizar reintentos según estado y máximo de
intentos. Una falla no publica recomendaciones parciales. Las páginas sin texto utilizable
usan OCR Tesseract local. OCR incompleto bloquea publicación; cualquier OCR exige revisión.
Conserve el original y el mensaje de error para diagnóstico.

## 6. Comparación

Revise potencia/régimen, precio original y normalizado, diferencias USD, entrega, garantía,
elegibilidad, duplicados y faltantes. El ranking usa precio y luego plazo solo entre
ofertas elegibles, comparables y no duplicadas. No existe ponderación configurable.
Seleccione **Oferta A/B/C/A2** para abrir su evidencia en la revisión.

![Comparación real del caso Orinoco](presentation/screenshots/05-comparacion.png)

En Orinoco: A → C, B requiere aclarar 1500 kVA PRP, A2 duplica A, garantías B/C ausentes.
C = EUR 170000 × 1,10 = USD 187000.00, con tasa ficticia explícita del caso. La recomendación
A no es una adjudicación. El menor precio de B no resuelve su incertidumbre técnica.

## 7. Revisión humana

Ingrese como REVIEWER o ADMIN. En **Revisión humana**:

1. Elija la oferta y página; consulte el original o descárguelo si el visor no lo muestra.
2. Compare el campo con su cita literal y procedencia. «Ausente» no significa cero.
3. Para confirmar, seleccione **Confirmado con evidencia documental** y mantenga valor,
   página y cita exactos. Una cita que no respalda el valor se rechaza.
4. Para un aporte sin respaldo documental, seleccione **Aportado manualmente, sin evidencia**.
   No se presenta como extraído. Valor vacío manual elimina el actual, conservando el anterior.
5. Indique motivo y pulse **Guardar corrección y reevaluar**. Se conserva valor original,
   anterior, nuevo, usuario y fecha; se genera otra versión y vuelve a pendiente de revisión.

![Revisión documental de la oferta B](presentation/screenshots/06-revision.png)

Registre **Revisado** o **Requiere aclaración** con una justificación. Si otro usuario ha
modificado el expediente, recargue la versión actual antes de guardar. Un conflicto 409
protege contra sobrescrituras; copie su motivo local si lo necesita antes de recargar.

## 8. Decisión y reportes

Después de «Revisado», en **Decisión y reportes** registre aprobación o rechazo justificados.
La aprobación requiere recomendación disponible. El estado, actor y motivo quedan en historial.
No se crea orden de compra ni se comunica la decisión a proveedores.

![Decisión humana y formatos descargables](presentation/screenshots/08-decision-reportes.png)

Descargue **PDF, Excel, JSON o TXT**. Las consultas de aclaración pueden descargarse en TXT
o copiarse: permanecen **borradores no enviados**. En **Versiones, historial y auditoría**
seleccione una versión: la histórica se marca obsoleta y es de solo lectura. Las descargas
pertenecen a esa versión; no provocan nuevas llamadas IA ni recalculan resultados.

El PDF y Excel son reportes de la evaluación, distintos de los PDF de estos manuales.
Excel incluye texto exacto complementario para importes y nunca interpreta textos como fórmulas.

## 9. Asistente contextual

Despliegue **Preguntar al asistente sobre este proceso**. El contexto se vincula automáticamente.
Pregunte por faltantes, evidencia, elegibilidad, comparación, decisiones o historial. Puede
elegir un tipo de consulta y una versión. Desde **Asistente**, seleccione proceso y análisis
por nombre/fecha. **Validar identidad** comprueba la sesión existente.

![Respuesta contextual con fuentes y consumo explícito](presentation/screenshots/09-asistente.png)

Contraste respuesta, versión y fuentes. El asistente es extractivo/determinístico con LangGraph,
sin herramientas de escritura ni síntesis libre. No conoce datos ausentes ni identidad nominal
de proveedores no almacenada en el esquema. No usa OpenAI para conversación.

## 10. Problemas frecuentes

| Situación | Acción del usuario |
|---|---|
| Sesión vencida / 401 | Ingresar de nuevo y abrir la compra |
| Acción no permitida / 403 | Solicitar intervención del rol correspondiente; no cambiar credenciales compartidas |
| Revisión cambió / 409 | Recargar versión actual, revisar cambios y volver a justificar |
| Límite de acceso / 429 | Esperar la ventana indicada; no insistir en bucle |
| Documento inválido / 413 o 422 | Revisar límites, formato y mensaje; preparar una copia válida sin alterar el original conservado |
| Proceso fallido | Consultar calidad/error; Compras decide si procede reintento autorizado |
| Falta un dato | Consultar original y preparar aclaración; no completar por suposición |
| PDF no visible | Descargar original y abrirlo localmente |
| No se actualiza estado | Revisar aviso de sincronización y conectividad; volver a consultar |

Más información: [seguridad, costos y límites](SECURITY_AND_COSTS.md),
[operación técnica](TECHNICAL_MANUAL.md) y [verificación de esta edición](RELEASE_v0.8.0.md).
