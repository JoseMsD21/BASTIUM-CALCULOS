# Motor de Indexacion (IPC)

## Que hace
Ajusta un capital historico a valor presente segun la variacion del Indice de Precios al Consumidor (IPC),
usando `Va = Vh * (IPC_final / IPC_inicial)`. Conectado a `CivilFamiliaStrategy` desde el Sprint 8, con
activacion opcional por obligacion; desde el Sprint 80 usa el **indice IPC mensual real del DANE** para
fechas desde 2003-01 en adelante (real hasta el ultimo mes certificado, **estimado** con la formula del
despacho para meses posteriores — Sprint 8, respuesta 22/08/2026), con *fallback* documentado a la
interpolacion anual solo para fechas anteriores a 2003-01 (ver "Estado" y "Limitaciones conocidas" abajo).

## Componentes
- `app/engine/indexation/ipc.py`: `IPCIndexation.calculate(capital, initial_index, final_index)`. Si hay
  deflacion (`final_index <= initial_index`), retorna 0 -- la jurisprudencia no castiga al acreedor por
  deflacion.
- `app/engine/indexation/smmlv.py`: conversion de un valor expresado en SMMLV a pesos.
- `app/engine/indexation/historical_index.py`: series historicas de SMLMV (1984-2026), IPC (1967-2025,
  variacion anual + indice acumulado derivado, MAS el indice mensual real 2003-01/2026-03 desde el Sprint
  80) e IBC/Tasa de Usura (1997-07-01 a 2026-07-31). Expone `get_smlmv_for_year`, `get_ipc_for_date`
  (indice exacto de cierre de año), `get_ipc_interpolado_for_date` (Sprint 8: interpola entre cierres de
  año para cualquier fecha, con fallback al ultimo año disponible para fechas futuras -- **el despacho
  calificó esto de jurídicamente inválido para uso general**, ver "Limitaciones conocidas" abajo; desde el
  Sprint 8, respuesta 22/08/2026, retorna `1.000000` para fechas anteriores al 01/08/1954 — "límite de
  vacío absoluto" — en vez de lanzar `ValueError`), `get_ibc_usura_for_date`. Desde el Sprint 8 tambien
  expone `get_ipc_mensual_for_month`/`get_ipc_interpolado_mensual_for_date` (interpolación lineal por días
  entre el índice de cierre del mes anterior y el del mes de la fecha, tal como exige el despacho) -- **desde
  el Sprint 80, la tabla de datos (`_IPC_MENSUAL`) ya está poblada** con la serie real del DANE (279
  valores, enero de 2003 a marzo de 2026, transcritos programáticamente de
  `docs/Archivos de referencia abogado/_markdown/Historico IPC.md`, base Diciembre-2018 = 100, ya enlazada
  por el DANE en una sola base). Antes de 2003-01, ambas funciones siguen lanzando
  `IPCMensualNoDisponibleError` deliberadamente (hueco histórico real, sin dato ni tasa de la que
  extrapolar). Después del último mes certificado, en cambio, **ya no lanzan la excepción** (Sprint 8,
  respuesta 22/08/2026, "Estimación Futura"): `get_ipc_mensual_for_month` estima el mes con la media
  geométrica de la variación mensual de los últimos 12 meses conocidos, compuesta mes a mes desde el
  último índice real. La UVT, por su parte, ya está cargada
  (`_UVT_POR_ANIO`, tabla histórica 2006-2026) y en producción desde los Sprints 5 y 14, conectada a
  `SancionatorioStrategy` (conversión SMLMV→UVT) y al piso legal de 10 UVT de `TributarioStrategy` — ver
  `docs/arquitectura/specifications/` de esas áreas. Desde el Sprint 96 (seguimiento) también expone
  `get_auxilio_transporte_for_year` (clave `AUXILIO_TRANSPORTE` de `parametros_legales`, sembrada desde
  `_AUXILIO_TRANSPORTE_POR_ANIO`, 2010-2026, editable desde la GUI; valores tomados de los decretos
  anuales, pendientes de verificación del despacho). Solo la consume `LaboralStrategy` para trabajo
  doméstico por días (`salario_diario`): auxilio = (auxilio mensual del año de `fecha_fin` / 30) × días
  laborados en el mes (`dias_laborados_semana / 7 × 30`), solo si el salario mensual equivalente ≤ 2
  SMMLV, sumado a la base de cesantías y prima (no de vacaciones) en `LaborScheduler`. Si falta el año,
  alerta no bloqueante y se liquida sin auxilio.
- `app/services/area_strategy.py`, `CivilFamiliaStrategy._evento_indexacion` (Sprint 8; implementación
  propia desde el Sprint 80): genera un evento `INDEXATION` por cada evento de capital cuando
  `Obligacion.aplica_indexacion_ipc` es `True` -- uno para obligaciones PUNTUAL, uno por cuota para
  RECURRENTE (tracto sucesivo). Desde el Sprint 80, este método ya NO es un alias del helper genérico
  `AreaStrategy._evento_indexacion_ipc` (el que Comercial/Honorarios/Sancionatorio/Laboral siguen
  reutilizando tal cual, con la interpolación anual): tiene su propia lógica que intenta primero
  `get_ipc_interpolado_mensual_for_date` para `fecha_causacion` y `fecha_corte`; si CUALQUIERA de las dos
  fechas es ANTERIOR a 2003-01 (`IPCMensualNoDisponibleError`), hace *fallback* COMPLETO a
  `get_ipc_interpolado_for_date` (anual) para AMBAS fechas — nunca mezcla un índice mensual (base
  Dic-2018=100) con uno anual (ancla implícita 1966=100): son series con bases distintas, y mezclarlas
  arruinaría la razón `final_index/initial_index` que usa `IPCIndexation.calculate`. Una fecha posterior al
  último mes certificado ya NO activa este fallback (Sprint 8, respuesta 22/08/2026): se resuelve con el
  mes estimado, no con la interpolación anual.
- `LiquidationCore` (`app/engine/liquidation/engine.py`, Sprint 20): recibe `usar_suma_unica: bool` en el
  constructor; cuando es `True`, `_accrue_time_passage` calcula el interes diario sobre
  `principal + indexation` en vez de solo `principal` (y `LiquidationItem.capital_base` refleja esa misma
  base, para que el rubro auditado no diverja del interes reportado). `CivilFamiliaStrategy._resolver_suma_unica`
  (`app/services/area_strategy.py`) deriva el flag desde `Obligacion.interes_sobre_capital_indexado`, por
  obligacion -- desde el Sprint 21 cada obligacion corre en su propio `LiquidationCore`
  (`_liquidar_por_obligacion`), asi que el criterio puede variar libremente entre obligaciones del mismo
  expediente sin ambiguedad.

- **Límite de certificación de la usura (Sprint 110, respuesta del despacho 26/08/2026: "NUNCA
  extrapolar. Opción (b)").** A diferencia del IPC, la tasa de usura es un techo legal certificado por la
  Superfinanciera: `get_ibc_usura_for_date`/`get_tramos_ibc_usura_between` siguen sin extrapolar más allá
  del último tramo cargado en `parametros_legales` (`USURA_CONSUMO_ORDINARIO`). Lo nuevo:
  `get_ultima_fecha_certificada_ibc_usura()` (el `vigente_hasta` más tardío de esa clave — un mes agregado
  desde la GUI de parámetros corre el límite sin tocar código) y `mensaje_pendiente_certificacion_usura`
  (texto único de la alerta "Pendiente de Certificación Oficial"). Cada motor que usa la usura causa el
  interés solo hasta ese último día y deja el resto en $0 con alerta no bloqueante
  (`LiquidationResult.alertas`, visible en la pantalla de resultados y en el PDF/Word):
  - Tributario, interés E.T. art. 635 (`construir_rate_provider_moratorio_tributario`,
    `app/engine/tax/moratory_interest.py`): los días posteriores quedan a 0% con la fuente
    `FUENTE_PENDIENTE_CERTIFICACION_USURA`; `TributarioStrategy._alerta_pendiente_certificacion_usura`
    emite la alerta por obligación (impuesto, o sanción con mora ≤ 3 años; una sanción con mora > 3 años
    no causa interés de usura y no genera alerta).
  - Tributario, actualización Art. 867-1 del rubro Impuesto: interés, indexación IPC y techo de usura
    plena (`calcular_interes_usura_plena`) se calculan los tres sobre el mismo período, hasta el último
    día certificado (`fecha_fin_mora_certificada`) — sin techo certificado no se puede verificar que la
    tasa combinada no supere la usura. Las sanciones (solo IPC) no cambian.
  - Laboral, Art. 65 CST (`MoratoryIndemnityCalculator`): fase 1 completa; fase 2 solo hasta el último
    día certificado (`dias_fase2_pendientes_certificacion`, `ultima_fecha_usura_certificada` en el
    resultado). Antes (cierre parcial 2026-08-27) se omitía el rubro completo.
  Un vacío interno de la tabla (un mes intermedio sin cargar) sigue lanzando `ValueError`, que las
  estrategias convierten en la alerta de "configuración incompleta" de siempre.
  `app/engine/interest/condena_administrativa_dtf.py` (tramo B, 1,5 × IBC) todavía no aplica este corte:
  la función no está cableada a ninguna estrategia.

## Estado
Conectado a `CivilFamiliaStrategy` (Sprint 8). Opt-in por obligacion via el campo
`aplica_indexacion_ipc`, expuesto como checkbox en `ObligacionFormDialog` solo para el area Civil/
Familia. Desde 2003-01 en adelante usa el índice IPC **mensual** real del DANE (la fórmula que el despacho
exige) — real hasta el último mes certificado, **estimado** con media geométrica para meses posteriores
(Sprint 8, respuesta 22/08/2026, ver "Limitaciones conocidas"); solo antes de 2003-01 cae de vuelta a la
interpolación anual — exactamente el mismo comportamiento que tenían el 100% de las obligaciones antes del
Sprint 80, ahora acotado a ese único hueco histórico real.

## Limitaciones conocidas
- **Resuelto para prácticamente todos los casos (Sprint 80, 2026-08-19; ampliado Sprint 8, respuesta
  22/08/2026):** el despacho calificó la interpolación entre índices de **cierre de año** de
  "jurídicamente inválida... será objetado por un juez" (Sprint 8, respuesta 2026-08-01). El Sprint 80
  consiguió la tabla real de índices IPC **mensuales** del DANE
  (`docs/Archivos de referencia abogado/_markdown/Historico IPC.md`) y pobló `_IPC_MENSUAL` (2003-01 a
  2026-03), conectando `CivilFamiliaStrategy._evento_indexacion` a `get_ipc_interpolado_mensual_for_date`.
  La respuesta del despacho del 22/08/2026 resolvió los dos puntos que quedaban pendientes de ese cierre:
  (1) fechas **posteriores** al último mes certificado ya no caen a la interpolación anual — se estiman con
  la media geométrica de la variación mensual de los últimos 12 meses conocidos ("Estimación Futura",
  fórmula exacta del despacho), aplicada de forma compuesta desde el último índice real; (2) fechas
  anteriores al 01/08/1954 usan índice `1.000000` ("límite de vacío absoluto", también fórmula del
  despacho) en vez de lanzar error. La sugerencia del despacho de reparametrizar a la base
  Diciembre-2008=100 no cambia ningún resultado dentro del rango cargado — `IPCIndexation.calculate` solo
  usa la razón entre dos índices de la misma base, y la serie ya es la que el DANE enlazó en una única base
  continua — así que no se aplicó. **Sigue sin resolver**: el índice mensual real entre el 01/08/1954 y
  2003-01 (el propio despacho da por hecho que esa serie existe sin huecos, pero esta sesión de trabajo no tiene
  acceso a esos valores en ningún archivo commiteado ni en `docs/datos/` — bloqueo de
  infraestructura, no de decisión, ver Sprint 8 en `docs/plan/Pendientes.md`); para ese tramo intermedio
  (1954-08 a 1966, donde tampoco hay variación anual cargada) y para antes de 1967 en general, la
  interpolación anual sigue sin dato y lanza `ValueError` igual que siempre.
- El interes (Art. 1617 C.C.) se calcula sobre el capital ya indexado ("Suma Única", PDF pag. 21-22) solo
  cuando `Obligacion.interes_sobre_capital_indexado` esta activo (ademas de `aplica_indexacion_ipc`) --
  opt-in explicito por obligacion, Sprint 20. Sin ese flag, el comportamiento es el mismo de antes: interes
  solo sobre el capital historico.
- Comercial/Honorarios/Sancionatorio/Laboral (via `AreaStrategy._evento_indexacion_ipc`, no tocado en el
  Sprint 80) siguen usando exclusivamente la interpolación anual, incluso para fechas dentro del rango
  mensual cargado -- solo `CivilFamiliaStrategy` tiene la conexión al índice mensual por ahora (alcance
  acotado del Sprint 80, ver `docs/plan/Pendientes.md`).
- La UVT ya está cargada y conectada en producción (Sprints 5 y 14 — ver arriba, "Componentes"); solo la
  **UVR** sigue sin cargar (fuera de alcance).
- **Suma Única + abonos: liquidación tramo a tramo (Sprint 104, corregido 2026-11-19).** Respuesta del
  despacho (22/08/2026): "La indexación global restando abonos al final es un error matemático y
  jurídico... El Artículo 1653 del Código Civil obliga a imputar el pago primero a intereses y luego a
  capital. Por lo tanto, debe liquidarse tramo por tramo"; seguimiento: la tasa pura mensual 0,0048676 es
  la de "algoritmos de suma única con abonos". `CivilFamiliaStrategy._usa_tramo_a_tramo` activa el modo
  para una obligación PUNTUAL (no cuota-hija de recurrencia) con Suma Única y al menos un abono propio
  hasta el corte. En ese modo:
  - No se emite el evento `INDEXATION` único hasta el corte global.
  - `LiquidationCore` recibe `causacion_tramo_a_tramo=CausacionTramoATramo(...)`
    (`app/engine/indexation/suma_unica_con_abonos.py`): en cada abono y al corte reindexa
    `principal + indexation` desde el evento anterior (serie de Civil/Familia: IPC mensual DANE con fallback
    anual, `CivilFamiliaStrategy._monto_indexacion`; un tramo con deflación indexa 0, regla de
    `IPCIndexation.calculate`) y causa `capital_indexado × ((1 + 0,0048676)^meses − 1)`, con
    `meses = días 30/360 / 30` (`dias_comerciales_tramo`: diferencia 30/360, día 31 topado a 30, SIN el +1
    inclusivo de prestaciones laborales). Indexación e interés se redondean a centavos por tramo.
  - El abono se imputa con `AllocationEngine.allocate_intereses_primero`: costas (Sprint 79, sin interés),
    intereses, y el remanente al capital indexado (indexación y luego principal), que es la nueva base. El
    interés no cubierto queda pendiente y no genera interés.
  - Cada fila de abono y la de cierre muestran la indexación y el interés del tramo; la tasa mostrada es
    la mensual (0,48676 %) con su fuente.
  - Si la obligación trae una tasa pactada distinta del 6 % legal, no se usa (el despacho fijó la tasa
    pura) y se emite una alerta no bloqueante.
  Caso sintético (`test_civil_familia_suma_unica_con_abonos_reproduce_el_patron_x9_tramo_a_tramo`):
  capital $1.000.000 el 2024-07-01, abonos de $400.000 (2025-01-01) y $300.000 (2025-06-01), corte
  2025-12-31 → total $398.606,82 (capital indexado $385.348,01 + intereses $13.258,81). Sin abonos, o sin
  Suma Única, el comportamiento no cambia. `liquidar_obligacion_con_abonos_tramo_por_tramo` queda como
  referencia literal del pseudocódigo del despacho (sin costas, redondeo solo al final).

Ver `docs/plan/Pendientes.md`, Sprints 8, 20, 80 y 104.
