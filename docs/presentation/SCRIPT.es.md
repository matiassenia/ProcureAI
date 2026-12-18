# Guion narrado · ProcureAI v0.8.0

Voz local: Microsoft Sabina Desktop (es-MX). Caso ficticio, extracción simulada.

## 00:00:00.000 · Una compra, un proceso

ProcureAI organiza la evaluación de ofertas alrededor de un proceso de compra. Este recorrido utiliza el caso ficticio de Orinoco Energy Solutions. Compras prepara las cotizaciones; el evaluador comprueba la evidencia y registra la decisión. La demostración es local y usa extracción simulada, sin llamadas a OpenAI.

## 00:00:22.008 · Requisitos

Abrimos el proceso Orinoco por su nombre. El requisito exige al menos mil doscientos kilovatios en régimen COP. La moneda de comparación es el dólar. El sistema no supone equivalencias entre kilovatios y kilovoltamperios, ni entre COP y PRP. Las seis etapas indican lo disponible y la siguiente acción.

## 00:00:44.010 · Cotizaciones y originales

La compra reúne cuatro cotizaciones: A, B, C y A dos. Los originales PDF están conservados y se pueden descargar. Cada documento tiene identidad y huella digital propias. Los archivos son ficticios, pero su lectura PDF es real. El parser simulado reconoce campos del corpus; no equivale a una extracción mediante un modelo de inteligencia artificial.

## 00:01:06.021 · Análisis durable

Compras es responsable de iniciar el análisis. Esta instancia ya completó el procesamiento. La API encola el trabajo y un worker independiente ejecuta la orquestación LangGraph. El progreso, la calidad documental y los errores quedan disponibles para consulta. La publicación exige validación de evidencia. El análisis no aprueba ni adjudica la compra.

## 00:01:28.026 · Comparación trazable

El ranking comparable es A, seguida de C. A cuesta ciento ochenta y cinco mil dólares y entrega en veintiún días. C equivale a ciento ochenta y siete mil dólares con la tasa ficticia explícita del caso. B requiere aclaración por unidad y régimen. A dos es duplicado de A y se excluye del ranking. B y C no indican garantía.

## 00:01:56.039 · Revisión humana y evidencia

Continuamos con el rol de evaluador en la misma compra. La revisión presenta el original, la página, la cita textual y los valores extraídos. Se distinguen los datos confirmados de los aportes manuales sin evidencia. Toda corrección necesita un motivo, conserva el historial y genera una nueva evaluación. Aquí inspeccionamos la oferta B sin inventar equivalencias.

## 00:02:24.043 · Registrar la revisión

Tras comprobar los originales y los hallazgos, registramos el estado Revisado con una justificación. La acción queda vinculada a la identidad autenticada. Compras no tiene permiso para guardar esta revisión. Revisar el expediente no significa que las ofertas ambiguas hayan pasado a cumplir ni que se hayan enviado consultas a los proveedores.

## 00:02:46.048 · Decisión y reportes

En Decisión y reportes aprobamos la recomendación A con justificación humana, después de registrar Revisado. Esta aprobación no crea una orden de compra. Los reportes PDF, Excel, JSON y texto corresponden a versiones persistidas. Las consultas para aclarar faltantes siguen siendo borradores no enviados. El historial conserva la revisión y la decisión.

## 00:03:14.067 · Asistente contextual

El asistente recibe automáticamente el proceso y el análisis que estamos viendo. Preguntamos qué datos faltan. La respuesta identifica las garantías ausentes y permite consultar fuentes y versión. Es un asistente extractivo y determinístico, de solo lectura: no usa un modelo conversacional, no modifica datos y no aprueba compras.

## 00:03:40.073 · Simulado y OpenAI real

Esta grabación demuestra lectura de PDF con parser simulado y cero llamadas reales. OpenAI es un modo separado que requiere selección explícita, credenciales y presupuesto. No fue ejecutado en esta entrega. La recomendación siempre requiere revisión humana. ProcureAI conserva evidencia, decisiones y reportes para una evaluación de compra trazable.
