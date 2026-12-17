# ADR 0003: Fixtures explícitos y frontera de IA

Estado: aceptada.

Decisión: fase 2 usa TXT versionados y un manifiesto tipado de valores con citas. La API
identifica `fixtures`, `human_review_required=true` y uso IA nulo. No hay dependencia de
credenciales, red externa ni SDK LLM. MinIO se prepara en el perfil opcional `storage`
pero no se usa para fingir ingestión. La demo base puede arrancar aunque el registro de
imágenes de almacenamiento esté inaccesible; la verificación de MinIO se informa aparte.

En fase 3 un puerto de extracción estructurada permitirá OpenAI y otros proveedores;
LangGraph orquestará y Langfuse observará. Sus salidas serán datos candidatos validados,
nunca precios convertidos, elegibilidad inferida ni adjudicaciones.

Consecuencias: demo reproducible y honesta, con menor superficie de fallo. La extracción
real, métricas de IA, reportes y borradores de consultas no se declaran implementados.

Evolución: M3 materializa los adaptadores y el workflow según ADR 0004. Las limitaciones
anteriores describen la entrega de fase 2; no son el estado actual del hito M3.
