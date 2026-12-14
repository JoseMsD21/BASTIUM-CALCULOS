"""Listas y etiquetas usadas por los formularios de la GUI."""

CATEGORIAS_CIVIL_FAMILIA = [
    ("CHILD_SUPPORT", "Cuota alimentaria"),
    ("DANO_EMERGENTE", "Dano emergente"),
    ("LUCRO_CESANTE_CONSOLIDADO", "Lucro cesante consolidado"),
    ("DANOS_MORALES", "Danos morales"),
    ("CAPITAL_PAGARE", "Capital de pagare"),
    ("CLOTHING", "Gastos de vestuario"),
    ("MULTA", "Multa"),
    # FRUTO_CIVIL (Sprint 100): beneficio dejado de percibir como fruto civil
    # (Art. 964 C.C.). No es un capital plano: CivilFamiliaStrategy lo liquida
    # mes a mes con app/engine/civil/fruto_civil.py y NO le causa intereses
    # (ver CivilFamiliaStrategy._eventos_fruto_civil).
    ("FRUTO_CIVIL", "Fruto civil (beneficio dejado de percibir)"),
    # INDEMNIZACION_PERJUICIOS (Sprint 97): indemnizacion extracontractual dentro del area
    # Civil. Por ahora solo el esqueleto: CivilFamiliaStrategy la deja bloqueada con un
    # aviso mientras no exista el motor de cada variante.
    ("INDEMNIZACION_PERJUICIOS", "Indemnización de perjuicios (extracontractual)"),
]
# Variantes de INDEMNIZACION_PERJUICIOS, en el orden en que se construyen (Sprint 97).
VARIANTES_INDEMNIZACION_PERJUICIOS = [
    ("DANO_EMERGENTE", "Daño emergente"),
    ("LUCRO_CESANTE_VICTIMA", "Lucro cesante de la víctima"),
    ("LUCRO_CESANTE_FAMILIARES", "Lucro cesante de los familiares (muerte de la víctima)"),
    ("LUCRO_CESANTE_PENSIONADO", "Lucro cesante del pensionado de fondo privado"),
]

# Nota: esta lista debe reflejar un subconjunto de
# app.engine.liquidation.engine.LiquidationCore._capital_concepts pertinente
# al area Civil/Familia. Si se agrega un concepto nuevo alla, agregarlo aqui tambien.

CATEGORIAS_COMERCIAL = [
    ("CAPITAL_PAGARE", "Capital de pagare"),
    ("CAPITAL_LETRA_CAMBIO", "Capital de letra de cambio"),
    ("CAPITAL_CHEQUE", "Capital de cheque"),
    ("CAPITAL_FACTURA", "Capital de factura"),
]
# Nota: igual que CATEGORIAS_CIVIL_FAMILIA, cada codigo debe existir en
# app.engine.liquidation.engine.LiquidationCore._capital_concepts.

CATEGORIAS_LABORAL = [
    ("LIQUIDACION_CONTRATO_LABORAL", "Liquidacion de contrato laboral"),
    # SALARIOS_DEJADOS_DE_PERCIBIR (Sprint 93): reabre, SOLO para esta
    # categoria, la exclusion de TipoObligacion.RECURRENTE que el Sprint 75
    # dejo explicita para toda el area Laboral -- ver
    # LaboralStrategy._validar_obligacion_laboral (area_strategy/) y
    # app/services/salarios_dejados_de_percibir.py para el porque: a
    # diferencia de LIQUIDACION_CONTRATO_LABORAL (finiquito de UN contrato
    # vigente-hasta-fecha_fin), esta categoria reconstruye salario +
    # prestaciones para un periodo en que el trabajador NO estuvo contratado
    # (reintegro/salarios caidos), con el salario reajustado anualmente por
    # IPC o SMMLV -- coexiste con LIQUIDACION_CONTRATO_LABORAL sin romper el
    # invariante "1 obligacion = 1 contrato" del Sprint 3 (esta obligacion no
    # representa un contrato, representa la reconstruccion de un periodo sin
    # el).
    ("SALARIOS_DEJADOS_DE_PERCIBIR", "Salarios y prestaciones dejadas de percibir (reintegro)"),
]
# Nota: a diferencia de CATEGORIAS_CIVIL_FAMILIA/CATEGORIAS_COMERCIAL, esta
# categoria es solo una etiqueta de UI -- el event_type real de cada linea de
# la liquidacion (CESANTIAS, INTERESES_CESANTIAS, PRIMA_JUNIO, PRIMA_DICIEMBRE,
# VACACIONES, SANCION_MORATORIA, INDEMNIZACION_DESPIDO, SALARIO_DEJADO_DE_PERCIBIR,
# HORAS_EXTRA -- Sprint 95, desde la tabla horas_extra_laborales, no una categoria)
# lo define LaborScheduler/MoratoryIndemnityCalculator/DismissalIndemnityCalculator/
# generar_eventos_salarios_dejados_de_percibir internamente en
# app/services/area_strategy/ y app/services/salarios_dejados_de_percibir.py,
# no este codigo.

CATEGORIAS_SANCIONATORIO = [
    ("MULTA_SANCIONATORIA", "Multa sancionatoria (SMLMV/UVT)"),
]
# Solo una categoria: una obligacion Sancionatorio siempre genera un unico evento de
# capital ("MULTA_SANCIONATORIA"), convertido desde cantidad_smlmv_uvt.

CATEGORIAS_HONORARIOS = [
    ("HONORARIOS_PROFESIONALES", "Honorarios profesionales (fijo + cuota litis)"),
]
# "COSTAS_PROCESALES" no aparece aqui: no es una categoria que el usuario elija, se
# genera automaticamente como un segundo evento si costas_pct_manual esta seteado, o si
# no, calculado automaticamente segun el Acuerdo PSAA16-10554 cuando la obligacion trae
# costas_tipo_proceso/costas_instancia (ver
# app.services.area_strategy._evento_costas_procesales).

CATEGORIAS_TRIBUTARIO = [
    ("IMPUESTO_A_CARGO", "Impuesto a cargo"),
    ("SANCION_EXTEMPORANEIDAD", "Sancion por extemporaneidad"),
    ("SANCION_INEXACTITUD", "Sancion por inexactitud"),
    ("SANCION_ERROR_ARITMETICO", "Sancion por error aritmetico"),
    ("RENTA_LIQUIDA", "Depuracion de renta liquida gravable"),
]
# "IMPUESTO_A_CARGO" es el unico codigo de esta lista que debe existir tambien en
# app.engine.liquidation.engine.LiquidationCore._capital_concepts (genera un evento de
# capital). Las 3 sanciones generan un evento "SANCION_TRIBUTARIA" normalizado (ver
# TributarioStrategy._evento_de_obligacion, Tarea 5) y "RENTA_LIQUIDA" no genera ningun
# evento -- se procesa aparte (ver depurar_renta_liquida_gravable).

AREAS_DERECHO = [
    ("CIVIL_FAMILIA", "Civil / Familia", True),
    ("COMERCIAL", "Comercial", True),
    ("LABORAL", "Laboral", True),
    ("SANCIONATORIO", "Sancionatorio", True),
    ("HONORARIOS", "Honorarios / Litigio", True),
    ("TRIBUTARIO", "Tributario", True),
]
# El tercer valor de cada tupla indica si el area esta habilitada para calcular
# en este sprint. Ver docs/plan/Pendientes.md para el orden de habilitacion de las demas.
