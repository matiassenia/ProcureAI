# ADR 0002: Evidencia, dinero y elegibilidad determinísticos

Estado: aceptada.

Decisión: Decimal para importes y tasas; fuentes por campo; hash SHA-256 para duplicados
exactos; evaluación versionada con snapshot e historial persistente. Elegibilidad técnica
separada de comparabilidad económica. No inferir COP/PRP ni kW/kVA. Garantías ausentes
son hallazgos explícitos. La recomendación siempre requiere revisión humana.

Consecuencias: B no es comparable técnicamente aunque tenga precio menor; A2 mantiene
identidad y evidencia pero no entra en el ranking. No se detectan aún duplicados semánticos.
Los snapshots no sustituyen una auditoría protegida de modificaciones y decisiones humanas.
