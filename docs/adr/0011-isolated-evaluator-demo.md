# ADR 0011 · Entrega aislada para evaluación v0.7.0

## Decisión

Usar `compose.demo.yaml` standalone, proyecto `procureai-demo`, red interna, PostgreSQL
sin puerto y almacenamiento local en volúmenes exclusivos. No heredar `.env`, puertos,
contraseñas ni servicios de `compose.yaml`. Scripts nativos generan secreto SQL y el seed
genera cuatro contraseñas Argon2id; no hay contraseña de aplicación predeterminada.

Para la publicación local, solo el frontend se conecta además a una red bridge `ingress`
del mismo proyecto. Una conexión exclusivamente a `internal: true` dejó la publicación
sin materializar en Docker Desktop (PortBindings presente, NetworkSettings.Ports vacío),
incluso tras recrear el frontend. La red adicional permite publicar `127.0.0.1:5180:80`;
API, worker y PostgreSQL permanecen exclusivamente en la red interna. El override online
restablece las redes del frontend a `[private]`: en ese modo solo Caddy tiene red externa.

El seed solo acepta `DEMO_DELIVERY_ENABLED=true` y base `procureai_demo`, exige base
inicial vacía y conserva el caso y usuarios al reiniciar. Prepara documentos PDF y una
solicitud sin ejecutar; el evaluador inicia el worker desde la UI. El caso tiene UUID fijo
y aplica la tasa ficticia de `scenario.txt` solo con opt-in; las requisiciones ordinarias
siguen sin tasas implícitas. No requiere modificación de esquema ni migración adicional.

Para acceso online, un override específico activa producción, cookies Secure, CORS HTTPS,
TLS y autenticación adicional en Caddy. Solo el proxy publica puertos. El backend no tiene
salida de red externa; credenciales de IA vacías, presupuesto cero y telemetría apagada.

## Consecuencias y límites

No amplía reglas comerciales ni permite adjudicación/envío. Una organización ficticia
compartida: los cambios de un evaluador son visibles a los demás. ADMIN queda en poder del
operador; entregar PROCUREMENT/REVIEWER/AUDITOR según tarea. Para una nueva evaluación limpia
se usa otro proyecto y otro secreto; los scripts aceptan proyecto y puerto y guardan las
credenciales en `.demo/<proyecto>/`. Conservan el secreto del layout anterior al reiniciar
`procureai-demo`. No se destruyen datos existentes. HTTPS online requiere
dominio, DNS, servidor y autorización. Las garantías de recursos PDF corresponden a Linux.
