# Guía del evaluador · ProcureAI v0.8.0

**Una compra, seis etapas, una decisión humana trazable.**
Edición de presentación: 18 de diciembre de 2026 · Caso ficticio Orinoco Energy Solutions.

## 1. Qué evaluar en cinco minutos

ProcureAI ayuda a Compras a transformar cotizaciones heterogéneas en una comparación
respaldada por documentos. Separa extracción, reglas comerciales y decisión humana.
El recorrido se inicia por el nombre del **proceso de compra**, sin copiar UUID.

1. Abra **Inicio → Recorrer el caso Orinoco paso a paso**.
2. Recorra **Requisitos → Cotizaciones → Análisis → Comparación**.
3. Como evaluador, compruebe **Revisión humana → Decisión y reportes**.
4. Despliegue **Preguntar al asistente sobre este proceso** y consulte los faltantes.

Puede comenzar por el [video narrado de cuatro minutos](https://github.com/matiassenia/ProcureAI/releases/download/v0.8.0/ProcureAI-v0.8.0-Orinoco.mp4)
o por esta [guía en PDF](pdf/EVALUATOR-v0.8.0.pdf).

![Proceso de compra Orinoco: requisitos y etapas](presentation/screenshots/02-requisitos.png)

## 2. Inicio rápido local

Requiere Docker Desktop/Engine con contenedores Linux, Compose v2 y el puerto 5180 libre.
Desde la raíz del repositorio:

```powershell
.\scripts\start-demo.ps1
```

Linux/macOS: `sh scripts/start-demo.sh`. Abra **http://127.0.0.1:5180/**.
El primer build necesita red para dependencias. El script valida Compose, aplica Alembic,
prepara originales y cuentas, espera la salud y comprueba HTTP.

Las contraseñas generadas están exclusivamente en
`.demo/procureai-demo/credentials.json`. Consúltelas localmente; no comparta ese archivo.
La aplicación solicita usuario y contraseña. Nunca hay credenciales públicas fijas.

| Cuenta | Responsabilidad |
|---|---|
| `demo.procurement` | Preparar requisitos, cotizaciones y análisis |
| `demo.reviewer` | Revisar evidencia y registrar decisiones justificadas |
| `demo.auditor` | Consultar resultados, reportes y auditoría |
| `demo.admin` | Administración; reservar al operador |

Para una evaluación nueva, cree un proyecto y puerto diferentes. La instancia
`procureai-entrega` en 5181 es la entrega limpia preexistente: no utilizarla para pruebas
ni grabación. El material de esta edición procede de **procureai-video en 5182**,
que ya tiene el análisis y la decisión de demostración registrados.

## 3. Recorrido y resultados esperados

### Requisitos y cotizaciones

Se exige un generador de **al menos 1.200 kW COP**. Hay cuatro PDF ficticios A/B/C/A2,
con originales descargables. La potencia, unidad y régimen se comparan sin conversiones
implícitas. La moneda del motor es USD.

### Análisis

Compras pulsa **Iniciar análisis** cuando el caso está preparado. La API encola y el worker
procesa; si ya está completado, consulte el resultado. Abra calidad/progreso para inspeccionar
procedencia y errores. Un resultado disponible aún necesita revisión humana.

**Modo de esta demostración: simulado, sin LLM.** PyMuPDF sí lee los PDF reales; un parser
de líneas reconoce el corpus. No hubo llamadas OpenAI ni Langfuse. Fixtures es otro modo,
basado en un manifiesto manual, y no constituye ingestión documental.

### Comparación

| Oferta | Técnica | USD normalizados | Entrega | Hallazgo |
|---|---|---:|---:|---|
| A | Cumple: 1.200 kW COP | 185000.00 | 21 días | Garantía 12 meses |
| B | Aclarar: 1.500 kVA PRP | 160000.00 | 14 días | Garantía ausente |
| C | Cumple: 1.250 kW COP | 187000.00 | 35 días | Garantía ausente |
| A2 | Cumple; duplicado de A | 185000.00 | 21 días | Excluido del ranking |

Ranking **A → C**. C cotiza EUR 170000 y usa la tasa **ficticia explícita** 1 EUR = 1,10 USD
de `scenario.txt`, únicamente para este caso precargado. Las compras nuevas no heredan la tasa.
La garantía ausente genera un hallazgo; el requisito obligatorio de este caso es la potencia.

![Comparador real con ranking, faltantes y duplicados](presentation/screenshots/05-comparacion.png)

### Revisión humana, decisión y reportes

Cierre sesión e ingrese como `demo.reviewer`. Abra la misma compra y **Revisión humana**.
Seleccione una oferta, contraste original, página y cita. Una corrección exige motivo y
distingue confirmación documental de aporte manual sin evidencia; genera otra evaluación.

Registre **Revisado** con justificación. En **Decisión y reportes** podrá aprobar o rechazar
la recomendación; aprobar exige revisión previa. Una aprobación **no crea una orden de compra**.
Los PDF/Excel/JSON/TXT y los borradores pertenecen a la versión consultada. Los borradores
permanecen **no enviados**. El desplegable de versiones/historial conserva la trazabilidad.

### Asistente contextual

Pregunte «¿Qué datos faltan en las ofertas?». Verifique garantías B/C, fuentes y versión.
Es extractivo/determinístico, de solo lectura, con LangGraph; no es un chat generativo.
Usa la misma sesión y permisos. No consume tokens conversacionales ni escribe decisiones.

## 4. Qué está comprobado y qué está pendiente

Esta edición comprobó el recorrido con backend real y Chromium en `procureai-video`,
ranking, cuatro hashes, decisiones, cuatro formatos de reporte y cero llamadas IA.
Build frontend correcto; suite UX final: **19 aprobadas, 0 omitidas** (15 aisladas y cuatro
roles con backend real). La corrida inicial sin modo live omitió esos cuatro casos.
La auditoría anterior registró **191 pruebas backend y 12 E2E aprobadas**: es evidencia
histórica, no una nueva ejecución de toda esa suite en esta edición.

OpenAI y Langfuse externos **no ejecutados**. Organización única, comparación USD,
sin tasas nuevas configurables ni edición/cierre de requisiciones. No hay adjudicación
ni envío automático. No se certifica preparación para producción.

## 5. Diagnóstico y lectura adicional

Repetir el script conserva datos y cuentas. No borre volúmenes ni `.demo/` para reiniciar.
Desde la raíz, para la demo estándar:

```sh
docker compose --env-file .demo/procureai-demo/demo.env -p procureai-demo -f compose.demo.yaml ps -a
docker compose --env-file .demo/procureai-demo/demo.env -p procureai-demo -f compose.demo.yaml logs --tail 100 api worker
docker compose --env-file .demo/procureai-demo/demo.env -p procureai-demo -f compose.demo.yaml stop
```

Consulte [manual de usuario](USER_MANUAL.md), [manual técnico](TECHNICAL_MANUAL.md),
[seguridad y costos](SECURITY_AND_COSTS.md), [trazabilidad](REQUIREMENTS_TRACEABILITY.md)
y [acta de verificación v0.8.0](RELEASE_v0.8.0.md).
