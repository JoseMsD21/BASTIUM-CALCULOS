# Flujo de trabajo de BASTIUM

> Cómo se organiza el trabajo del equipo: estados, tablero, asignación, revisión y bloqueos. Es la referencia única
> del proceso; [CONTRIBUTING.md](../../CONTRIBUTING.md) explica los comandos de git y
> [Pendientes.md](../plan/Pendientes.md) guarda la historia técnica de cada sprint.

## Para qué sirve cada cosa

| Herramienta | Responde | Quién la mira |
|---|---|---|
| [Tablero Kanban](https://github.com/users/JoseMsD21/projects/1) | **Qué se hace ahora, quién lo hace y en qué va** | Todo el equipo, a diario |
| [`Pendientes.md`](../plan/Pendientes.md) | **Qué se hizo, por qué, qué decidió el despacho y qué falta** de cada sprint | Quien va a trabajar un sprint o necesita su historia |
| [Preguntas al abogado](../despacho/Preguntas-Para-Abogado-Abiertas.md) | **Qué dudas jurídicas esperan respuesta** y por qué | Quien bloquea una tarea por una duda legal; el despacho |

Las dos primeras están **siempre sincronizadas**: cada tarjeta enlaza su sprint, cada sprint cita su tarjeta y el
estado es el mismo en los dos lados.

## Los 5 estados (y qué pasa al terminar)

Son los mismos en el tablero (columna) y en `Pendientes.md` (al final del título del sprint):

| Tablero | `Pendientes.md` | Significa | Quién la mueve aquí |
|---|---|---|---|
| Backlog | 📥 Backlog | Hay que hacerlo, pero todavía no es su turno | Quien la crea |
| Listo | 📋 Listo | Priorizado y claro: se puede empezar ya (**máximo 5**) | El responsable al priorizar |
| En progreso | 🟡 En progreso | Alguien la tomó y tiene rama abierta | Quien la toma |
| En revisión | 🔍 En revisión | Tiene PR abierto: CI y revisión | Quien abre el PR |
| Bloqueado | 🔵 Bloqueado | Espera algo externo; dice qué falta y de quién | Quien detecta el bloqueo |

Recorrido normal: Backlog → Listo → En progreso → En revisión → **terminado**. Una tarea puede ir a **Bloqueado**
desde cualquier punto y vuelve a **Listo** cuando se resuelve lo que faltaba.

**Al terminar (desde el 2026-12-08 no hay columna "Hecho"):** cuando se integra el PR que cierra el issue, o se
cierra el issue:
- la tarjeta se **archiva** sola en el tablero (sigue consultable en *Archived items* del proyecto, y el issue y el
  PR siguen en GitHub);
- el sprint se marca ✅ Hecho y se **mueve completo** de [Pendientes.md](../plan/Pendientes.md) a
  [Sprints-Terminados.md](../plan/Sprints-Terminados.md), con el mismo título (su enlace sigue funcionando) y su
  línea en el índice. Lo hace quien integra, en el mismo PR.

Si un issue terminado se reabre, su tarjeta se desarchiva y vuelve a **Listo**, y el sprint regresa a
`Pendientes.md`.

## Etiquetas

Describen el **tipo** de tarea, su **impacto** o el **motivo** de un bloqueo, nunca el momento (para eso están los
estados). La guía completa (qué significa cada una, cuándo se pone, quién la pone y quién la quita) está en
[ETIQUETAS.md](ETIQUETAS.md). En resumen:

| Grupo | Etiquetas |
|---|---|
| Tipo (toda tarea lleva una) | `bug`, `mejora`, `documentacion`, `identidad`, `pregunta` |
| Impacto | `cambia-cifras`: cambia resultados; exige tabla antes/después y respaldo del despacho |
| Bloqueo (con comentario de qué falta) | `bloqueado-abogado`, `decision-jose`, `decision-equipo`, `dato-externo` |
| Revisión de PR | `cambios-solicitados`, `aprobado` / `rechazado` (solo el responsable) |
| Estado (se ponen solas) | `estado:backlog`, `estado:listo`, `estado:en-progreso`, `estado:en-revision`, `estado:bloqueado` |
| Origen | `zip-noviembre` |
| Cierre y comunidad | `reabierto`, `duplicado`, `no-se-hara`, `para-empezar` |

## Asignación: quién trabaja en qué

- **Sin asignar** = libre: cualquiera puede tomarla.
- **Asignada** = de esa persona, aunque siga en Backlog o Listo (está reservada).
- **Tomar una tarea:** asígnatela **y** muévela a "En progreso" en el mismo momento, para que nadie la tome dos veces.
- **Soltar una tarea:** quítate la asignación, devuélvela a "Listo" y deja un comentario de hasta dónde llegaste.
- En la reunión del equipo se revisan las tarjetas quietas (varios días "En progreso" sin movimiento).

**Orden para elegir trabajo:** primero termina lo tuyo (un PR tuyo con cambios solicitados o una tarea tuya "En
progreso"); después toma de "Listo" (las asignadas a ti y luego las libres); si "Listo" está vacío, de "Backlog"
(solo tarjetas claras y sin dependencias pendientes, y pásala primero a "Listo"). Trabaja **una tarea a la vez**:
una tarea bloqueada no cuenta.

## Ciclo de una tarea

1. **Rama nueva** desde `main` actualizado (`git pull origin main`), con nombre `tipo/descripcion-corta`.
2. **Pruebas primero** y luego el código; commits frecuentes. Ver [CONTRIBUTING.md](../../CONTRIBUTING.md).
3. **PR** con `Closes #N` y, en la descripción, unas **notas de entrega**:
   - qué cambió y por qué;
   - decisiones tomadas y su fuente (respuesta del despacho, decisión del responsable, norma);
   - qué documentos hay que actualizar y qué decir en cada uno;
   - si lleva `cambia-cifras`: tabla antes/después de los valores de referencia, la norma y la respuesta del despacho
     que lo respalda;
   - cómo probarlo a mano.
4. La tarjeta pasa a **"En revisión"** (tablero y `Pendientes.md`).

## Revisión e integración

Todo PR pasa por revisión antes de entrar a `main` (además de la CI obligatoria en Python 3.13, 3.14 y 3.15 y la rama
al día; ver [Permisos y reglas de `main`](../../CONTRIBUTING.md#permisos-y-reglas-de-main)).

**Qué se revisa:** que el código sea correcto y siga las reglas del proyecto (`Decimal` en todo el dinero, nunca
`float`; pruebas primero), que las pruebas cubran el cambio, que las cifras estén respaldadas, que no contradiga
decisiones ya documentadas y que las notas de entrega estén completas.

**La revisión completa la documentación** antes de integrar: `Pendientes.md` (estado e historia), la tarjeta,
README, Guía de usuario, CHANGELOG, Preguntas al abogado y cualquier otro documento de `docs/` que el cambio deje
desactualizado. Un PR no se integra con la documentación atrasada.

**Si hay que corregir algo**, la revisión lo explica en el PR con detalle (qué está mal, dónde, por qué y cómo
comprobar el arreglo), pone la etiqueta `cambios-solicitados` y la tarjeta vuelve a "En progreso".

**Siempre requieren la decisión del responsable del proyecto** (no se integran solos) los PR que:
1. son de un colaborador y tienen algo mal (además de los cambios solicitados para su autor);
2. cambian cifras sin una respuesta explícita del despacho que lo respalde, o alteran un caso real de referencia
   (como el Radicado 2224) sin explicación;
3. tocan algo sensible: seguridad, datos personales, permisos o reglas de GitHub, la CI, dependencias nuevas,
   migraciones o borrado de datos en `bastium.db`;
4. contradicen una decisión documentada del responsable o del despacho;
5. dejan dudas en la revisión;
6. afectan de otras maneras importantes: quitan o cambian algo que el usuario ya usa, el alcance del producto, la
   arquitectura, el contenido de los documentos que van al juzgado o el rendimiento de forma notable.

En esos casos la tarjeta pasa a "Bloqueado" con `decision-jose` y el responsable decide **con una etiqueta en el PR**
(se puede hacer desde la app de GitHub en el celular):
- etiqueta **`aprobado`** → se integra;
- etiqueta **`rechazado`** + un comentario con sus observaciones → se devuelven estructuradas como cambios
  solicitados.

## Bloqueos

Si falta algo para seguir (una respuesta del despacho, una decisión, un dato o documentación):

1. La tarjeta pasa a **"Bloqueado"** con la etiqueta de quién depende.
2. En la tarjeta **y** en el sprint de `Pendientes.md` queda escrito: qué falta, por qué hace falta, de quién depende
   y hasta dónde se llegó.
3. Si es una duda jurídica, se agrega a [Preguntas abiertas](../despacho/Preguntas-Para-Abogado-Abiertas.md) con su porqué.
4. Quien la tenía queda libre para tomar otra tarea.

Cuando llega la respuesta, la tarjeta vuelve a "Listo" y la respuesta pasa a
[Preguntas respondidas](../despacho/Preguntas-Para-Abogado-Respondidas.md).

## Sincronización

**Tablero ↔ issues y PR (automática).** El flujo de GitHub Actions *Sincronizar tablero*
(`.github/workflows/sincronizar-tablero.yml`) mueve las tarjetas solo, según lo que pasa en GitHub:

| Cuando ocurre esto | La tarjeta pasa a |
|---|---|
| Se asigna el issue a alguien | En progreso |
| Se abre un PR con `Closes #N` | En revisión |
| El PR recibe `cambios-solicitados` / se la quitan | En progreso / En revisión |
| El issue o su PR recibe `bloqueado-abogado`, `decision-jose`, `decision-equipo` o `dato-externo` | Bloqueado |
| El issue recibe una etiqueta `estado:*` | Esa columna |
| Se integra el PR que lo cierra o se cierra el issue | Se archiva |
| Se reabre el issue | Se desarchiva y pasa a Listo |

Cada issue o PR tiene su propio turno de ejecución (grupo de concurrencia `sincronizar-tablero-<número>`, y uno
aparte para el espejo programado): varios cambios seguidos en tarjetas distintas ya no se cancelan entre sí.

Además, cada 30 minutos copia la columna de cada tarjeta abierta a su etiqueta `estado:*`, así que si alguien mueve
una tarjeta a mano en el tablero, el issue también lo refleja. Las reglas están probadas en
`tests/scripts/test_sincronizar_tablero.py`.

**Tablero ↔ `Pendientes.md`:**
- Cada cambio de estado se hace **en los dos lugares en el mismo paso** (normalmente en el mismo PR).
- Cada sprint de `Pendientes.md` cita su tarjeta (`Tarjeta: #N`) y cada tarjeta enlaza su sprint.
- La prueba `tests/proyecto/test_estados_pendientes.py` exige que todo sprint de `Pendientes.md` tenga uno de los 5
  estados, que todo sprint de `Sprints-Terminados.md` esté ✅ Hecho y que ninguno esté en los dos; la revisión
  verifica que coincida con su tarjeta.
