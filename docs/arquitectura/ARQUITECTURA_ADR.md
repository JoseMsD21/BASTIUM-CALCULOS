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
`parametros_legales`), sin tocar datos existentes. Reemplaza los scripts `scripts/migrate_*.py` manuales
que existían antes (Sprint 51) — su número sube con cada sprint que toca el esquema (ver README, sección
de instalación), así que no se fija aquí una cifra que quedaría desactualizada.

**Alternativas consideradas:** Alembic (herramienta estándar de migraciones versionadas para SQLAlchemy) —
descartada por requerir que el usuario corra comandos a mano; los scripts `migrate_*.py` individuales se
conservan en `scripts/` por si hace falta auditar o correr uno de forma aislada.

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
mecanismo de diagnóstico es el log local en `logs/` — ver
[Plan de mantenimiento y soporte](../equipo/PLAN_MANTENIMIENTO_SOPORTE.md#métricas-y-monitoreo).

**Alternativas consideradas:** Telemetría de errores tipo Sentry — descartada por el riesgo de que un
reporte de error incluya, sin querer, datos de un expediente real.

**Consecuencias:** No hay visibilidad remota de cómo se usa la app en producción ni de errores no
reportados manualmente por el usuario; el reporte de bugs depende de que el usuario abra un issue (ver
[SECURITY.md](../SECURITY.md)) o escriba directamente.

---

### ADR-006: Validación de forma en la vista, validación de dominio en services

**Contexto:** Los formularios de `app/views/` (`ObligacionFormDialog`, `AbonoFormDialog`, etc.) y las
strategies de `app/services/area_strategy.py` (`LaboralStrategy`, `TributarioStrategy`, etc.) validan datos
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
código y en las pruebas (`tests/liquidation/test_politica_causacion.py`), en vez de una reescritura del motor.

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
(`tests/architecture/test_motor_sin_base_de_datos.py`, en un proceso aparte).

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

### ADR-010: Suite de gestión `bastium/` con módulos licenciables y cálculo solo por `motor.py`

**Contexto:** ADR-009 adoptó el gestor dentro del repositorio. El despacho pidió además clientes con
contacto semanal, conocimiento con NotebookLM, documentos por área y proceso, verificador, vigilancia
con aviso inmediato e IA intercambiable, vendibles por separado o en conjunto. Se recibió una propuesta de
ocho repositorios con microservicios (gRPC, NATS, CRDT, LanceDB, LLMLingua, Playwright con OCR de CAPTCHA).

**Decisión** (Sprint 132): un paquete `bastium/` con ocho módulos (`calculos`, `casos`, `clientes`,
`conocimiento`, `documentos`, `verificador`, `vigilancia`, `agentes`) activados por licencia
(`plataforma/licencias.py`). Capas verificadas por prueba (`tests/bastium/test_arquitectura.py`): el
núcleo no depende de nada; el cálculo entra solo por `bastium/motor.py`, que usa `LiquidationCore` con
`EXACTA_POR_PERIODO` e imputación costas → intereses → capital; cero float. SQLite estándar con FTS5;
interfaz Starlette local; dependencias: cinco paquetes.

**Alternativas consideradas:** la propuesta de ocho repositorios — descartada por costo de operación,
dependencias nativas y fallos concretos en su código (ver `docs/plataforma/ARQUITECTURA_SUITE.md` §6).

**Consecuencias:** cada módulo se prueba y se licencia solo; pasar a servidor (PostgreSQL, varios
usuarios) solo cambia `plataforma/` y los repositorios SQL.

---

### ADR-011: IA multi-proveedor por niveles, con seudonimización y verificador cruzado

**Decisión:** `bastium/agentes` habla con Gemini, Claude y cualquier API compatible con OpenAI (Qwen,
OpenAI, DeepSeek, Ollama local) con la biblioteca estándar, sin SDKs. Cada tarea declara su nivel
mínimo (bajo, medio, alto); el enrutador usa caché por huella, presupuesto diario (agotado: solo
modelos locales), seudonimización antes de la nube y, para revisar un escrito, un proveedor distinto del
que redactó. Lo determinista (faltantes, plazos, cifras, letras, concordancia, mensajes al cliente) nunca
llama a un modelo. Todo dato extraído por IA debe traer evidencia literal del relato o se descarta.

---

### ADR-012: Vigilancia sin extracción masiva: consulta pública con pausa y carpeta sincronizada

**Decisión:** la vigilancia usa la consulta pública de la Rama Judicial una vez por radicado, primero solo
la fecha de la última actuación (cero tokens si no cambió), sin credenciales ni resolución de CAPTCHA, y la
carpeta local sincronizada del expediente virtual (OneDrive/SharePoint) para copiar documentos con su
huella. Toda actuación detectada entra como propuesta; el término definitivo nace solo cuando el abogado
confirma la fecha de notificación (puerta G3). Se calcula un término provisional (notificación por estado
al día hábil siguiente, CGP art. 295) para avisar con la fecha más temprana.
