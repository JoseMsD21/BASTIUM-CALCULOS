# Diseño UI/UX — BASTIUM

> Resumen del sistema de diseño y los patrones de interacción ya construidos. El detalle de decisión por
> pantalla vive en cada sprint de [Pendientes.md](../plan/Pendientes.md) y, cuando existe, en su spec de diseño
> dentro de [docs/historico/superpowers/specs/](../historico/superpowers/specs/) — este documento no repite ese contenido, lo
> indexa.

## Guía de identidad del equipo (Sprint 122)

Desde noviembre de 2026 la identidad oficial (colores, tipografía, logos, UX, redacción y layout del PDF) está en
la [Guía de identidad](../identidad/GUIA_DE_IDENTIDAD.md), resumen del documento maestro
`identidad/ESTILO_Y_LOGICA_DE_BASTIUM.pdf`. Ya aplicado: logos oficiales en `app/assets/marca/`, ícono de ventana,
monograma en el panel lateral y membrete con logo en PDF/Word. Pendiente de decisión del equipo: adoptar su paleta
(`#C82E2E` frente al borgoña `#AE1C21` de hoy) y el estilo de gráficas "Human Scribble" frente al estándar del
Sprint 109. Los mockups de la plataforma futura están en `identidad/mockups/`.

## Sistema de diseño visual (Sprint 31)

Tema, color, tipografía e íconos unificados en toda la GUI, con modo oscuro/claro alternable desde
⚙ Configuraciones → Apariencia y persistido entre sesiones (spec de diseño:
`2026-08-13-configuraciones-apariencia-design.md`).

## Navegación (Sprint 32)

Panel lateral fijo, breadcrumb y atajos de teclado. La navegación y el CRUD de expediente base se
diseñaron primero en `2026-07-19-navegacion-y-crud-expediente-design.md`; el breadcrumb y los atajos son
una capa posterior sobre esa base (Sprint 32).

## Dashboard de inicio (Sprint 33)

Pantalla de inicio con resumen, alertas de vencimiento (prescripción/caducidad) y una gráfica de
expedientes por área.

## Formularios (Sprint 34, Sprint 24)

- Agrupación por secciones, ayuda contextual (tooltips ⓘ con ejemplo concreto) y feedback en tiempo real
  en los 4 formularios principales de captura (Obligación, Expediente, Abono, Parámetro).
- Validación de datos (rechazo de valores absurdos) — `2026-08-01-sprint24-validacion-datos-design.md`.
- CRUD y UX de diálogos de Parámetros — `2026-08-11-parametros-ux-dialogos-crud-design.md` y
  `2026-08-13-parametros-crud-usuario-design.md`.
- Indicador visible de checkbox — `2026-08-13-checkbox-indicador-visible-design.md`.

## Búsqueda, filtros y estados vacíos (Sprint 35)

Búsqueda y filtros en listados, con un estado vacío explícito en vez de una tabla en blanco sin contexto.

## Feedback y jerarquía de botones (Sprint 36)

Notificaciones no bloqueantes tipo toast para confirmaciones de bajo riesgo, y jerarquía visual clara entre
acción primaria/secundaria/destructiva en los botones.

## Gráficas (Sprint 33, Sprint 109, Sprint 125)

**Inicio (Sprint 125):** la gráfica de expedientes por área usa **barras horizontales** (el nombre de cada área en
el eje Y, sin superponerse), eje de conteo en enteros y el valor al final de cada barra; la tabla de al lado es
compacta (sin desplazamiento ni numeración de filas). Se evaluó moverla a otra página y se decidió dejarla en el
Inicio, que es donde un resumen por área es útil.

Las gráficas del proyecto hoy son de barras (`app/reports/graficas_liquidacion.py`, `app/views/dashboard.py`), con
ejes en negro puro y la barra principal en borgoña de marca — mismo criterio que reutilizan sus propias
constantes locales (`color_black`/`color_burgundy`/`color_cream`), independientes de
`app/core/theme_colors.py`/`theme_colors_dark.py`: son colores de documento/exportación (una imagen
embebida en un PDF, o una gráfica del dashboard con fondo crema fijo), no colores de la GUI que deban
seguir el modo oscuro/claro en vivo.

**Estándar de color para gráficas de línea/curva (Sprint 109, pedido del despacho 2026-08-22, preventivo —
ninguna existe todavía en el proyecto):**

| Elemento | Color |
| --- | --- |
| Ejes | Negro puro (`#000000`) |
| Letras y valores | Negro puro (`#000000`) |
| Curva principal | Borgoña de marca (`#AE1C21`, mismo `PRIMARIO` de `theme_colors.py`), con relleno degradado del mismo color hacia el eje (más intenso cerca de la curva, más sutil cerca del eje) |
| Curva secundaria (si hay dos series convergiendo) | Negro puro (`#000000`), con su propio degradado también en negro puro — nunca en un color distinto |

Cuando se construya la primera gráfica de línea/curva real, esta tabla es la referencia — no repetir la
especificación del despacho de nuevo, citar esta sección.

## Patrones de interacción transversales

- Los 7 diálogos de formulario del proyecto (Obligación, Expediente, Abono, Parámetro, Evento contractual,
  Descuento laboral, historial de un Parámetro) se pueden minimizar, maximizar y redimensionar; los
  diálogos de confirmación (ej. "¿Eliminar esta obligación?") no, son mensajes simples.
- Restablecer datos de fábrica requiere escribir "RESTABLECER" para confirmar, con backup automático previo
  — `2026-08-13-restablecer-datos-fabrica-design.md`.

## Convención hacia adelante

Cualquier sprint que introduzca un patrón de UI reutilizable en más de una pantalla (no una pantalla
puntual) debe agregarse a este documento como una línea nueva, citando el sprint y, si existe, su spec de
diseño — igual que el resto de la documentación, no debe quedar desactualizado respecto a la GUI real.
