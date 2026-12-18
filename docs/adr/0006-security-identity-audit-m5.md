# ADR 0006: Identidad, autorización y auditoría M5

Estado: aceptada. Una sola organización; no hay aislamiento multi-tenant.

## Decisiones

- Usuarios PostgreSQL con roles ADMIN, PROCUREMENT, REVIEWER y AUDITOR, hash Argon2id
  (64 MiB, tres iteraciones, paralelismo dos, salt aleatorio). Sin cuentas ni claves predeterminadas.
  Bootstrap interactivo con `getpass`, bloqueo asesor transaccional y comprobación de usuarios
  activos. Altas posteriores, cambio de rol, desactivación, contraseña y revocación exigen ADMIN.
- Sesión opaca aleatoria de 256 bits: solo SHA-256 del identificador en SQL, vencimiento absoluto
  configurable (8 h), cookie HttpOnly/SameSite=Strict, Secure obligatorio en producción.
  Cada petición vuelve a validar sesión y usuario. Login rota la cookie y revoca la sesión anterior;
  logout, cambio de rol/contraseña/desactivación y revocación administrativa invalidan sesiones.
- CSRF sincronizador derivado del secreto de sesión, validado mediante comparación constante
  contra su hash persistido. El frontend lo obtiene por login o `/auth/me` y lo guarda en
  sessionStorage. Nunca guarda el identificador de sesión en JavaScript ni lo envía en URLs.
  Login valida Origin cuando existe; CORS usa lista explícita y credenciales.
- Autorización global de toda la API de negocio, incluidas descargas directas, fixtures,
  originales, reportes, snapshots y revisión. Salud pública solo revela estado/esquema.
  OpenAPI público describe contratos, sin documentos ni datos comerciales.
- ADMIN administra usuarios y puede operar todos los módulos. PROCUREMENT crea requisiciones,
  documentos, ejecuciones y fixtures; REVIEWER confirma/corrige y registra decisiones.
  Todos los roles tienen lectura de expedientes, reportes, versiones y evidencias de la organización;
  AUDITOR no escribe negocio. Solo ADMIN/AUDITOR consultan la auditoría de seguridad.
  No hay ACL por propietario ni separación entre departamentos: decisión explícita monorganización.
- Fuerza bruta: contadores PostgreSQL atómicos compartidos entre procesos, ventana 15 min,
  cinco intentos por cuenta y veinte por IP por defecto. Éxito reinicia el contador
  de cuenta; no el de IP. Usuarios inexistentes realizan Argon2 contra hash aleatorio y reciben
  igual respuesta que contraseña errónea/desactivado. Límite por usuario autenticado/minuto.
  No confiar en X-Forwarded-For del cliente. Nginx comparte IP de conexión upstream;
  el límite IP es conservador/compartido en demo, no una defensa distribuida de borde.
- Auditoría: UUID, actor nullable, acción, recurso, UTC, resultado y correlación. Cambios ORM
  generan eventos en su transacción; inserciones SQL de análisis tienen evento explícito.
  La ruta agrega evento de acceso/resultado y los fallos de autorización generan evento explícito.
  No se registran cuerpos, contraseñas, sesiones, motivos de revisión ni documentos.
  Motivos/evidencias permanecen en historial comercial protegido, no en logs operativos.
- `reviews.user_id` nullable: M4 conserva `development_environment` y NULL. Nuevas decisiones API
  obtienen identidad del servidor, nunca del payload. Trigger PostgreSQL impide UPDATE/DELETE/TRUNCATE
  de auditoría, revisiones, versiones y evaluaciones. No existe endpoint de eliminación.
  `infra/runtime-role.sql` define mínimo privilegio sin DDL/ownership; migrador separado en producción.

## Consecuencias y límites

La demo requiere crear cuenta y login; funciona sin IA ni servicios externos. Los E2E pueden
provisionar explícitamente una identidad aleatoria local y la desactivan al terminar;
conservan identidad e historial. No hay fallback a acceso anónimo.

Un propietario SQL/superusuario puede retirar triggers: no es WORM ni auditoría criptográfica
independiente. Compose conserva propietario SQL de desarrollo; producción exige separar
runtime/migrador y verificar permisos. Fallos pueden no quedar persistidos si SQL no está
disponible; una caída entre commit y respuesta puede dejar solo el evento transaccional.
No se garantiza auditoría de caídas exactamente una vez.

No se implementan MFA/SSO, recuperación de contraseña por correo, autogestión de contraseña,
inactividad deslizante, revocación de ejecución ya iniciada, retención automática ni pantalla
administrativa. Administración por API; configuración por operador mediante entorno.
