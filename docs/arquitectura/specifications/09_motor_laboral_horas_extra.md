# Motor Laboral: horas extra HED/HEN/HEFD/HEFN en la liquidacion (Sprint 95)

## Que hace
Permite registrar horas extra en una liquidacion Laboral ("Liquidacion de contrato laboral") y las suma como
rubro propio (evento `HORAS_EXTRA`) con el factor legal vigente en la fecha de causacion, segun la respuesta
del despacho (Sprint 95, seguimiento, y Sprint 119 P1 del 27/11/2026): HED 1,25 y HEN 1,75 en cualquier fecha;
HEFD = `1 + recargo festivo + 0,25` y HEFN = `1 + recargo festivo + 0,75`, con el recargo festivo vigente en la fecha
(`porcentaje_recargo_dominical_festivo`: 75 % hasta el 30/06/2025 y los tramos de la Ley 2466 de 2025 despues).

| Concepto | Antes del 01/07/2025 | 01/07/2025 - 30/06/2026 | 01/07/2026 - 30/06/2027 | Desde 01/07/2027 |
|---|---|---|---|---|
| HED | 1,25 | 1,25 | 1,25 | 1,25 |
| HEN | 1,75 | 1,75 | 1,75 | 1,75 |
| HEFD | 2,00 | 2,05 | 2,15 | 2,25 |
| HEFN | 2,50 | 2,55 | 2,65 | 2,75 |

Monto de cada fila = `horas x valor hora ordinaria x factor`, redondeado a centavos (`Rounding.money`).
Desde el 2026-12-02 (PR #102) el usuario ya no digita porcentaje en ningun caso.

## Modelo de captura
- Tabla nueva `horas_extra_laborales` (`database.models.HoraExtraLaboral`), hija de la obligacion Laboral,
  mismo patron que `descuentos_laborales`: `concepto` (HED/HEN/HEFD/HEFN), `fecha_causacion`,
  `numero_horas`, `valor_hora` y `porcentaje_manual` (sin uso desde el PR #102: se conserva por las filas
  viejas, sin migracion, y el motor lo ignora). Columnas
  numericas en `DecimalExacto` (TEXT, sin `float`).
- No es una categoria de obligacion nueva: `LaboralStrategy` liquida una sola obligacion por expediente, y
  las horas extra pertenecen al mismo contrato.
- Tabla nueva, no columna: la crea `Base.metadata.create_all()` (`init_db()`) en cualquier `bastium.db`,
  sin script de migracion (prueba en `tests/database/test_migrations.py`).
- UI: grupo "Horas extra" en el Detalle del expediente (solo area Laboral) y dialogo
  `app/views/horas_extra_laborales.py::HoraExtraLaboralFormDialog`, que muestra el factor vigente (no pide
  porcentaje).
- Valor hora: digitado. El codigo no tiene conversion salario mensual -> valor hora (depende de la jornada
  maxima legal vigente, no parametrizada).

## Componentes
- `app/engine/labor/horas_extra.py`: `liquidar_hora_extra_con_porcentaje_manual(concepto, horas, valor_hora,
  fecha, porcentaje_manual)` -> `(monto, factor)`, sobre `factor_hora_extra`/`liquidar_hora_extra` (PR #41);
  `porcentaje_manual` se ignora (PR #102).
- `LaboralStrategy._eventos_horas_extra`: un evento `HORAS_EXTRA` por fila, en su fecha de causacion, con
  etiqueta `Horas extra HED (10 h x valor hora $10,000.00 x factor 1.25, causadas el 15/03/2020)`.
- `LiquidationCore._capital_concepts` incluye `HORAS_EXTRA`.

## Reglas y validaciones
1. El factor siempre lo resuelve el motor segun concepto y fecha; un porcentaje guardado en filas viejas se
   ignora (PR #102; antes HEFD/HEFN previas al 01/07/2025 exigian porcentaje digitado).
2. Un turno que cruza un cambio de tramo se registra en dos filas (respuesta del 27/11/2026, Sprint 119 P1).
3. `fecha_causacion` debe estar dentro del contrato (`fecha_inicio` a `fecha_fin`).
4. La categoria "Salarios y prestaciones dejadas de percibir" no admite horas extra.
5. Desde el PR #108 (Sprint 131, bloque F, parte 2) su promedio mensual (total de horas extra del contrato /
   meses comerciales) entra en la base de cesantias, intereses, prima e indemnizaciones de los Arts. 64 y 65 CST;
   no entra en vacaciones (Art. 192 num. 1 CST, alerta "Vacaciones liquidadas sin horas extra"), ni en la
   indexacion IPC ni en las costas. Sin indicador de habitualidad (respuesta del 27/11/2026, Sprint 121 P1).

## Fuera de alcance / pendiente de confirmar
- Periodo del promedio: hoy todo el contrato; por confirmar si cada prestacion usa su propio periodo (Preguntas
  Abiertas, Sprint 131, bloque F).
- Topes de la Ley 2466 (2 h/dia, 12 h/semana, `validar_limite_horas_extra_ley_2466`): una fila puede
  agrupar horas de varios dias, asi que no se validan por fila.
- Recargos (nocturno, dominical/festivo diurno/nocturno) siguen sin conectar a la UI.
