# Motor de Reportes

## Que hace
Provee metricas listas para presentar (interes acumulado, pagos aplicados, saldo final) a partir de un
`LiquidationResult`, y genera graficas y documentos PDF/Word, conectados a la GUI desde el Sprint 10.

## Componentes
- `app/engine/liquidation/result.py`: `LiquidationResult.total_interest_accrued()`,
  `.total_payments_applied()`, `.final_balance()`.
- `app/engine/reports/summary.py`, `table_builder.py`, `chart_builder.py`: `ReportSummaryBuilder` y
  `ReportTableBuilder` construyen las filas/totales (incluida la fila de indexacion) que muestran tanto la
  pantalla de Resultado como los exportadores PDF/Word.
- `app/reports/pdf.py` (`JudicialPDFGenerator`) y `app/reports/word.py` (`WordReportGenerator`): documentos
  conectados a los botones "Exportar a PDF" y "Exportar a Word" de la pantalla de resultado. Con el parametro
  `resultado` (Sprint 134) agregan las secciones explicadas.
- `app/reports/explicacion.py` (Sprint 134): deriva la explicacion SOLO del `LiquidationResult`, sin recalcular:
  `tramos_de_calculo` (desde, hasta, dias, capital base, tasa, interes), `pasos_hacia_el_total` (capital +
  intereses + indexacion + costas − abonos = total; el capital por diferencia para que cierre exacto),
  `composicion_saldo_final`, `fuentes_de_tasa` y los textos fijos `METODO` y `CONVENCIONES`, que describen el
  motor tal como esta programado. **Si cambia el motor, esos textos se actualizan en el mismo PR.**
- `app/reports/graficas_liquidacion.py` (Sprint 134): grafica de puente "Como se llega al total adeudado" y
  barras "Composicion del saldo final", en PNG en memoria; mismo color por rubro en las dos.
- `app/core/letras.py` (Sprint 134): `monto_en_letras(Decimal)`, determinista, escala larga (mil millones =
  10^9, billon = 10^12), centavos con ROUND_HALF_UP.
- `app/reports/charts.py` (`BastiumChartGenerator`): modulo antiguo, sin uso.

## Estado en el MVP
La pantalla "Resultado de Liquidacion" (`app/views/liquidaciones.py`) muestra la tabla y los totales en
pantalla, con botones **"Exportar a PDF"** y **"Exportar a Word"** que generan el documento con
`QFileDialog.getSaveFileName` para elegir la ruta de guardado. Los 3 canales (GUI, PDF, Word) muestran las
mismas filas, incluida la de indexacion (bucket usado por Civil/Familia y por las sanciones tributarias).

## Pendiente (no implementado aun)
- Rendimiento del motor de tasas, indices e historial para reportes grandes — ver `docs/plan/Pendientes.md`,
  Sprint 25.
- Responsividad de la UI al exportar (liquidar/exportar sin congelar la interfaz) — ver `docs/plan/Pendientes.md`,
  Sprint 26.

Ver `docs/plan/Pendientes.md`.
