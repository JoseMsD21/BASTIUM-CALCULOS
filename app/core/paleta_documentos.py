"""Paleta de los documentos que van al juzgado (PDF, Word y gráficas).

Decisión del despacho del 27/11/2026 (Sprint 124 P1, Sprint 131 bloque L): tinta, hueso y
borgoña. Es la única fuente de estos tres colores para los documentos; la interfaz usa
`app.core.theme_colors`, que comparte la tinta y el hueso.
"""

TINTA = "#18181B"  # texto y encabezados de tabla
HUESO = "#FAF9F6"  # fondo de tablas y gráficas
BORGONA = "#AE1C21"  # acentos y totales (contraste 6,68 sobre el hueso)

# Ladrillo de la interfaz: solo acentos y elementos grandes, nunca texto menor de 18 pt.
LADRILLO = "#C82E2E"
