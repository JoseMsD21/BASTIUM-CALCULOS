# Motor Temporal

## Que hace
Genera la cronologia de eventos (`Event`) que alimenta al motor de liquidacion, a partir de reglas de
recurrencia (mensual o anual), y resuelve calendario de dias habiles, terminos procesales y
prescripcion/caducidad.

## Componentes
- `app/engine/temporal/schedulers/base.py`: `Event(date, payload, event_type)` y la interfaz `Scheduler`.
- `app/engine/temporal/schedulers/recurring.py`: `RecurringRule(amount, frequency, day, month)` y
  `RecurringScheduler`, que expande una regla mensual/anual en una lista de `Event` entre `start` y `end`,
  usando `CalendarUtils.safe_create_date` para evitar fechas invalidas (ej. 30 de febrero).
- `app/engine/temporal/schedulers/family.py`: `FamilyScheduler`, especializado en Derecho de Familia.
  `add_monthly_obligation(amount, concept, due_day, category="CHILD_SUPPORT")` registra una cuota mensual;
  `generate(start, end)` la expande y ordena cronologicamente.
- `app/engine/temporal/schedulers/civil.py`: `CivilIndemnityScheduler`, para sentencias de Responsabilidad
  Civil Extracontractual — consolida los rubros indemnizatorios en la fecha del hecho danoso.
- `app/engine/temporal/schedulers/labor.py`: `LaborScheduler`, genera las 5 prestaciones sociales
  estatutarias de una liquidacion final de contrato (cesantias, intereses a cesantias, prima junio/
  diciembre, vacaciones), todas exigibles en la fecha de terminacion (Art. 65 CST).
- `app/engine/temporal/calendar.py`: `CalendarUtils` — calendario de dias habiles judiciales con festivos
  colombianos (`es_dia_habil`, `sumar_dias_habiles`, `dias_habiles_entre`, `notificacion_surtida_el`,
  `vencimiento_calendario`), ademas de `safe_create_date` para desbordes de mes. Un dia es habil si no es
  fin de semana, no es festivo (libreria `holidays`), no cae en la vacancia judicial de fin de ano
  (20 de diciembre a 10 de enero, inclusive; Ley 31/1971 art. 1 lit. b, corregido en el Sprint 131 por la
  respuesta del despacho del 27/11/2026 -- antes llegaba al 11) y no es Lunes/Martes/Miercoles Santo (corregido
  Sprint 6, 2026-08-01, tras confirmacion del despacho -- Jueves y Viernes Santo ya eran festivos).
  `PerfilCalendario` (Sprint 131, bloque D) cambia esas exclusiones por actuacion: `JUDICIAL_ORDINARIO` (por
  defecto, todas), `TUTELA` y `HABEAS_CORPUS` (todos los dias son habiles, Decreto 2591/1991 art. 1) y
  `ADMINISTRATIVO` (sin vacancia judicial ni Semana Santa) y `MERCANTIL_CONVENCIONAL` (Ley 4/1913 art. 62;
  C.Co. art. 829: los dias del termino convencional son comunes y el cierre pasa al primer habil; sin vacancia
  judicial ni Semana Santa); las reglas viven en `REGLAS_POR_PERFIL` (campo `cuenta_dias_comunes`).
  `calcular_vencimiento(inicio, cantidad, unidad, perfil)` (Sprint 131, bloque D, parte 2; respuesta del despacho
  del 27/11/2026, Sprint 79 P2) devuelve un `Vencimiento` con la fecha y los `DiaSaltado` (fecha y motivo: fin de
  semana, festivo, vacancia judicial, Semana Santa). `UnidadPlazo.DIAS_HABILES` cuenta solo dias habiles del perfil
  (salvo perfiles de dias comunes); `DIAS_CALENDARIO`, `MESES` y `ANIOS` cuentan por calendario (tope de fin de mes
  con `safe_create_date`) y, si el ultimo dia es inhabil, pasan al primer habil. Aun no lo usan los calculos.
- `app/engine/temporal/terminos.py`: `EstadoTermino` (inmutable) y las funciones puras
  `iniciar_termino`/`dias_restantes`/`esta_vencido`/`interrumpir`/`suspender`/`reanudar`, para el manejo de
  terminos procesales con interrupcion y suspension.
- `app/engine/temporal/prescripcion.py`: motor de prescripcion y caducidad, con los plazos legales
  consultables via `parametro_service` (Sprint 13).
- `app/engine/labor/ibl.py`: `calcular_ibl`, `calcular_tasa_reemplazo`, `calcular_densidad_semanas` y
  `semanas_minimas_requeridas` — modulo pensional (IBL, tasa de reemplazo, densidad de semanas
  post-SL138-2024) implementado como funciones puras probadas (Sprint 17), standalone: sin
  `PensionalStrategy` ni wiring a ninguna pantalla todavia (mismo patron que `app/engine/tax/*`).
- `app/services/titulo_ejecutivo.py` (Sprint 106): `calcular_fecha_limite_prescripcion_titulo` deriva la
  fecha limite de prescripcion del titulo ejecutivo del expediente (`Expediente.fecha_exigibilidad` +
  `termino_prescripcion_anos`, con `CalendarUtils.vencimiento_calendario`: tope de fin de mes -- un 29 de
  febrero cae en 28 en año no bisiesto -- y corrimiento al siguiente dia habil). Se calcula, no se guarda
  (`Expediente.fecha_limite_prescripcion` es una propiedad). Es informativa: no alimenta las alertas de
  prescripcion del Dashboard, que siguen usando `Obligacion.tipo_accion_proceso`.
- Fechas anuales fijas (Sprint 73/106): se capturan con el widget estructurado Dia/Mes
  `SelectorFechasAnuales` (`app/views/fecha_widgets.py`) pero se siguen guardando como lista JSON de
  "MM-DD" en `Obligacion.fechas_anuales_fijas` (formato interno que consume
  `app/services/recurrencia_fechas_fijas.py`, sin migracion de datos). El 29 de febrero se acepta y en años
  no bisiestos genera la cuota el 28 de febrero (`CalendarUtils.safe_create_date`).
- Formato de fecha en pantalla (Sprint 106): toda vista crea sus `QDateEdit` con
  `crear_campo_fecha` (`dd/MM/yyyy` fijo, independiente de la configuracion regional) y muestra fechas con
  `formatear_fecha` (dia/mes/año).

## Como se usa en el MVP
`CivilFamiliaStrategy` (`app/services/area_strategy.py`) usa `FamilyScheduler` para expandir obligaciones
de tipo `RECURRENTE` en eventos mensuales antes de pasarlos al motor de liquidacion. `LaboralStrategy` usa
`LaborScheduler` para el finiquito de un contrato terminado.

## Pendiente (no implementado aun)
- Wiring del modulo pensional (`app/engine/labor/ibl.py`) a una `PensionalStrategy`/pantalla de GUI —
  hoy solo es invocable como funciones puras (`docs/plan/Pendientes.md`, Sprint 17, nota de alcance).
- `EstadoTermino`/`terminos.py` todavia no esta conectado a ninguna pantalla de la GUI — hoy sirve como base
  interna para el motor de prescripcion y caducidad.

Ver `docs/plan/Pendientes.md` para el orden de implementacion.
