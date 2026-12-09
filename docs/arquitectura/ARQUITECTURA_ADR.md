# Registro de Decisiones de Arquitectura (ADR) — BASTIUM

> Este documento recoge el **por qué** de las decisiones de arquitectura ya tomadas y vigentes en el
> código. Para el **qué hace cada motor**, ver [docs/arquitectura/specifications/](specifications/); para el detalle de
> implementación sprint a sprint, ver [Pendientes.md](../plan/Pendientes.md). Formato por decisión: Contexto →
> Decisión → Alternativas consideradas → Consecuencias.

Cada decisión nueva y relevante para la arquitectura (no un detalle de UI o un bugfix puntual) debe
agregarse aquí como un ADR nuevo — ver la referencia en [CONTRIBUTING.md](../../CONTRIBUTING.md).

---

### ADR-001: Aplicación de escritorio offline (PySide6), no web ni SaaS

**Contexto:** BASTIUM procesa datos jurídicos sensibles (expedientes, montos de deuda, datos personales de
las partes) para uso interno de un despacho, no para un público masivo.

**Decisión:** Desktop nativo con PySide6 (Qt), base de datos local SQLite, sin backend remoto ni cuenta de
usuario en la nube.

**Alternativas consideradas:** Aplicación web (requeriría hosting, autenticación multiusuario y manejo de
datos jurídicos sensibles en un servidor remoto — riesgo y costo no justificados para un despacho pequeño
que trabaja con un caso a la vez).

**Consecuencias:** Instalación simple (`pip install` + `python main.py`, o el `.bat` de un clic), datos
nunca salen de la máquina del usuario, pero sin colaboración multiusuario ni acceso remoto — ver
[ADR-005](#adr-005-sin-telemetría-ni-analítica-remota).

---

### ADR-002: SQLite + SQLAlchemy con migraciones idempotentes automáticas, no Alembic

**Contexto:** El esquema de la base de datos cambia con frecuencia (un campo nuevo por sprint, en
promedio), y los usuarios finales no son desarrolladores — no se les puede pedir correr comandos de
migración.

**Decisión:** `main.py` corre `aplicar_migraciones_pendientes()` en cada arranque: compara el esquema real
contra el modelo actual y agrega solo lo que falte (columnas, índices, siembra de
`parametros_legales`), sin tocar datos existentes. Reemplaza el paso manual de correr cada migración
(`migrate_*.py`) que existía antes (Sprint 51) — su número sube con cada sprint que toca el esquema, así que no se
fija aquí una cifra que quedaría desactualizada.

**Alternativas consideradas:** Alembic (herramienta estándar de migraciones versionadas para SQLAlchemy) —
descartada por requerir que el usuario corra comandos a mano; las migraciones `migrate_*.py` individuales viven en
`database/migraciones/` (desde el 2026-12-08; antes en `scripts/`) y se pueden auditar o correr una de forma aislada.

**Consecuencias:** Actualizar BASTIUM es tan simple como `git pull` + `pip install` + abrir la app.
Contrapartida: la lógica de "qué migrar" vive en código propio (`database/database.py`), no en un
framework externo — cualquier cambio de esquema nuevo debe ser explícitamente idempotente.

---

### ADR-003: AuditLog.resultado_json append-only

**Contexto:** Una liquidación jurídica ejecutada debe poder reconstruirse exactamente después, incluso si
las reglas de cálculo cambian en un sprint futuro (nuevas tasas, campos nuevos como `rate_source`).

**Decisión:** Cada liquidación ejecutada queda registrada en `AuditLog.resultado_json` y esa fila **nunca
se reescribe**. Si falta un campo introducido después (ej. `rate_source`, agregado tras el Sprint 9), la
reconstrucción usa un valor por defecto explícito (`"N/A"`) en vez de fallar o de editar el histórico.

**Alternativas consideradas:** Backfill de campos nuevos sobre filas históricas — descartada explícitamente
(ver README, "Nota sobre auditorías históricas") por romper la garantía de append-only, que es lo que hace
el historial confiable ante una auditoría o un proceso judicial real.

**Consecuencias:** El historial de auditoría es confiable como prueba, pero el código de reconstrucción
debe tolerar campos ausentes de auditorías antiguas indefinidamente.

---

### ADR-004: Parámetros legales versionados en base de datos, no hardcodeados

**Contexto:** Tasas, topes de usura, plazos de prescripción y series históricas (SMLMV, IPC, IBC/Usura,
UVT) cambian por ley cada cierto tiempo, y antes solo un desarrollador podía actualizarlos.

**Decisión:** Todos esos valores viven en la tabla `parametros_legales`, editables desde ⚙ Configuraciones
→ Parámetros por cualquier abogado, con fecha de vigencia y trazabilidad de quién agregó cada valor. Los
valores de fábrica nunca se editan ni se borran, solo se agregan valores nuevos.

**Alternativas consideradas:** Constantes en código (`app/core/`) — es el patrón que existía antes de que
este sistema se generalizara; se mantiene solo para el valor de emergencia (`CIVIL_ANNUAL_RATE`) como
*fallback* silencioso si la tabla de parámetros no tiene una tasa vigente (Sprint 61).

**Consecuencias:** Ningún cambio de tasa legal requiere una nueva versión de la aplicación, pero el motor
de cálculo debe resolver siempre "cuál era el valor vigente en la fecha del evento", no "cuál es el valor
actual" — ver `docs/arquitectura/specifications/02_motor_financiero.md`.

---

### ADR-005: Sin telemetría ni analítica remota

**Contexto:** Los datos que procesa BASTIUM son jurídicos y potencialmente sensibles (montos de deuda,
datos de las partes de un proceso).

**Decisión:** La aplicación no envía datos de uso, errores ni analítica a ningún servicio externo. El único
mecanismo de diagnóstico es el registro local `%LOCALAPPDATA%\BASTIUM\bastium.log` (lo escribe `BASTIUM.pyw`, el acceso directo) — ver
[Plan de mantenimiento y soporte](../equipo/PLAN_MANTENIMIENTO_SOPORTE.md#métricas-y-monitoreo).

**Alternativas consideradas:** Telemetría de errores tipo Sentry — descartada por el riesgo de que un
reporte de error incluya, sin querer, datos de un expediente real.

**Consecuencias:** No hay visibilidad remota de cómo se usa la app en producción ni de errores no
reportados manualmente por el usuario; el reporte de bugs depende de que el usuario abra un issue (ver
[SECURITY.md](../SECURITY.md)) o escriba directamente.

---

### ADR-006: Validación de forma en la vista, validación de dominio en services

**Contexto:** Los formularios de `app/views/` (`ObligacionFormDialog`, `AbonoFormDialog`, etc.) y las
strategies de `app/services/area_strategy/` (`LaboralStrategy`, `TributarioStrategy`, etc.) validan datos
en dos momentos distintos de la vida de una obligación: al capturarla en el formulario, y al liquidarla.
Sin una regla explícita, cada sprint nuevo corre el riesgo de duplicar la misma validación en ambas capas
(o de agregarla solo en una, dejando la otra sin cubrir según la vía de entrada de los datos).

**Decisión:** Una validación de **forma** (campo obligatorio, número mayor que cero, fecha posterior a
otra fecha, formato numérico válido) vive en la vista, en el método `guardar()` de cada
`FormDialogBase` (`app/views/form_utils.py`, Sprint 114) — son datos que un formulario nunca debería dejar
pasar hacia la base de datos, y el usuario necesita el error inmediatamente, junto al campo que lo causó.
Una validación de **dominio o de cálculo** (reglas del área de derecho, topes legales, combinaciones de
campos que solo tienen sentido a la luz de una fórmula de liquidación) vive en `app/services/` —
`AreaStrategy.liquidar()` y los validadores que invoca (ej. `_validar_obligacion_laboral`) — porque esa
lógica debe aplicar sin importar si la obligación se creó desde el formulario, se editó después, o llegó
por otra vía (ej. una migración de datos), y porque suele depender de más de un campo o de la fecha de
corte de la liquidación, no solo del valor tecleado en un campo individual.

**Alternativas consideradas:** Validar todo en la vista (más simple de escribir, pero deja sin cubrir
cualquier obligación que no pase por el formulario) — descartada porque `liquidar()` es la última línea de
defensa real contra datos inconsistentes, y varias reglas de dominio (ej. los topes del Art. 867-1, la
exclusión mutua entre indexación IPC y mora) no tienen sentido como validación de un solo campo aislado.

**Consecuencias:** Un `ValueError` de dominio que sube desde `AreaStrategy.liquidar()` puede llegar hasta
la UI de liquidación sin el contexto de "qué campo del formulario lo causó" (el formulario ya se cerró);
a cambio, la regla de negocio se aplica una sola vez, de forma consistente, sin importar la vía de entrada
de los datos.

---

### ADR-007: Política decimal en todos los hilos y política de causación explícita

**Contexto:** El módulo `decimal` de Python guarda su contexto por hilo. `config/decimal_config.py` solo fijaba
`ROUND_HALF_UP` en el hilo que lo importaba; cualquier hilo nuevo (`QThread`, pools) usaba `ROUND_HALF_EVEN` en
operaciones sin redondeo explícito. Además, el motor redondea el interés de cada día a centavos antes de
sumarlo, lo que impide reproducir la liquidación exactamente a mano (auditoría del paquete de noviembre,
Sprint 118).

**Decisión:** (1) La política (precisión 28, `ROUND_HALF_UP`) se aplica también a `decimal.DefaultContext`,
plantilla de todo hilo nuevo, y existe un `CONTEXTO_FORENSE` (precisión 50) para usar con `localcontext()`.
(2) La forma de causar el interés es un parámetro explícito (`PoliticaCausacion`) del motor. El predeterminado
es `LEGADA_DIARIA_REDONDEADA` (comportamiento histórico); `EXACTA_POR_PERIODO` existe pero no se activa en
ninguna pantalla hasta que el despacho confirme el criterio de redondeo
(`Preguntas-Para-Abogado-Abiertas.md`, Sprint 118, pregunta 3).

**Alternativas consideradas:** Cambiar directamente a la causación exacta — descartada: altera todas las
liquidaciones sin confirmación jurídica. Dejar la política global sin tocar — descartada: el resultado de una
misma operación dependía del hilo en que corriera.

**Consecuencias:** Ninguna cifra cambia hoy. El cambio futuro de política es un solo parámetro, visible en el
código y en las pruebas (`tests/engine/liquidation/test_politica_causacion.py`), en vez de una reescritura del motor.

**Actualización (Sprint 131, bloque B, PR #99):** el despacho confirmó el 27/11/2026 el redondeo una vez por tramo
(Sprint 118 P3). Desde entonces el predeterminado es `EXACTA_POR_PERIODO`; `LEGADA_DIARIA_REDONDEADA` queda solo para
reproducir documentos viejos.


---

### ADR-008: El motor de cálculo se importa sin base de datos, sin `holidays` y sin Qt

**Contexto:** El parche de plataforma del 17-nov (API `bastium_api` y gestor de casos) usa el motor de
liquidación desde programas sin interfaz y sin la base de datos del escritorio. Desde el Sprint 104,
`app/engine/liquidation/engine.py` importaba la causación tramo a tramo de Suma Única al inicio del archivo, y con
ella `historical_index` (SQLAlchemy + `database`) y `calendar` (`holidays`): importar el motor cargaba toda la capa
de datos aunque el cálculo no la usara ([revisión de plataforma](../historico/REVISION_PLATAFORMA_2026-11-17.md), §3.1).

**Decisión:** El motor (`app.engine.liquidation.engine`, `politica`, `result`) no importa en tiempo de ejecución
nada de la base de datos, de `holidays` ni de Qt. Las dependencias que sí necesitan datos (como
`CausacionTramoATramo`, que consulta el IPC) las crea quien llama (`area_strategy`) y se inyectan; en el motor se
importan solo para el verificador de tipos (`TYPE_CHECKING`). Una prueba de arquitectura lo exige
(`tests/proyecto/test_motor_sin_base_de_datos.py`, en un proceso aparte).

**Alternativas consideradas:** Import perezoso dentro de la función — descartada: el motor no necesita la clase
en ejecución, basta con la inyección. Mover `historical_index` a un proveedor abstracto de IPC — queda para la
fase 2 si la API lo necesita.

**Consecuencias:** Ninguna cifra cambia (Sprint 130, suite completa igual). Es la fase 1 del plan de plataforma
(tarjeta #64): habilita una API headless sin arrastrar la aplicación de escritorio, si el equipo la adopta (#7).

---

### ADR-009: API FastAPI y gestor de casos dentro del repositorio (monolito modular)

**Contexto:** el parche de plataforma del 17-nov trajo una API (`bastium_api`) y un gestor de casos (`bastium/`). La
duda era si adoptarlos y si el gestor iba en este repositorio (Python) o como sistema externo (Laravel/Vue + n8n)
([revisión de plataforma](../historico/REVISION_PLATAFORMA_2026-11-17.md)).

**Decisión** (despacho, 27/11/2026; Preguntas Respondidas, Sprints 123 y 124): (1) **FastAPI** es la frontera entre el
motor y el gestor, con esquemas Pydantic versionados (`/v1/...`); el motor sigue funcionando sin API como biblioteca
local (ADR-008). (2) El **gestor de casos va dentro de este repositorio**, como monolito modular: cada módulo (casos,
plazos, liquidación, documentos) con su carpeta, su contrato y sus pruebas; SQLite, y PostgreSQL solo si hay escritura
concurrente de varios usuarios. (3) El SHA-256 de una liquidación se llama **"huella de verificación"**, no "sello" ni
"firma".

**Alternativas consideradas:** gestor externo en Laravel/Vue + n8n — descartada por ahora (más servicios de terceros y
dos bases de código). Servicios de terceros en general — solo si aparece uno "eficiente, potente y gratuito" que
respete la independencia de terceros.

**Consecuencias:** la integración sigue por fases (Sprint 123 / 131, bloque P), sin aplicar el parche tal cual
(R13). El gestor exige desde el diseño: cifrado en reposo, roles (administrador, abogado responsable, auxiliar,
consulta), bitácora inmodificable, respaldos diarios cifrados con prueba de restauración trimestral y Ley 1581 de 2012.

---

### ADR-010: El gestor de casos vive en `app/gestor/` y entra por fases, sin salidas hacia afuera

**Contexto:** el despacho entregó una suite completa (`bastium/`: casos, clientes, conocimiento, documentos,
verificador, vigilancia, interfaz web e IA multi-proveedor; PR #93, unas 17.000 líneas). La revisión del
01/12/2026 pidió partirla en PR pequeños, sin datos que salgan hacia IA, correo o Telegram mientras no estén el
cifrado y los roles (Sprint 131, bloque P), y con el CI y las dependencias en un PR aparte.

**Decisión** (José, 08/12/2026):
1. El gestor vive en **`app/gestor/<módulo>/`**, con pruebas espejo en `tests/gestor/`, no en un paquete
   `bastium/` en la raíz.
2. **Una sola pieza por función:** lo que la aplicación ya tiene (números y montos en letras, formato de cifras,
   calendario judicial) se usa desde `app.core` y `app.engine`; lo que la suite traiga de más se suma a esa pieza
   en su propio PR, con pruebas que comparen ambos resultados.
3. **Por fases:** (1) núcleo y plataforma (base propia SQLite, bitácora encadenada, usuarios y roles, licencias,
   respaldos, eventos con bandeja de salida transaccional); (2) puente al motor, casos, clientes, conocimiento y
   extracción, con la IA solo en modo local; (3) documentos y verificador; (4) vigilancia con el envío hacia
   afuera apagado; (5) interfaz web, con sus dependencias y el cambio del CI en su propio PR; (6) proveedores de IA
   externos, solo cuando estén el cifrado y los roles.
4. Mientras tanto, **ninguna salida hacia afuera**: `tests/gestor/test_arquitectura.py` falla si el gestor importa
   un módulo de red (`socket`, `http`, `urllib`, `smtplib`, `imaplib`…), y la configuración no trae secciones de
   IA, correo ni buzón.

**Alternativas consideradas:** integrar la suite tal cual en un solo PR — descartada (revisión del 01/12/2026);
mantenerla como paquete `bastium/` aparte en la raíz — descartada para tener una sola aplicación y un solo espejo
de pruebas.

**Consecuencias:** la base del gestor es su propio archivo SQLite (`bastium_gestor.db`) en la carpeta de datos
del despacho (`%LOCALAPPDATA%\Bastium`), separado de `bastium.db`. Sus respaldos van cifrados desde el bloque P
(ver «Respaldos cifrados» más abajo). Hasta que el gestor tenga
punto de entrada, sus módulos figuran como `app.gestor.*` en la lista de pendientes de conectar
(`tests/proyecto/test_codigo_alcanzable.py`, tarjeta #64).

**Calendario (fase 2, 08/12/2026):** el gestor usa el calendario de `app/engine/temporal/` a través de una capa
delgada (`app/gestor/nucleo/calendario.py`); el de la suite no se trae. En 2024–2028 los dos coinciden en los perfiles
judicial ordinario, administrativo, mercantil y hábeas corpus (la única diferencia era Chiquinquirá, que el despacho
ya confirmó). En tutela no coinciden: la app cuenta días corridos y la suite días hábiles sin vacancia, cada una con
una parte de la respuesta P6 del Sprint 118. Hasta que el despacho responda (Preguntas abiertas, Sprint 132), el
gestor no calcula plazos de tutela.

**Vigilancia (fase 4, 08/12/2026):** la única conexión a internet del gestor es la consulta pública por expediente
que autorizó el despacho (Sprint 123, P6): el radicado a la API pública de la Rama Judicial y una petición GET a la
página pública del juzgado, con pausa entre consultas y sin credenciales. Solo tres archivos pueden usar la red
(`vigilancia/http.py`, `rama_judicial.py` y `enlace_web.py`; `tests/gestor/test_arquitectura.py`), y sus pruebas
comprueban qué envían. El buzón judicial por IMAP (credenciales del correo del abogado, que el despacho pidió evitar)
no se integra, y los avisos quedan solo en la bandeja interna: correo y Telegram esperan el bloque P.

**Interfaz web (fase 5, 08/12/2026):** `app/gestor/web/` (Starlette y Jinja2) solo escucha en 127.0.0.1, revisa el
encabezado Host, abre con una llave de sesión nueva en cada arranque (cookie HttpOnly y SameSite=Strict), exige
ficha CSRF en cada formulario y no carga nada de internet (CSP propia; las fuentes salen de `app/assets/fonts`).
Decisión de José: **solo en modo demostración** hasta el bloque P. `python -m app.gestor demo` crea una carpeta
con datos ficticios y la marca con `.demostracion`; cualquier otra orden del lanzador (`app/gestor/__main__.py`)
se niega si `--datos` no apunta a una carpeta así marcada, de modo que el gestor no toca la carpeta real del
despacho. No se traen lanzadores propios (`Bastium.bat`, `bastium.sh`): la aplicación conserva uno solo.

**Respaldos cifrados (bloque P, 09/12/2026; despacho, Sprint 123 P8):** copia diaria automática de la base, los
documentos y `bastium.toml`, en un `.zip` con manifiesto de huellas que se cifra con AES-GCM de 256 bits
(`cryptography`; detecta cualquier alteración) y deja su huella SHA-256 en la tabla `respaldos` y en la bitácora.
El `.zip` sin cifrar solo existe un momento dentro de la carpeta de datos. La llave es al azar y se guarda con DPAPI
de la cuenta de Windows (`plataforma/llaves.py`); al configurarla se muestra **una sola vez** una clave de
recuperación para imprimir, con la que se restaura en otro equipo (decisión de José: no una contraseña que se pueda
olvidar). La copia fuera del equipo va a una segunda carpeta que elige el despacho (USB, disco externo o carpeta
sincronizada): como va cifrada, el gestor no se conecta a nada. La prueba trimestral restaura en una carpeta
temporal, revisa huellas e integridad de la base y deja constancia en `registros/pruebas_restauracion.md`.
Restaurar nunca escribe sobre los datos en uso. Se descartó SQLCipher para cifrar la base: no tiene ruedas para
Python 3.15. Mac y Linux (Llavero) quedan para cuando haga falta, con la misma interfaz.

**Contraseñas e inicio de sesión (bloque P-b, 09/12/2026):** cada usuario del gestor puede tener contraseña; se
guarda solo una huella scrypt con sal (`plataforma/contrasenas.py`, biblioteca estándar, parámetros dentro de la
huella para poder subirlos). Mientras nadie tenga contraseña el gestor funciona como antes (trabaja el administrador
principal); cuando el administrador pone la suya, el acceso queda activo y cada persona entra por `/ingresar`. La
sesión de usuario (`web/acceso.py`) es una ficha al azar en una cookie HttpOnly y SameSite=Strict que vive en
memoria: vence tras 8 horas sin uso, al salir, al cerrar Bastium o si el usuario queda inactivo. Va DEBAJO de la llave
de arranque y DENTRO de «una petición a la vez», así que `ctx.usuario_id` es el usuario conectado mientras se atiende
su petición y la bitácora queda a su nombre. 5 intentos fallidos bloquean al usuario 15 minutos; el mensaje de error
no dice si falló el usuario o la contraseña. El administrador entrega contraseñas temporales (una sola vez en
pantalla; obligan a cambiarla al entrar) y, si olvida la suya, `python -m app.gestor clave-temporal` la restablece
desde el equipo. Con el acceso activo solo un administrador gestiona usuarios; los demás permisos por rol esperan la
respuesta del despacho (Preguntas abiertas, bloque P).

