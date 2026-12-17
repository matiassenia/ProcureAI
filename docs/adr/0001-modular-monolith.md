# ADR 0001: Monolito modular y dominio puro

Estado: aceptada.

Contexto: equipo y alcance inicial reducidos, con reglas comerciales que deben ser comprobables.

Decisión: un backend, una base PostgreSQL y módulos por responsabilidad. Dominio con
Pydantic y funciones puras; aplicación coordina; infraestructura persiste; FastAPI presenta.
SQLAlchemy síncrono es suficiente para este volumen y simplifica transacciones. Migraciones
explícitas antes del arranque. React se entrega separado vía HTTP.

Consecuencias: despliegue simple y pruebas sin red del dominio. Sin microservicios, buses
ni repositorios genéricos prematuros. Se podrán extraer módulos al existir necesidad medida.
