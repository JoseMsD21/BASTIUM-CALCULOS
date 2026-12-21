# Guía de Usuario de BASTIUM

> Esta guía está escrita para que cualquier persona pueda instalar y usar BASTIUM sin conocimientos
> técnicos previos. Si en algún punto algo no funciona como se describe aquí, revisa la sección
> [9. Preguntas frecuentes y solución de problemas](#9-preguntas-frecuentes-y-solución-de-problemas)
> antes que nada.
>
> **Última actualización:** 2026-12-02 — pedido del despacho del 01/12/2026: el PDF y el Word explican el
> cálculo (sección 5.8); el campo de la obligación se llama "Tipo de proceso" y el programa muestra solo el
> término de prescripción o caducidad (sección 8); instalador `Instalar BASTIUM.bat`
> (sección 2). Antes, 2026-08-23 — sección 5.4.2: para un beneficiario Cónyuge/Padres/Otro (o Niño con
> discapacidad no permanente) en una obligación Recurrente, la fecha de corte/exoneración ahora es
> **obligatoria** — el despacho confirmó que esa fecha la fija la autoridad, no el programa (Sprint 74).
> Antes, 2026-08-20 — nueva sección 5.4.2: en Civil/Familia, un recuadro opcional
> "Beneficiario de la obligación" (nombre, fecha de nacimiento, y tipo — niño, niño con discapacidad,
> cónyuge, padres u otro) que calcula automáticamente si la obligación sigue vigente (niño sin discapacidad
> hasta 18/25 años según si estudia; niño con discapacidad permanente, vitalicio); para cónyuge/padres/otro
> el programa deja explícito que la vigencia no es determinable automáticamente en vez de inventar un
> criterio (Sprint 74). Antes, 2026-08-18 — nuevo campo "Tipo de acción/proceso" (opcional) en el formulario
> de obligación (Sprint 61), que conecta 12 tipos más de prescripción/caducidad a la alerta del Dashboard
> (antes solo la ejecutiva); fallback automático a la tasa legal civil (`CIVIL_ANNUAL_RATE`) cuando la tasa
> pactada se deja en 0 (Sprint 61). "Generar cuotas" (Sprint 75) ahora también está disponible en Comercial
> (antes solo Civil/Familia), y funciona incluso sin reajuste anual activo; agrega la nueva sección 5.5.1
> sobre pagar varias cuotas de una vez por rango, con imputación en cascada (capital de la cuota más
> reciente primero). También agrega la casilla "Aplica indexación IPC" (y sus reglas propias de
> exclusión/coexistencia) a Comercial, Laboral, Sancionatorio y Honorarios, antes exclusiva de Civil/
> Familia (Sprint 43); documenta el nuevo tipo de recurrencia "Fechas anuales fijas" para obligaciones que
> no se repiten mes a mes (ej. gastos de vestuario, Sprint 73); y describe el nuevo layout de 2 columnas
> del formulario "Agregar obligación". Antes, 2026-08-14 — agrega el paso "Generar cuotas" (obligatorio
> para que el
> reajuste anual de una obligación Recurrente tenga efecto real al liquidar) a la sección 5.4, y una nota
> sobre la pregunta abierta con el despacho acerca de la fórmula de tasa diaria del Art. 1617 (sección
> 7.1). Además, refleja el estado de Civil/Familia, Comercial, Sancionatorio,
> Honorarios/Litigio, Laboral, Tributario, exportación de liquidaciones a PDF/Word, el panel de
> navegación lateral fijo (sidebar) con los botones Volver/Inicio/Configuraciones con íconos y estado
> activo, la pantalla "Configuraciones" con tres secciones — Parámetros, Apariencia (el modo oscuro/claro
> se movió ahí en el Sprint 66) y Restablecer (borra expedientes y parámetros legales propios, con backup
> automático) —, el breadcrumb de contexto y los atajos de teclado de
> navegación y de los formularios, la edición/eliminación de expediente, la pantalla de parámetros
> legales versionados, la prescripción/caducidad conectada al cálculo real de la liquidación, y el
> Dashboard de inicio con resumen de expedientes, su gráfica por área y alertas de vencimiento. También
> incluye las columnas Área y Unidad de la tabla de Parámetros, la vigencia "inteligente" y el desglose
> crudo-vs-calculado del IPC, los tooltips ⓘ de ayuda de los 4 formularios principales de captura, el
> redimensionado/minimizado/maximizado de los 7 diálogos de formulario del programa, y la
> edición/eliminación de Obligaciones y Abonos desde el Detalle de un expediente. Cada vez
> que se complete un sprint nuevo de
> [`Pendientes.md`](../plan/Pendientes.md), esta guía se actualiza para que nunca quede desactualizada
> respecto al programa real.

## Índice

1. [¿Qué es BASTIUM?](#1-qué-es-bastium)
2. [Instalación paso a paso](#2-instalación-paso-a-paso)
3. [Cómo iniciar el programa](#3-cómo-iniciar-el-programa)
4. [Tour de la aplicación](#4-tour-de-la-aplicación)
5. [Cómo usar cada función, paso a paso](#5-cómo-usar-cada-función-paso-a-paso)
6. [Áreas del derecho: cuáles funcionan hoy](#6-áreas-del-derecho-cuáles-funcionan-hoy)
7. [Valores legales y parámetros: dónde están y cómo consultarlos o cambiarlos](#7-valores-legales-y-parámetros-dónde-están-y-cómo-consultarlos-o-cambiarlos)
8. [Funciones pendientes o en desarrollo](#8-funciones-pendientes-o-en-desarrollo)
9. [Preguntas frecuentes y solución de problemas](#9-preguntas-frecuentes-y-solución-de-problemas)
10. [Para quien programa: comandos útiles](#10-para-quien-programa-comandos-útiles)

---

## 1. ¿Qué es BASTIUM?

BASTIUM es un programa de computador (una aplicación de escritorio, como Word o Excel, pero hecha a la
medida) que ayuda a un abogado a calcular cuánto dinero debe una persona en un proceso legal, incluyendo
los intereses que se acumulan con el tiempo.

En vez de calcular esto a mano con calculadora (algo lento y donde es fácil equivocarse), BASTIUM lo hace
de forma automática, siguiendo exactamente las reglas que dicta la ley colombiana.

Hoy en día, BASTIUM sabe calcular liquidaciones de las áreas **Civil y de Familia** (por ejemplo: cuotas
de alimentos, gastos médicos, deudas civiles con interés), **Comercial** (pagarés, letras de cambio,
cheques y facturas, con tasa remuneratoria y moratoria), **Sancionatorio** (multas administrativas
expresadas en SMLMV o UVT), **Honorarios / Litigio** (cobro de honorarios profesionales y cuota litis,
con costas judiciales opcionales) y **Laboral** (liquidación final de un contrato de trabajo: cesantías,
intereses a cesantías, prima, vacaciones, indemnización moratoria e indemnización por despido
injustificado) — más detalle en la
[sección 6](#6-áreas-del-derecho-cuáles-funcionan-hoy).

---

## 2. Instalación paso a paso

> **Forma fácil (recomendada):** haz doble clic en **`Instalar BASTIUM.bat`**, en la carpeta del programa.
> Te muestra qué va a descargar y te pide autorización. Si la das, instala Python 3.13 si falta, descarga
> los componentes y crea el ícono **BASTIUM** en el Escritorio y en el menú Inicio. No necesitas permisos
> de administrador y tus datos no salen del equipo. El registro de la instalación queda en
> `%LOCALAPPDATA%\BASTIUM\instalacion.log`. Si usas el instalador, puedes saltarte el resto de esta
> sección: es la instalación manual, para quien prefiera hacerla a mano.

### 2.1. Qué necesitas tener instalado antes de empezar

- **Windows** (el programa se desarrolló y probó en Windows).
- **Python 3.13 o más nuevo** (recomendado **3.15**, la versión principal del proyecto desde el
  2026-11-23; también se prueba en 3.13 y 3.14). Si usas el instalador (`Instalar BASTIUM.bat`), él lo
  instala por ti. Esto **no es solo una recomendación**: el código usa
  sintaxis de Python que no existe en 3.11 ni anteriores (genéricos de función, PEP 695) — con una
  versión más vieja, el programa ni siquiera llega a abrir, falla al instalar con un error de sintaxis.
  **Nota:** si la instalación de `PySide6` se queda sin avanzar (pasó una vez con 3.14 en noviembre),
  borra la carpeta `.venv` y vuelve a crearla con 3.15 o 3.13. Si no sabes qué versión tienes, abre una
  terminal (`PowerShell`) y escribe:
  ```
  python --version
  ```
  Si te muestra `Python 3.13.x`, `3.14.x` o `3.15.x`, estás bien. Si te muestra una versión más vieja
  (3.12 o anterior) o te da un error, instala una versión reciente desde
  [python.org](https://www.python.org/downloads/) (marca la casilla "Add Python to PATH" durante la
  instalación) — no hace falta desinstalar una versión vieja que ya tengas, Windows puede tener varias
  al mismo tiempo.

### 2.2. Ubicar la carpeta del proyecto

Todo el programa vive en una sola carpeta, llamada `BASTIUM CALCULOS`. Abre una terminal dentro de esa
carpeta (en el explorador de archivos de Windows, haz clic derecho dentro de la carpeta y elige "Abrir en
Terminal" o "Abrir ventana de PowerShell aquí").

### 2.3. Crear el entorno virtual (una sola vez)

Un "entorno virtual" es una carpeta especial (`.venv`) donde se instalan todos los programas auxiliares
que BASTIUM necesita, sin mezclarlos con el resto de tu computador. Si la carpeta `.venv` ya existe
dentro del proyecto, sáltate este paso. (Si abres el programa con `Iniciar BASTIUM.bat`, este paso y el
siguiente los hace el lanzador por ti; esta sección es para hacerlo a mano desde la terminal.)

```
python -m venv .venv
```

### 2.4. Instalar lo que BASTIUM necesita para funcionar

Con la terminal abierta en la carpeta del proyecto, escribe:

```
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Esto puede tardar unos minutos la primera vez — está descargando e instalando todas las piezas que
BASTIUM usa por dentro (el motor de la interfaz gráfica, la base de datos, etc.). El archivo
`requirements.txt` es la lista exacta de esas piezas; **no lo borres**, es necesario para poder instalar
o reinstalar el programa en cualquier momento.

### 2.5. Problema conocido: "rutas largas" en Windows

Si al instalar te aparece un error mencionando `Long Path` o `WinError`, es porque Windows por defecto no
permite rutas de archivo muy largas, y este proyecto vive dentro de una carpeta de OneDrive con una ruta
profunda. La solución (ya aplicada en esta máquina el 2026-07-15) es habilitar el soporte de rutas largas
de Windows:

1. Abre PowerShell **como Administrador**.
2. Ejecuta:
   ```
   New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name "LongPathsEnabled" -Value 1 -PropertyType DWord -Force
   ```
3. Vuelve a intentar el paso 2.4.

Si instalas BASTIUM en otro computador y te aparece este mismo error, repite estos 3 pasos ahí.

### 2.6. Verificar que todo quedó instalado correctamente (opcional, recomendado)

```
.venv\Scripts\python.exe -m pytest -q
```

Este comando corre todas las pruebas automáticas del programa. Si al final ves algo como
`1493 passed` (un número seguido de "passed", sin ningún "failed"; actualizado 2026-08-22 — el número
exacto sube con cada sprint nuevo, así que no te preocupes si no coincide exactamente), significa que
todo está instalado y funcionando correctamente. Lo que importa es que no aparezca ningún "failed". Si
ves errores, revisa la [sección 9](#9-preguntas-frecuentes-y-solución-de-problemas). Si el error es de
sintaxis (algo como `SyntaxError` mencionando corchetes `[T]` después de un nombre de función), revisá
primero la versión de Python del [paso 2.1](#21-qué-necesitas-tener-instalado-antes-de-empezar) — es el
síntoma típico de tener una versión anterior a la 3.12.

### 2.7. Actualizar a una versión nueva (si ya tenías BASTIUM instalado)

Si ya tenías el programa instalado en tu computador y quieres pasar a una versión más nueva —o si
alguien te comparte una copia y no sabes de qué tan atrás viene—, **no hace falta repetir la
instalación completa ni borrar nada**. Con la terminal abierta en la carpeta del proyecto:

```
git pull origin main
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

- `git pull origin main` trae el código más reciente. Si no clonaste el proyecto con Git sino que
  descargaste el ZIP desde GitHub, la alternativa es descargar el ZIP nuevo y reemplazar todos los
  archivos **excepto** tu `bastium.db` — ese archivo es tu base de datos con todos tus expedientes,
  no lo sobrescribas.
- El segundo comando instala cualquier pieza nueva que se haya agregado en sprints recientes (no
  afecta lo que ya tienes instalado).
- Al abrir el programa con el tercer comando, **no necesitas correr ningún script de migración a
  mano**: `main.py` revisa automáticamente tu `bastium.db` contra la estructura más reciente y le
  agrega lo que le falte (columnas, índices, valores legales), sin importar de qué sprint venga tu
  base ni si ya está al día — en ese caso simplemente no hace nada. Tus datos capturados
  (expedientes, obligaciones, abonos) nunca se borran ni se sobrescriben en este proceso.
- **Si tu instalación es de hace varios meses, revisá también tu versión de Python** (paso
  [2.1](#21-qué-necesitas-tener-instalado-antes-de-empezar)) antes de actualizar — el requisito mínimo
  subió a Python 3.12 en algún punto del desarrollo (el código empezó a usar sintaxis que versiones
  más viejas no entienden). Si tu Python es anterior a 3.13, instalá una versión más nueva antes de
  correr `pip install -r requirements.txt`, o el segundo comando de arriba puede fallar o el programa
  puede no abrir después de actualizar.

Solo necesitas la instalación completa de la [sección 2.1 a 2.6](#2-instalación-paso-a-paso) si es
la primera vez que instalas BASTIUM en ese computador.

---

## 3. Cómo iniciar el programa

La forma más simple es haciendo **doble clic en `Iniciar BASTIUM.bat`**, en la carpeta raíz del
proyecto — no necesitas abrir ninguna terminal. Desde el Sprint 117 el lanzador se encarga solo de lo que
falte: si no existe el entorno virtual `.venv` lo crea, y si le faltan dependencias las instala (la
primera vez puede tardar varios minutos y necesita internet; no cierres la ventana negra). Si algo falla,
la ventana no se cierra sola: se queda abierta mostrando el mensaje de error para que lo puedas leer y,
si hace falta, compartirlo con la persona encargada de soporte.

Si prefieres usar la terminal (por ejemplo, para ver los mensajes mientras trabajas en el código),
con la terminal abierta en la carpeta del proyecto escribe:

```
.venv\Scripts\python.exe main.py
```

Cualquiera de las dos formas abre la misma ventana, titulada **"BASTIUM - Ecosistema de Liquidacion
Forense"**. Esa es la aplicación. Para cerrarla, simplemente cierra la ventana como cualquier programa
de Windows.

La primera vez que la abras, el programa crea automáticamente un archivo llamado `bastium.db` dentro de
la carpeta del proyecto — ahí es donde se guardan **todos** los expedientes, obligaciones y abonos que
captures. Ese archivo queda en tu computador; si lo borras, pierdes todos los datos capturados (no se
sube a internet ni se comparte con nadie).

---

## 4. Tour de la aplicación

BASTIUM tiene **5 pantallas**. Te mueves entre la mayoría automáticamente según lo que hagas; a la de
Configuraciones se entra con un botón del panel lateral de navegación (sidebar), siempre visible a la
izquierda de la ventana:

1. **Dashboard (Inicio)** — la pantalla con la que arranca el programa (Sprint 33). Muestra el total de
   expedientes y su conteo por área (en una tabla y, junto a ella, una gráfica de barras equivalente que
   combina con el tema claro u oscuro activo, Sprint 50), una tabla de **"Plazos próximos a vencer"**
   (obligaciones no pagadas cuya prescripción vence dentro de los próximos 90 días, o ya vencida — doble
   clic sobre una fila abre ese expediente), y una tabla de **"Actividad reciente"** con las últimas
   liquidaciones ejecutadas en cualquier expediente. El botón **"Ver todos los expedientes"** lleva a la
   Lista de Expedientes.

2. **Lista de Expedientes** — se abre desde el botón "Ver todos los expedientes" del Dashboard. Muestra
   una tabla con todos los expedientes que ya creaste (radicado, demandante, demandado, área, y botones de
   **Editar** y **Eliminar** por fila) y un botón **"Nuevo expediente"**. Si haces doble clic sobre una
   fila, entras al detalle de ese expediente.

3. **Detalle de Expediente** — se abre al hacer doble clic en un expediente de la lista o de la tabla de
   alertas del Dashboard. Aquí ves dos tablas lado a lado: **Obligaciones** (las deudas del expediente) y
   **Abonos** (los pagos hechos), cada una con su botón de "Agregar" y, por fila, botones **Editar** y
   **Eliminar** (ver [sección 5.16](#516-editar-o-eliminar-una-obligación-o-un-abono)). Abajo hay un botón
   grande **"Liquidar"**.

4. **Resultado de Liquidación** — se abre automáticamente después de presionar "Liquidar". Muestra una
   tabla con el detalle día por día de cómo se acumuló el interés, y al final tres totales: interés
   acumulado, pagos aplicados y saldo final.

5. **⚙ Configuraciones** — pantalla con tres secciones, elegibles desde un submenú lateral propio:
   **Parámetros** (tasas, topes, plazos e indicadores históricos legales), **Apariencia** (el interruptor
   de modo oscuro/claro) y **Restablecer** (borra todos los expedientes y los parámetros legales que hayas
   cargado tú mismo, con backup automático previo). Se abre desde el botón **"⚙ Configuraciones"** del
   panel lateral de navegación, disponible siempre, sin importar en qué otra pantalla estés, y entra
   mostrando Parámetros por defecto.
   Ver [sección 5.14](#514-editar-tasas-y-topes-legales-configuraciones--parámetros) para el detalle
   completo de Parámetros.

A la izquierda de la ventana hay un panel lateral de navegación fijo (sidebar, Sprint 50 — reemplazó la
barra superior de versiones anteriores del programa) con tres botones, dentro de un divisor que deja el
resto del espacio para la pantalla actual; encima de esa pantalla, un texto de "breadcrumb" muestra en
qué expediente y pantalla estás parado en cada momento (por ejemplo, "Expedientes › Radicado
2026-00123 › Liquidación", o "Configuraciones › Apariencia"):

- **Volver** — regresa a la pantalla anterior (por ejemplo, de Resultado de Liquidación a Detalle de
  Expediente, y de ahí al Dashboard o a la Lista de Expedientes, según por dónde hayas entrado). Recuerda
  el orden exacto en que navegaste, no solo "la pantalla anterior en general". Está oculto cuando no hay a
  dónde volver (por ejemplo, recién abierto el programa). Atajo de teclado: **Alt+Izquierda** o
  **Retroceso (Backspace)**.
- **Inicio** — regresa directo al Dashboard sin importar en qué pantalla estés, y refresca sus datos.
  Está oculto cuando ya estás en el Dashboard. Atajo de teclado: **Ctrl+Inicio**.
- **Configuraciones** (Sprint 66 — antes se llamaba "Parámetros") — siempre visible, en cualquier
  pantalla; te lleva a la pantalla de Configuraciones (ver punto 5 arriba), que abre mostrando la sección
  Parámetros. Un submenú propio, dentro de esa misma pantalla, permite cambiar a las secciones Apariencia o
  Restablecer sin volver a pasar por este botón. Se resalta con el color de marca de BASTIUM mientras estás
  dentro de esa pantalla, para que sea evidente cuál tienes abierta.

En los formularios (Nuevo expediente, Agregar obligación, Agregar abono, Agregar evento contractual,
Agregar valor de parámetro): **Ctrl+S** guarda y cierra el formulario (equivale a hacer clic en
"Guardar"), y **Esc** lo cierra sin guardar nada.

Los 4 formularios principales de captura — **Agregar obligación**, **Nuevo expediente**, **Agregar
abono** y **Agregar valor de parámetro** (sección "Parámetros" de "⚙ Configuraciones") — muestran un ícono
**ⓘ** junto a cada
campo que no se explica solo; pasa el mouse por encima para ver una explicación corta, con un ejemplo
concreto cuando aplica. Además, los 7 diálogos de formulario del programa (agregar/editar Obligación,
Expediente, Abono, Parámetro, Evento contractual, Descuento laboral, y el historial de un Parámetro) se
pueden minimizar, maximizar y redimensionar arrastrando sus bordes, igual que cualquier otra ventana de
Windows — no quedan fijos a un tamaño único. Las ventanas de confirmación (ej. "¿Eliminar esta
obligación?") son mensajes simples y no tienen esos controles.

---

## 5. Cómo usar cada función, paso a paso

### 5.1. Crear un expediente nuevo

1. Abre el programa (ver [sección 3](#3-cómo-iniciar-el-programa)).
2. En la pantalla de Lista de Expedientes, haz clic en el botón **"Nuevo expediente"**.
3. Se abre una ventana con un formulario. Llena estos campos:
   - **Radicado**: el número o referencia interna del caso (ej. `2026-00123`). Es obligatorio.
   - **Demandante**: nombre de quien reclama.
   - **Demandado**: nombre de quien debe.
   - **Área del derecho**: elige **"Civil / Familia"**, **"Comercial"**, **"Sancionatorio"**,
     **"Honorarios / Litigio"**, **"Laboral"** o **"Tributario"** (las seis opciones calculan de verdad
     hoy, ver [sección 6](#6-áreas-del-derecho-cuáles-funcionan-hoy)). Si eliges Comercial, Sancionatorio,
     Honorarios, Laboral o Tributario, el formulario de "Agregar obligación" muestra campos adicionales —
     ver [sección 5.7](#57-agregar-una-obligación-comercial),
     [5.9](#59-agregar-una-obligación-sancionatoria),
     [5.10](#510-agregar-una-obligación-de-honorarios--litigio),
     [5.11](#511-agregar-una-obligación-laboral-y-liquidar-un-contrato-terminado) o
     [5.15](#515-agregar-una-obligación-tributaria) según el área.
   - **Tipo de proceso** (opcional, desde el Sprint 105): después de elegir el área, el combo muestra
     solo los tipos de proceso del catálogo del despacho para esa área (por ejemplo, en Civil/Comercial:
     Ejecutivo, Declarativo, Divisorio o Insolvencia; en Familia: Ejecutivo de alimentos o Adjudicación
     judicial de apoyos; en Laboral: Ordinario laboral). Debajo aparece la pregunta orientadora del
     despacho y la descripción del proceso elegido. Es informativo: **no cambia ningún cálculo**. Honorarios
     y Tributario no tienen tipos en el catálogo y el combo queda deshabilitado.
   - **Juzgado**: opcional, el juzgado donde está el proceso, si aplica.
   - **Fecha de corte**: la fecha hasta la cual se va a calcular el interés (normalmente, hoy o la fecha
     en que se necesita presentar la liquidación).
   - **Título ejecutivo (opcional)**, desde el Sprint 106: marca la casilla del grupo para capturar, una sola
     vez por expediente, los datos del título que se ejecuta: tipo (Sentencia, Acta, Laudo, Resolución u
     Otro), número o identificador, fechas de expedición, ejecutoria y exigibilidad, si es primera copia que
     presta mérito ejecutivo, y el término de prescripción en años. El programa muestra en vivo la **fecha
     límite de prescripción** (exigibilidad + término; si cae en día inhábil, pasa al siguiente hábil). Las
     obligaciones nuevas del expediente usan la fecha de exigibilidad como fecha por defecto (la puedes
     cambiar). Si desmarcas el grupo al editar, se borran los datos del título.
4. Haz clic en **"Guardar"**.
5. El expediente aparece ahora en la tabla de la Lista de Expedientes.

Si dejas el Radicado vacío, el programa te avisa "Datos incompletos" y no te deja guardar hasta que lo
llenes.

### 5.2. Abrir un expediente existente

En la Lista de Expedientes, haz **doble clic** sobre la fila del expediente que quieres abrir. Se abre la
pantalla de Detalle de ese expediente.

**Nota sobre el tamaño de la ventana (Sprint 72):** el formulario "Agregar obligación" abre con las
secciones "Datos básicos" y "Tasas e intereses" una junto a la otra (2 columnas), no una debajo de la otra
como antes, y con un tamaño fijo que deja el botón "Guardar" siempre visible sin necesidad de agrandar la
ventana. Si el contenido de una sección no cabe en el ancho de la ventana (pasa sobre todo en Civil/
Familia, por el nombre largo de la casilla "Interés sobre capital ya indexado"), aparece una barra de
desplazamiento horizontal dentro de esa sección — es normal, desplázate hacia la derecha para ver el resto
de los campos.

### 5.3. Agregar una obligación puntual (una deuda de una sola vez)

Usa este tipo cuando la deuda es un monto único con una sola fecha (ej. "gastos médicos de una vez").

1. Dentro del Detalle de un expediente, haz clic en **"Agregar obligación"** (en el recuadro de la
   izquierda, "Obligaciones").
2. En **Tipo**, deja seleccionado **"Puntual"**.
3. Llena:
   - **Categoría**: elige de la lista (ej. "Dano emergente", "Cuota alimentaria", "Danos morales", etc. —
     ver la lista completa en la [sección 7](#7-valores-legales-y-parámetros-dónde-están-y-cómo-consultarlos-o-cambiarlos)).
   - **Concepto**: una descripción corta (ej. "Gastos médicos de urgencia").
   - **Valor**: el monto de la deuda en pesos, con decimales si aplica (ej. `427900.00`).
   - **Tasa efectiva anual (%)**: la tasa de interés anual, en porcentaje. Por defecto ya viene puesto
     `6.00` (el 6% anual que ordena el Artículo 1617 del Código Civil), pero puedes cambiarlo si el caso
     tiene una tasa distinta pactada. **Desde el Sprint 61**: si lo dejas explícitamente en `0`, el
     programa usa automáticamente la tasa legal civil cargada en Parámetros bajo la clave
     `CIVIL_ANNUAL_RATE` (sin necesidad de tocar nada más) — no queda con 0% de interés real.
   - **Fecha de origen**: la fecha en que nació esa deuda (ej. la fecha de la factura o el hecho).
   - **Aplica indexación IPC**: marca esta casilla si la obligación debe corregirse monetariamente por
     inflación (indexación, Art. corrección monetaria) además del interés. Es una decisión del abogado
     caso por caso — no todas las obligaciones se indexan. Ver
     [sección 7.7](#77-indexación-ipc-corrección-monetaria) para el detalle de cómo se calcula.
   - **Interés sobre capital ya indexado**: marca esta casilla, además de "Aplica indexación IPC", si
     quieres el algoritmo "Suma Única" del PDF (pág. 21-22): primero se indexa el capital por IPC, y el
     interés del 6% se calcula sobre ese valor ya indexado, no sobre el capital histórico. Sin esta
     casilla, el interés se sigue calculando solo sobre el capital histórico (comportamiento anterior a
     este sprint). Ver [sección 7.7](#77-indexación-ipc-corrección-monetaria) para el detalle.
     **Con abonos (desde el Sprint 104):** si la obligación tiene "Suma Única" y abonos antes de la fecha de
     corte, el programa liquida **tramo a tramo**, como indicó el despacho (Art. 1653 C.C.): en cada abono
     indexa el capital desde el corte anterior, causa el interés del tramo con la tasa pura mensual
     0,48676 % (meses comerciales de 30 días), aplica el abono primero a costas, luego a intereses, luego a
     indexación y por último a capital, y el capital que queda es la base del tramo siguiente. Si la
     obligación tenía una tasa pactada distinta del 6 %, verás un aviso de que en este cálculo no se aplicó.
4. Haz clic en **"Guardar"**.

Si pones un valor negativo o cero, el programa te avisa "Datos inválidos" y no deja guardar.

**Fruto civil (beneficio dejado de percibir, desde el Sprint 100):** en un expediente Civil/Familia, elige la
categoría **"Fruto civil (beneficio dejado de percibir)"**. El formulario pide el **canon mensual** del bien
(por ejemplo, el arriendo de mercado), la **fecha de referencia** del canon (a qué fecha está expresado), el
**período de privación** (fecha inicial y final, ambas incluidas) y, opcional, el **gasto de conservación
mensual**. El programa calcula mes a mes el canon actualizado por IPC menos los gastos de conservación (Art.
964 C.C.), con prorrateo por días si el período empieza o termina a mitad de mes. Cada mes aparece como una
fila en el resultado y en el PDF/Word, y el resumen muestra "Fruto Civil Causado (Art. 964 C.C., sin
intereses)". **El fruto civil no genera intereses** (el despacho no lo ha confirmado) y si el período pasa de la
fecha de corte, solo se liquida hasta ese día, con un aviso.

Desde diciembre de 2026 el formulario del fruto civil también pide:
- **Posesión:** de **mala fe** (por defecto: los frutos se cuentan desde el inicio de la privación) o de **buena fe**
  (se cuentan desde la **fecha de contestación** de la demanda, que se vuelve obligatoria).
- **Descuento de equidad del 15 %:** cuando no se probaron gastos de conservación; no se puede combinar con un gasto
  de conservación.
- **Base de las costas:** el total de los frutos (por defecto), el derecho disputado o el derecho disputado más los
  frutos; en los dos últimos casos hay que escribir el **avalúo del derecho disputado**.
- **Expensas necesarias** (art. 965 C.C., siempre se abonan al poseedor): una por línea, así:
  `dd/mm/aaaa; monto; concepto (opcional)`, por ejemplo `01/03/2019; 100000; arreglo del techo`.
- **Mejoras útiles** (art. 966 C.C., solo aparecen en buena fe y se abonan las hechas antes de contestar la
  demanda): una por línea, así: `dd/mm/aaaa; valor de las obras; mayor valor venal (opcional); concepto (opcional)`.
  Con el **criterio de mejoras** eliges si se abona el valor de las obras (por defecto) o el mayor valor venal.
  Los montos se escriben sin separadores de miles (`100000`, no `100.000`). Si una línea está mal escrita, el
  formulario lo avisa al guardar.

Si usas alguna de estas opciones, al liquidar aparece un aviso que explica cómo se aplicó (desde qué fecha se
cuentan los frutos, el valor del descuento de equidad, la base de las costas y su valor, o las expensas y mejoras con
el saldo neto de los frutos, que es solo informativo y no se resta del total); el aviso también sale en
el PDF/Word. Además, al final de la tabla del fruto civil (y en el PDF/Word) aparecen como filas informativas el
**saldo neto de los frutos** (si hay expensas o mejoras) y la **base de las costas** (si no es el total de los
frutos): muestran la cifra en la descripción con importe 0,00, así que no cambian el saldo de capital. Con los valores
por defecto no aparece ningún aviso ni fila nueva.

### 5.4. Agregar una obligación recurrente (una cuota que se repite cada mes)

Usa este tipo para deudas que se pagan mes a mes (ej. cuota de alimentos mensual).

1. Igual que arriba, haz clic en **"Agregar obligación"**.
2. En **Tipo**, elige **"Recurrente"** — el formulario cambia y te pide otros campos:
   - **Categoría**, **Concepto**, **Valor** (el monto de CADA cuota mensual) y **Tasa efectiva anual (%)**
     — igual que en Puntual.
   - **Fecha de inicio (Recurrente)**: desde qué mes empieza a causarse la cuota.
   - **Día de pago (Recurrente)**: el día del mes en que vence cada cuota (ej. `5` = el día 5 de cada
     mes).
   - **Aplica indexación IPC**: igual que en obligaciones Puntuales (ver
     [sección 5.3](#53-agregar-una-obligación-puntual-una-deuda-de-una-sola-vez)), puedes marcar esta
     casilla para que la obligación se indexe por IPC. En Recurrente, cada cuota se indexa
     individualmente desde su propia fecha de vencimiento, no todas desde el inicio de la obligación —
     ver [sección 7.7](#77-indexación-ipc-corrección-monetaria) para el detalle.
   - **Interés sobre capital ya indexado**: marca esta casilla, además de "Aplica indexación IPC", si
     quieres el algoritmo "Suma Única" del PDF (pág. 21-22): primero se indexa el capital por IPC, y el
     interés del 6% se calcula sobre ese valor ya indexado, no sobre el capital histórico. Sin esta
     casilla, el interés se sigue calculando solo sobre el capital histórico (comportamiento anterior a
     este sprint). Ver [sección 7.7](#77-indexación-ipc-corrección-monetaria) para el detalle.
   - **Reajuste anual (Recurrente, Civil/Familia)**: solo visible en esta área. Elige **"SMMLV (Salario
     Mínimo)"** o **"IPC"** si la cuota debe reajustarse cada 1° de enero (ej. cuota alimentaria que la
     sentencia ordena actualizar con el salario mínimo o el IPC del año anterior — Art. 129 Ley
     1098/2006). Deja **"Ninguno"** si la cuota es de monto fijo todo el tiempo.
3. Haz clic en **"Guardar"**.
4. **Si elegiste un Reajuste anual (SMMLV/IPC), hay un paso más, obligatorio:** de vuelta en el Detalle
   del expediente, selecciona (clic) la fila de esta obligación en la tabla de Obligaciones, y haz clic
   en el botón **"Generar cuotas"** (junto a "Agregar obligación", visible en Civil/Familia y Comercial —
   las 2 áreas con obligaciones recurrentes por cuotas, desde el Sprint 75). Esto crea y guarda las cuotas
   mensuales reales, con el capital ya escalado cada enero — sin este paso, el campo "Reajuste anual"
   queda guardado pero **no tiene ningún efecto al liquidar**: la obligación se sigue calculando con el
   capital constante de siempre, como si "Reajuste anual" estuviera en "Ninguno". Si editas el valor, la
   tasa o el reajuste de una obligación que ya tiene cuotas generadas, o si la eliminas y la vuelves a
   crear, tienes que volver a hacer clic en "Generar cuotas" (es seguro repetirlo: no duplica cuotas ya
   generadas, solo las confirma). Con obligaciones recurrentes largas (varios años, decenas de cuotas)
   ves una ventana de progreso mientras se generan, sin que la ventana deje de responder.

Si "Reajuste anual" quedó en "Ninguno" y no le diste clic a "Generar cuotas", el programa sigue generando
automáticamente una cuota efímera por cada mes al liquidar (no persistida), desde la fecha de inicio hasta
la fecha de corte, con el mismo capital cada mes — comportamiento sin cambios. **Desde el Sprint 75**, sin
embargo, también puedes hacer clic en "Generar cuotas" con "Reajuste anual" en "Ninguno": esto crea y
guarda las cuotas reales igual (capital constante, sin escalar), lo que además habilita seleccionarlas en
la tabla para pagarlas por rango — ver [sección 5.5.1](#551-pagar-varias-cuotas-de-una-vez-selección-por-rango).

#### 5.4.1. Obligación recurrente con fechas fijas, no mensual (Sprint 73)

Usa esta variante cuando la deuda **no** se repite cada mes, sino en fechas puntuales del año — el ejemplo
típico es una cuota de vestuario que solo vence en junio, en diciembre, y en el cumpleaños del niño.

1. Igual que en la sección 5.4, elige **Tipo = "Recurrente"** en un expediente Civil/Familia.
2. En el campo nuevo **"Tipo de recurrencia"**, cambia de **"Mensual"** (el comportamiento de siempre) a
   **"Fechas anuales fijas"**. El campo "Día de pago" desaparece (no aplica a este tipo) y aparece el campo
   **"Fechas (MM-DD, separadas por coma)"**.
3. Escribe las fechas en formato mes-día, separadas por coma — ej. `06-15, 12-15, 03-22` para el 15 de
   junio, el 15 de diciembre y el 22 de marzo (el cumpleaños, en este ejemplo) de cada año.
4. Haz clic en **"Guardar"** y luego, igual que con el reajuste mensual, selecciona la obligación y haz
   clic en **"Generar cuotas"** — esto crea exactamente una cuota por cada fecha configurada, por cada año
   dentro del rango de la obligación (3 fechas = 3 cuotas por año, no 12).
5. El reajuste anual (SMMLV/IPC) es opcional para este tipo de obligación — actívalo solo si el título
   también ordena reajustar el monto de estas fechas fijas cada enero.

**Nota importante sobre el cumpleaños:** el programa **no** deriva el cumpleaños automáticamente a partir
de la fecha de nacimiento del beneficiario (sección 5.4.2) — esa derivación automática sigue sin
implementarse (ver `Pendientes.md`, Sprint 74). Escribe la fecha del cumpleaños a mano en la lista de
fechas MM-DD, igual que las demás.

#### 5.4.2. Beneficiario de la cuota alimentaria y vigencia automática (Sprint 74)

En un expediente **Civil/Familia**, cualquier obligación (Puntual o Recurrente) trae un recuadro adicional
**"Beneficiario de la obligación (para calcular vigencia automática)"**, debajo de "Datos básicos" —
desmarcado por defecto, porque capturarlo es opcional y no cambia nada de lo que ya tenías guardado si no
lo usas.

1. Marca la casilla del recuadro para activarlo. Aparecen los campos:
   - **El beneficiario es el/la demandante**: márcala si quien recibe los alimentos es la misma parte
     demandante del expediente, en vez de otra persona (ej. un hijo menor).
   - **Tipo de beneficiario**: elige entre **Niño (sin discapacidad)**, **Niño con discapacidad**,
     **Cónyuge**, **Padres**, u **Otro (donante, abuelos, etc.)** — los campos siguientes cambian según esta
     respuesta, como un árbol de decisión.
   - **Nombre del beneficiario** y **Fecha de nacimiento**.
   - Si el tipo es **Niño**, aparece **"Estudia una carrera profesional/técnica/tecnológica"**.
   - Si el tipo es **Niño con discapacidad**, aparece **"La discapacidad es permanente"**.
   - **Relación con el demandante (opcional)**: texto libre, solo para referencia (ej. "hijo", "cónyuge").
2. Debajo de todo, **"Vigencia calculada"** muestra en vivo el resultado del cálculo automático mientras
   completas el formulario.
3. Haz clic en **"Guardar"** como siempre.

**Qué calcula automáticamente el programa, según el tipo elegido:**

- **Niño (sin discapacidad):** la obligación deja de estar vigente al cumplir 18 años, o 25 si marcaste
  "Estudia". Para una obligación **Recurrente**, esto es más que informativo: el programa deja de generar
  cuotas nuevas automáticamente en cuanto el beneficiario supera esa edad — tanto al liquidar como al usar
  "Generar cuotas" (sección 5.4) — sin que tengas que fijar ninguna fecha de fin a mano.
- **Niño con discapacidad, marcada como permanente:** la obligación es vitalicia (nunca se corta por edad).
- **Cónyuge, Padres, Otro, o Niño con discapacidad SIN marcar como permanente:** el programa **no** calcula
  ninguna fecha de fin automática — "Vigencia calculada" te lo dice explícitamente ("no determinable
  automáticamente, requiere evaluación caso a caso"). El despacho confirmó (22/08/2026) que en estos casos
  la fecha de corte la debe fijar la autoridad, no el programa: para una obligación **Recurrente**, el
  recuadro muestra dos campos adicionales, **"La autoridad ya fijó la fecha de corte/exoneración"** (casilla)
  y **"Fecha de corte/exoneración"** — son **obligatorios** en este caso: si no marcas la casilla y eliges
  una fecha, "Guardar" rechaza el formulario con un aviso. Con la fecha proporcionada, la obligación deja de
  generar cuotas nuevas a partir de ahí, igual que el límite de edad de un niño. (Para una obligación
  **Puntual** no aplica: no genera cuotas periódicas que topar.)

Si editas una obligación que ya tiene un beneficiario guardado, el recuadro aparece precargado y marcado
(incluida la fecha de corte, si la habías proporcionado). Si desmarcas la casilla y guardas, el beneficiario
capturado se elimina (no queda un dato viejo dando vueltas sin que lo veas en el formulario). Si cambias el
tipo de beneficiario de uno que requería fecha de corte a uno que no (ej. de Cónyuge a Niño), la casilla de
fecha de corte se desmarca sola — no debe seguir aplicando en silencio a un tipo distinto.

### 5.5. Agregar un abono (registrar un pago)

1. Dentro del Detalle de un expediente, **selecciona primero la fila de la obligación** a la que se le
   va a abonar (haz clic sobre ella en la tabla de Obligaciones).
2. Haz clic en **"Agregar abono"** (en el recuadro de la derecha, "Abonos"). Si no seleccionaste una
   obligación primero, el programa te avisa "Selección requerida".
3. Llena:
   - **Fecha**: el día en que se hizo el pago.
   - **Monto**: cuánto se pagó.
   - **Referencia**: opcional, ej. número de consignación o comprobante.
4. Haz clic en **"Guardar"**.

Si el monto es cero o negativo, el programa avisa "Datos inválidos".

**Abono anticipado (desde el Sprint 131, bloque E):** si registras un abono con una fecha en la que todavía
no se debe nada (por ejemplo, antes del vencimiento de la primera cuota), el programa no lo deja como saldo a
favor sin usar: lo aplica a la cuota que vence después y, si sobra, a la siguiente, por orden de vencimiento
(Art. 1552 C.C.). Esa cuota aparece con menos capital y causa menos intereses, y el resultado muestra la alerta
"Pago anticipado imputado a la obligación más próxima". Ejemplo: abono de $300 el 10 de enero y cuotas de $1.000
el 1° de marzo y el 1° de abril → la cuota de marzo queda en $700. Si no hay ninguna cuota posterior, el abono
queda como saldo a favor del deudor. En cambio, si el abono llega cuando ya había deuda vencida y la cubre de
más, el excedente sigue quedando como **saldo a favor** y no rebaja las cuotas futuras (igual que antes).

**Cómo elegirlo en la obligación (desde el 08/12/2026):** en Civil/Familia y Comercial, el formulario de la
obligación trae en "Tasas e intereses" la lista **"Pago anticipado"**:
- *Imputar a la cuota más próxima* (por defecto): lo que se explica arriba.
- *Saldo a favor, aplicado en la fecha de vencimiento*: el abono queda como saldo a favor y se aplica cuando la
  cuota vence. El capital neto final es el mismo; cambia la alerta.

Y la casilla **"Mutuo con intereses pactados"**: márcala si es un préstamo con intereses remuneratorios. Un pago
anticipado puede perjudicar al acreedor (Art. 1554 y 2229 C.C.), así que el resultado agrega esa alerta y usted
decide. Las obligaciones creadas antes de esta fecha quedan con *Imputar* y la casilla sin marcar.

#### 5.5.1. Pagar varias cuotas de una vez (selección por rango)

**Desde el Sprint 75**, si un expediente de Civil/Familia o Comercial tiene una obligación Recurrente con
cuotas ya generadas (ver [sección 5.4](#54-agregar-una-obligación-recurrente-una-cuota-que-se-repite-cada-mes)),
puedes pagar varias cuotas consecutivas con un solo abono, en vez de repetir "Agregar abono" cuota por
cuota:

1. En la tabla de Obligaciones, selecciona un rango de filas consecutivas (clic en la primera cuota, luego
   Shift+clic en la última) — todas deben ser cuotas hijas de la misma obligación recurrente. El botón
   **"Pagar cuotas seleccionadas"** (junto a "Generar cuotas") se habilita solo cuando la selección
   cumple esa condición.
2. Haz clic en **"Pagar cuotas seleccionadas"**.
3. Ingresa el **Monto total** del pago y la **Fecha del pago**. El programa muestra automáticamente una
   vista previa: cuánto de ese monto le corresponde a cada cuota.
4. Haz clic en **"Ok"** para confirmar — esto crea un abono real por cada cuota tocada (los ves después en
   la tabla de Abonos, igual que si los hubieras cargado uno por uno).

**Cómo se reparte el pago (imputación en cascada):** el monto se aplica primero a la cuota **más
reciente**, cubriendo su capital antes que su interés; lo que sobra pasa a la cuota anterior, y así
sucesivamente hacia atrás en el tiempo. Ejemplo: cuotas de $150.000 mensuales, un abono de $500.000 el
1° de abril — cubre el capital completo de la cuota de abril, luego el capital **y** el interés de la
cuota de marzo, y de la cuota de febrero solo alcanza a cubrir el capital y una parte de sus intereses (el
resto de esos intereses queda debido, pero como el capital de febrero ya quedó pagado, no sigue generando
intereses nuevos). Si el monto ingresado no alcanza a cubrir por completo las cuotas seleccionadas, el
programa muestra cuánto sobra sin cubrir y no deja confirmar hasta que ajustes el monto o la selección.

La selección cuota-por-cuota de "Agregar abono" ([sección 5.5](#55-agregar-un-abono-registrar-un-pago))
sigue funcionando igual que siempre — el pago por rango es una forma más rápida de marcar varias cuotas a
la vez, no la reemplaza.

### 5.6. Liquidar el expediente y leer el resultado

1. Con al menos una obligación cargada, haz clic en el botón grande **"Liquidar"** al final de la
   pantalla de Detalle.
2. El programa calcula automáticamente y te lleva a la pantalla de Resultado de Liquidación, con:
   - Una **tabla** con una fila por cada evento (cada obligación causada, cada abono aplicado), mostrando
     fecha, concepto, capital base, tasa, interés, pago y saldo en ese punto del tiempo.
   - **Interés acumulado**: la suma total de intereses generados.
   - **Pagos aplicados**: la suma total de abonos que se descontaron.
   - **Saldo final**: lo que queda por pagar hoy (capital + interés pendiente, después de restar los
     abonos).

Si el expediente no tiene ninguna obligación cargada, el botón "Liquidar" te muestra el mensaje
"No se pudo liquidar" en vez de calcular.

**Cómo se ven las cifras (formato colombiano, desde el Sprint 131):** en la pantalla, el PDF y el Word los montos
se muestran con punto de miles, coma decimal y siempre dos decimales: `$1.500.000,00`. Los negativos llevan el signo
menos delante del símbolo: `−$1.500.000,00`. Los porcentajes llevan dos decimales, coma decimal y un espacio antes del
signo: `6,00 %`. Es solo presentación: las cifras calculadas no cambian (el redondeo a centavos sigue siendo hacia
arriba desde la mitad, ROUND_HALF_UP).

**Ver con/sin indexación (desde el Sprint 107):** en la pantalla de resultado hay una casilla **"Ver con/sin
indexación"** y un selector "Sin indexación IPC" / "Con indexación IPC". Al marcarla, el programa recalcula
el expediente completo en memoria con la indexación apagada o encendida, para comparar (por ejemplo, para un
análisis de sensibilidad o para explicarlo ante el juez). Mientras está activa verás el aviso **"VISTA DE
SENSIBILIDAD — NO ES LA LIQUIDACIÓN OFICIAL"** y los botones de PDF y Word quedan deshabilitados: solo se
exporta la liquidación oficial. Nada de lo que ves en esa vista se guarda: tus obligaciones y el historial
de auditoría no cambian. Desmarca la casilla para volver a la liquidación oficial. "Con indexación" activa la
indexación IPC pero respeta lo que cada obligación tenga guardado sobre "Suma Única".

**Aviso "no se suman" (desde el Sprint 131, bloque M):** en expedientes Laboral y Comercial, la vista muestra además
el aviso **"Indexación e intereses moratorios compensan el mismo fenómeno; no se suman salvo orden expresa de la
providencia."**: las dos vistas (con intereses moratorios o con indexación) son alternativas y no se deben sumar. El
aviso es el mismo con el selector en "Sin indexación IPC" o en "Con indexación IPC". No aparece en Civil con el
interés del 6 % ni en Comercial con pacto expreso de indexación, porque ahí el despacho confirmó que el 6 % se calcula
sobre el capital ya indexado (respuesta del 29/11/2026).

### 5.7. Agregar una obligación comercial

Cuando el expediente tiene **Área del derecho = Comercial**, el formulario de "Agregar obligación"
muestra varios campos adicionales, específicos de esta área — y dos más si la obligación está pactada en
dólares:

1. Dentro del Detalle de un expediente Comercial, haz clic en **"Agregar obligación"**.
2. Llena los campos comunes (Tipo, Categoría, Concepto, Valor, Tasa efectiva anual, Fecha de origen)
   igual que en Civil/Familia — ver [sección 5.3](#53-agregar-una-obligación-puntual-una-deuda-de-una-sola-vez).
   La "Tasa efectiva anual (%)" aquí representa la **tasa remuneratoria** pactada.
3. Llena además:
   - **Tasa moratoria anual (%)**: la tasa que aplica después de que la obligación vence y no se paga.
     Si no se pactó una distinta, la ley comercial (Art. 884 C.Co.) sugiere 1.5× el IBC vigente, pero el
     campo siempre se diligencia manualmente — no hay cálculo automático todavía (ver `Pendientes.md`,
     Sprint 5).
   - **Fecha de vencimiento**: la fecha en que la obligación se hace exigible. Para obligaciones
     **Puntuales**, antes de esta fecha se usa la tasa remuneratoria y después la moratoria. Para
     obligaciones **Recurrentes**, este split todavía no aplica por cuota — se usa la tasa moratoria
     durante todo el período (alcance reducido de este sprint, ver `Pendientes.md`, Sprint 2). El campo
     igual es obligatorio para ambos tipos.
   - **IBC vigente aplicable (%)**: el Interés Bancario Corriente certificado por la Superintendencia
     Financiera para la fecha del caso. Se usa únicamente para validar que ninguna de las dos tasas
     pactadas supere el tope legal de usura (1.5× este valor).
   - **Moneda**: "COP" por defecto. Si la obligación está pactada en dólares, elige "USD" — aparecen dos
     campos adicionales (ver punto 4).
4. Si elegiste **Moneda = USD**, los campos **"TRM aplicable"** y **"Fecha de referencia de la TRM"**
   son **opcionales** desde el Sprint 12 (corregido 2026-08-01): si los dejas vacíos, el programa consulta
   automáticamente la TRM certificada por la Superintendencia Financiera para la fecha real de cada
   evento (el capital, en la fecha de origen; cada abono, en su propia fecha de pago) — ver
   [sección 7.8](#78-trm-y-obligaciones-en-moneda-extranjera). Solo diligencia **"TRM aplicable"** si
   quieres forzar un valor fijo (por ejemplo, si no hay conexión a internet, o quieres reproducir una
   liquidación anterior a este sprint) — en ese caso ese valor se usa para todo, sin consultar nada
   automáticamente.
5. Haz clic en **"Guardar"**.

Si alguna tasa pactada (remuneratoria o moratoria) supera 1.5× el IBC que ingresaste, el programa **no**
rechaza la liquidación ni recorta la tasa silenciosamente: liquida con la tasa realmente pactada y agrega
un rubro adicional al final del resultado — "Sanción por usura (Art. 72 Ley 45/1990)" — que resta del
saldo el doble del exceso de interés cobrado frente al tope legal. Esa sanción puede dejar un saldo a
favor del deudor (número negativo) si es mayor que lo que aún se le debe.

**Anatocismo condicionado (Art. 886 C.Co.):** por defecto, el interés siempre es simple. Si tu caso
cumple una de las dos condiciones legales que permiten cobrar interés sobre interés, marca uno de estos
dos campos (nunca ambos a la vez):

- **"Demanda judicial (habilita anatocismo, Art. 886 C.Co.)"**: si ya existe una demanda judicial. La
  capitalización empieza automáticamente un año después de la fecha de vencimiento.
- **"¿Hay acuerdo posterior de capitalización?"** + **"Fecha del acuerdo posterior"**: si en cambio hay un
  acuerdo entre las partes para capitalizar intereses, marca esta casilla e ingresa la fecha del acuerdo.
  Esa fecha debe ser al menos un año posterior a la fecha de vencimiento — si ingresas una fecha más
  temprana, el programa no deja liquidar y muestra el motivo.

Cuando el anatocismo está activo, el capital se recalcula capitalizando los intereses vencidos cada año
(desde la fecha habilitante) hasta la fecha de corte de la liquidación — el interés generado antes de ese
punto sigue siendo simple. Estos dos campos solo aparecen para obligaciones **Puntuales** — el anatocismo
no aplica a obligaciones Recurrentes, porque estas no modelan una fecha de vencimiento individual por
cuota.

### 5.8. Exportar la liquidación a PDF o Word

Desde la pantalla de **Resultado de Liquidación** (después de hacer clic en "Liquidar"), al final hay dos
botones: **"Exportar a PDF"** y **"Exportar a Word"**.

1. Haz clic en el botón del formato que necesites.
2. Se abre un diálogo de "Guardar como" con un nombre sugerido (ej. `Liquidacion_2026-030.pdf`) — puedes
   cambiar el nombre y la carpeta antes de guardar.
3. El documento generado incluye, en este orden (desde el 02/12/2026, pedido del despacho):
   - el radicado, las partes y el juzgado (si se registraron);
   - **Datos de la liquidación:** fecha de corte, fecha de elaboración, movimientos liquidados, abonos
     aplicados y versión de BASTIUM;
   - **Resumen de la liquidación:** abonos aplicados, intereses generados, saldo final por rubro (capital,
     intereses, indexación, costas) y gran total adeudado, seguido del **total en letras** ("Ocho millones
     doscientos dieciocho mil seiscientos veintiséis pesos con 28/100 M/CTE ($8.218.626,28)");
   - **Gráfica "Cómo se llega al total adeudado":** capital + intereses + costas − abonos = total, cada
     barra con su valor;
   - **Gráfica "Composición del saldo final":** cuánto del total es capital, intereses y costas, con su
     porcentaje;
   - **Cronología** de cada movimiento: fecha, concepto, capital base, tasa, interés, indexación, pago y
     saldos después del movimiento. La tasa se imprime con seis decimales porque es **diaria**: un 6 %
     anual simple aparece como 0,016438 %;
   - **Detalle del cálculo de intereses por tramo:** desde, hasta, días, capital base, tasa e interés de
     cada período sin movimientos, con el total. Con tasa fija cada fila se comprueba a mano con capital
     × tasa diaria × días;
   - **Cómo se hizo el cálculo:** tramos, conversión de la tasa anual a diaria, redondeo, orden de
     imputación de los abonos, costas y prescripción;
   - **Fuentes de las tasas** (cuando la tasa viene de una certificación o un decreto) y la tabla de
     **Convenciones**, que explica cada columna.
4. Si el archivo no se pudo guardar (ej. ya está abierto en otro programa, o no tienes permiso de
   escritura en esa carpeta), el programa muestra el mensaje "No se pudo exportar" con el motivo, en vez
   de fallar sin explicación.

El documento Word tiene la misma información que el PDF y, desde el Sprint 108, el mismo criterio de
identidad visual de marca en sus tablas: encabezado de columnas en negro con texto crema, cuerpo con fondo
crema, bordes negros y la fila de totales (o el gran total, o la renta líquida gravable, según la tabla) en
borgoña y negrita — útil cuando necesitas editar el texto antes de presentarlo, sin perder la apariencia
oficial del documento.

**Membrete (desde el Sprint 122, 2026-11-23):** cada hoja del PDF y del Word lleva arriba a la izquierda el logo
oficial de BASTIUM con el lema "La ciencia de resolver lo complejo", pequeño y sobrio. En el Word va en el
encabezado de página, así que puedes quitarlo o cambiarlo desde Word (Insertar → Encabezado) si un documento
debe salir sin marca.

### 5.9. Agregar una obligación sancionatoria

Cuando el expediente tiene **Área del derecho = Sancionatorio**, el formulario de "Agregar obligación"
solo permite el tipo **Puntual** (una multa es un hecho único, no admite "Recurrente") y muestra un
campo adicional en vez del campo "Valor":

1. Dentro del Detalle de un expediente Sancionatorio, haz clic en **"Agregar obligación"**.
2. En **Categoría**, la única opción es "Multa sancionatoria (SMLMV/UVT)".
3. Llena:
   - **Concepto**: una descripción corta (ej. "Multa SIC", "Multa Policía Ambiental").
   - **Tasa efectiva anual (%)**: normalmente `0.00` — una multa sancionatoria por lo general no causa
     interés adicional sobre sí misma; déjalo en `0.00` salvo que el caso concreto sí lo requiera.
   - **Fecha de origen**: la fecha del hecho que originó la multa (ej. la fecha de la resolución
     sancionatoria).
   - **Cantidad SMLMV/UVT (Sancionatorio)**: cuántos Salarios Mínimos Legales Mensuales Vigentes o
     Unidades de Valor Tributario ordena la sanción (ej. `2` si la multa es de 2 SMLMV). El programa
     convierte automáticamente esa cantidad a pesos según la fecha del hecho.
4. Haz clic en **"Guardar"**. El campo "Valor" no aparece para esta área — el monto en pesos se calcula
   al liquidar, no al capturar el dato.

La conversión a pesos usa el SMLMV vigente en el año del hecho si la fecha de origen es **anterior al
2020-01-01**, y la UVT vigente en el año del hecho si es **igual o posterior** a esa fecha (tabla
histórica UVT 2006-2026, ver [sección 7.5](#75-conversión-smlmvuvt-para-multas-sancionatorias)). Si el
hecho es de un año para el que todavía no exista UVT publicada por la DIAN (por ejemplo, un año futuro
que la DIAN aún no ha fijado), el programa muestra el mensaje "UVT no disponible" en vez de arriesgar un
valor incorrecto.

### 5.10. Agregar una obligación de honorarios / litigio

Cuando el expediente tiene **Área del derecho = Honorarios / Litigio**, el formulario de "Agregar
obligación" también se limita al tipo **Puntual** y reemplaza el campo "Valor" por cuatro campos
propios de esta área:

1. Dentro del Detalle de un expediente de Honorarios, haz clic en **"Agregar obligación"**.
2. En **Categoría**, la única opción es "Honorarios profesionales (fijo + cuota litis)".
3. Llena:
   - **Concepto**: una descripción corta (ej. "Honorarios proceso ejecutivo").
   - **Tasa efectiva anual (%)**: normalmente `0.00`, salvo que se haya pactado interés adicional sobre
     los honorarios mismos.
   - **Fecha de origen**: la fecha en que se causa el cobro de honorarios.
   - **Honorarios fijos pactados**: la parte fija de la tarifa, en pesos (ej. `1000000.00`).
   - **% Cuota litis pactada**: el porcentaje adicional pactado sobre lo que el cliente efectivamente
     recupere (ej. `10.00` para 10%).
   - **Beneficio obtenido por el cliente**: el monto en pesos que el cliente recuperó o ganó en el
     proceso — es la base sobre la que se calculan tanto la cuota litis como los topes legales.
   - **% Costas judiciales (opcional)**: si el juez condenó en costas y quieres incluirlas como un evento
     de capital separado, ingresa aquí el porcentaje que corresponda (ej. `5.00`). Déjalo vacío si no
     aplica. Este campo (`costas_pct_manual`) es siempre el valor que usa el programa cuando se
     diligencia — es el porcentaje que efectivamente fijó el juez en el auto, **validado contra el rango
     legal permitido según la cuantía del proceso** (corregido 2026-08-01, ver
     [sección 7.6.1](#761-rango-legal-de-costas-manuales-por-cuantía)): 0%-10% en mínima cuantía (hasta 40
     SMMLV), 3%-7% en menor cuantía (40 a 150 SMMLV), 1%-5% en mayor cuantía (más de 150 SMMLV). Si el
     porcentaje que ingresaste no cabe en ese rango, el programa muestra "Costas fuera de rango" al hacer
     clic en "Liquidar" y no calcula nada — no lo recorta al límite más cercano. El motor de cálculo
     automático de costas por tabla de tarifas (Acuerdo PSAA16-10554/2016 del Consejo Superior de la
     Judicatura) ya existe internamente, pero por ahora solo se activa por los campos `costas_tipo_proceso`
     y `costas_instancia` a nivel de base de datos — todavía no hay campos de formulario en esta pantalla
     para diligenciarlos (ver [sección 8](#8-funciones-pendientes-o-en-desarrollo)).
4. Haz clic en **"Guardar"**.

Al liquidar, el programa valida automáticamente que la suma de honorarios fijos + cuota litis no exceda
el 50% del "Beneficio obtenido" (ver
[sección 7.6](#76-tope-de-honorarios-50-acumulado-del-beneficio-obtenido)). Si se excede, el programa
muestra el mensaje "Cuota litis excede el tope" al hacer clic en "Liquidar" y no calcula nada. Si
diligenciaste el porcentaje de costas, el resultado de la liquidación muestra las costas como un rubro
propio, **"Costas Procesales (no generan interés)"**, separado del capital de honorarios.

**Costas en cualquier área (desde el Sprint 79, 2026-11-19):** por respuesta del despacho, las costas procesales
**nunca generan intereses**, en ninguna área ni algoritmo (tampoco con "Suma Única"): se suman "en seco" al total.
Cuando registras un abono, el programa lo aplica **primero a las costas** y después a lo demás.

### 5.11. Agregar una obligación laboral y liquidar un contrato terminado

Cuando el expediente tiene **Área del derecho = Laboral**, el formulario de "Agregar obligación" cambia
de forma. El primer campo, **Categoría**, elige cuál de las dos formas de liquidar se aplica:

- **"Liquidación de contrato laboral"** (por defecto, descrita en esta sección): representa un contrato
  de trabajo completo que ya terminó, no una deuda puntual o una cuota recurrente — por eso el campo
  "Tipo" se oculta (siempre se guarda como Puntual) y la "Tasa efectiva anual (%)" tampoco aplica (se
  guarda en 0, sin mostrarse). El campo que en las demás áreas se llama "Fecha de origen (Puntual)" aquí
  se muestra como **"Fecha de inicio del contrato"**.
- **"Salarios y prestaciones dejadas de percibir (reintegro)"**: un caso completamente distinto —
  reconstruye lo que un trabajador habría devengado durante un período en que NO estuvo contratado
  (reintegro, salarios caídos), no el finiquito de un contrato — ver [sección
  5.11.1](#5111-salarios-y-prestaciones-dejadas-de-percibir-reintegro-o-salarios-caídos).

1. Dentro del Detalle de un expediente Laboral, haz clic en **"Agregar obligación"**.
2. Con la categoría "Liquidación de contrato laboral" seleccionada, llena:
   - **Concepto**: por ejemplo, "Liquidación de contrato — Juan Pérez".
   - **Valor**: el salario base mensual. Si el trabajo es doméstico por días o de jornada parcial y el
     salario se pactó por día trabajado (no como un valor mensual fijo), marca la casilla **"Salario
     pactado por día (trabajo doméstico por días/jornada parcial)"** en vez de llenar "Valor" directamente
     — aparecen dos campos nuevos, **"Salario diario"** y **"Días laborados por semana"** (1 a 7), y el
     programa calcula el salario base mensual equivalente automáticamente
     (`salario_diario × días_laborados_semana / 7 × 30`). El resultado de las prestaciones sociales es
     exactamente el mismo que si hubieras calculado el equivalente mensual a mano y lo hubieras digitado
     en "Valor" — la diferencia es solo de captura de datos, para no perder el rastro de auditoría de cómo
     se llegó a esa cifra. **Auxilio de transporte (desde el Sprint 96, 2026-11-19):** con salario pactado
     por día, el programa agrega el auxilio de transporte proporcional (auxilio mensual ÷ 30 × días
     laborados en el mes) si el salario mensual equivalente no supera 2 SMMLV, y lo incluye en la base de
     cesantías y prima, como indicó el despacho. Usa el valor del año de terminación del contrato (parámetro
     **AUXILIO_TRANSPORTE**, editable en "⚙ Configuraciones" → "Parámetros"). Si falta el valor de ese año,
     verás una alerta y la liquidación sigue sin auxilio. **Desde el 2026-12-08** el auxilio también se suma
     con **salario mensual** de hasta 2 SMMLV (mes completo, auxilio del año de terminación), siempre en
     cesantías, intereses a las cesantías y prima, nunca en vacaciones. En trabajo por días, el tope de
     2 SMMLV se compara con el salario devengado en el mes; si con el salario de tiempo completo (diario × 30)
     el resultado sería otro, verás la alerta "Auxilio calculado con base devengada en el mes. Existe una
     lectura alternativa por tiempo completo."
   - **Fecha de inicio del contrato**: el día en que empezó el contrato.
   - **Fecha de terminación de contrato**: el día en que el contrato terminó. A partir de esta fecha se
     calculan las prestaciones (todas se vuelven exigibles ese mismo día — es una liquidación final, no
     un contrato en curso) y, si hubo retardo en el pago, empieza a correr la indemnización moratoria del
     Art. 65 CST.
   - **Prestaciones pagadas** (casilla): si el empleador ya pagó la liquidación completa, marca esta
     casilla y llena **Fecha de pago real** con el día en que se pagó. Si no se ha pagado, deja la
     casilla sin marcar — el programa calculará la mora hasta la fecha de corte del expediente.
   - **Tipo de contrato**: Indefinido, Término fijo, u Obra o labor.
   - **Despido sin justa causa** (casilla): márcala si el contrato terminó por decisión unilateral del
     empleador sin justa causa comprobada — agrega la indemnización por despido injustificado (Art. 64
     CST) a la liquidación.
   - **Fecha de terminación pactada** (solo visible si el tipo de contrato es Término fijo u Obra o
     labor): el día en que se había pactado que terminaría el contrato — puede ser posterior a la fecha
     real de terminación, si hubo despido antes de cumplirse el plazo.
3. Haz clic en **"Guardar"**.
4. Haz clic en **"Liquidar"**. El resultado incluye: Cesantías, Intereses/Cesantías, Prima Junio, Prima
   Diciembre, Vacaciones y, si aplica, "Indemnización moratoria Art. 65 CST" y/o "Indemnización por despido
   injustificado Art. 64 CST" — los dos rubros son independientes entre sí y pueden aparecer juntos en el
   mismo expediente.

**Sobre la indemnización moratoria (Art. 65 CST):** si el pago se hizo (o el corte del expediente cae)
más de 720 días (24 meses) después de la terminación del contrato, el programa cambia automáticamente de
fase — hasta el día 720 cobra un día de salario por cada día de retardo; del día 721 en adelante, cobra
intereses sobre lo adeudado a la tasa de usura histórica certificada por la Superintendencia Financiera
(la misma serie de datos que usa el área Comercial). No hay nada que configurar manualmente para esto.

**Sobre la indemnización por despido injustificado (Art. 64 CST):** al marcar "Despido sin justa causa",
el programa calcula:
- **Contrato Indefinido**, salario menor a 10 SMMLV: 30 días de salario básico el primer año + 20 días
  por cada año subsiguiente (y fracción proporcional), si el contrato es posterior al 1° de enero de
  1991 (entrada en vigencia de la Ley 50 de 1990); 45 días el primer año + 15 días por cada año
  subsiguiente si es anterior a esa fecha. **Esta fecha de corte (1991-01-01) es una asunción del
  desarrollo pendiente de confirmación del despacho** — la plantilla original que trae los datos cita una
  fecha inconsistente ("27 de diciembre de 1992") para el mismo corte (ver Sprint 92 en
  `docs/plan/Pendientes.md` y `docs/despacho/Preguntas-Para-Abogado-Abiertas.md`).
- **Contrato a Término fijo u Obra o labor**: el valor de los salarios del tiempo que faltaba para
  cumplir el plazo pactado, con un piso de 15 días de salario cuando ese tiempo restante es menor.
- **Contrato Indefinido con salario igual o mayor a 10 SMMLV**: el programa **no calcula** la
  indemnización todavía — la fórmula exacta para este umbral no está confirmada por el despacho. En vez
  de arriesgar una cifra incorrecta, la liquidación sigue sin ese rubro y muestra una alerta explicando
  por qué.

Esta indemnización es un concepto legal distinto de la moratoria de arriba (compensa la terminación
injusta del contrato, no la mora en el pago de lo ya causado) y el software las trata como independientes:
puedes marcar una, la otra, o las dos a la vez, según lo que aplique al caso.

**Cotizaciones de seguridad social no pagadas (opcional):** si el caso incluye una reclamación de
aportes que el empleador nunca consignó, marca la casilla **"Incluir cotizaciones de seguridad social no
pagadas"** y elige el **Nivel de riesgo ARL** (I a V, según la actividad). El resultado agrega Pensión,
Salud, ARL (según el nivel elegido) y, si el salario base es de al menos 4 salarios mínimos, el Fondo de
Solidaridad Pensional (FSP). Pensión y salud usan la **tarifa del año en que se trabajó cada día**, no la
de la fecha de terminación: pensión 13,5 % (2003), 14,5 % (2004), 15 % (2005), 15,5 % (2006 y 2007) y
16 % desde 2008; salud 12 % hasta 2006 y 12,5 % desde 2007. Si el contrato empieza antes de 2003, esos
días no suman (no hay tarifa verificada) y la liquidación muestra el aviso **"Tarifa anterior a 2003
pendiente de carga"**. Por eso, en este cálculo, pensión y salud no dependen de los parámetros
`SS_PENSION_PCT` y `SS_SALUD_PCT` de la pantalla de parámetros. Si no marcas la casilla, el expediente se
liquida exactamente igual que antes (solo prestaciones sociales y, si aplica, la indemnización moratoria).

**Suspensiones e incapacidades (opcional, requiere la casilla anterior activada):** en el Detalle del
expediente, el grupo **"Eventos contractuales"** permite registrar suspensiones (huelga, licencia no
remunerada, disciplinaria) e incapacidades (común o laboral) del contrato. Una suspensión excluye el
aporte a ARL de esos días (Salud y Pensión se siguen cotizando). Una incapacidad muestra en la
liquidación el desglose completo de quién paga cada tramo de días (empleador, EPS o ARL, según las reglas
legales) — solo la porción a cargo del empleador se suma a la deuda del expediente. El valor diario de cada
tramo nunca es inferior al salario mínimo diario del año en que termina la incapacidad (Ley 100 de 1993,
art. 227): con un IBC de $1.000.000 y el SMMLV 2025 de $1.423.500, dos días de incapacidad común a cargo
del empleador suman $94.900,00 (1.423.500 / 30 × 2) y no $44.446,67.

**Ejemplo numérico completo:** un contrato con salario base de **$1.300.000** y **180 días trabajados**
liquida así (base de 360 días/año, 720 para vacaciones):
- Cesantías: `1.300.000 × 180 / 360 = $650.000`.
- Intereses a las cesantías (12% anual, prorrateado): `650.000 × 180 × 0,12 / 360 = $39.000`.
- Prima de junio y prima de diciembre (15 días por semestre cada una): `1.300.000 × 90 / 360 = $325.000`
  cada una.
- Vacaciones: `1.300.000 × 180 / 720 = $325.000`.
- Total de prestaciones (sin mora, sin seguridad social): `$1.664.000`.

**Horas extra (desde el Sprint 95, 2026-11-22):** en el Detalle de un expediente Laboral aparece el grupo
**"Horas extra"**. Con **"Agregar"** registras cada grupo de horas: concepto (**HED** diurna, **HEN** nocturna,
**HEFD** festiva diurna, **HEFN** festiva nocturna), fecha de causación, cantidad de horas y valor de la hora.
**Valor de la hora (desde el 2026-12-10):** puedes dejarlo vacío y el sistema lo calcula como salario del contrato ÷
horas mensuales de la Ley 2101 vigentes en la fecha de causación (235 desde el 15/07/2023, 230 desde el 15/07/2024,
220 desde el 15/07/2025 y 210 desde el 15/07/2026); la línea **"Hora sugerida"** muestra el valor y el divisor, y se
guardan todos los decimales. Si lo digitas, se usa lo digitado. Para fechas anteriores al 15/07/2023 no hay valor
sugerido: debes digitarlo (el divisor de esos años está pendiente de confirmar con el despacho). Ejemplo: salario
$3.000.000 y causación 10/08/2025 → $13.636,36 por hora (÷ 220); el 15/07/2026 → $14.285,71 (÷ 210).
El diálogo muestra el factor que aplica según la fecha; lo fija el sistema y no se digita ningún porcentaje
(desde el 2026-12-02). HED 1,25 y HEN 1,75 siempre; HEFD/HEFN salen del recargo festivo vigente
(`1 + recargo + 0,25` y `1 + recargo + 0,75`): 2,00/2,50 hasta el 30-jun-2025, 2,05/2,55 desde el 1-jul-2025,
2,15/2,65 desde el 1-jul-2026 y 2,25/2,75 desde el 1-jul-2027 (Ley 2466/2025; respuesta del despacho del 27/11/2026).
Las filas que guardaste antes con un porcentaje digitado se liquidan ahora con el factor del sistema. Si un período
cruza un 1 de julio, registra una fila por tramo. Las horas extra salen como
rubro propio en el resultado y en el PDF/Word. Además, desde el 2026-12-08 su **promedio mensual** (total de horas
extra del contrato ÷ meses del contrato) se suma al salario en la base de cesantías, intereses a las cesantías, prima
e indemnizaciones de los Arts. 64 y 65 CST; las filas de cesantías y prima lo muestran ("base: salario … + promedio de
horas extra …"). **No** entra en vacaciones (Art. 192 num. 1 CST) y la liquidación lo advierte con la alerta
"Vacaciones liquidadas sin horas extra (CST, art. 192, num. 1)". No hace falta marcar si son habituales: si están
registradas, entran (respuesta del despacho del 27/11/2026). Ejemplo: contrato del 01/01/2020 al 31/12/2020 con
salario $3.000.000 y 10 h HED a $10.000 → promedio $10.416,67; las prestaciones pasan de $7.860.000,00 a
$7.882.083,35 y las vacaciones siguen en $1.500.000,00. La fecha debe estar dentro del contrato.

**Qué NO calcula todavía esta área:** régimen pensional (IBL, densidad de semanas, tasa de reemplazo) —
ver [sección 8](#8-funciones-pendientes-o-en-desarrollo).

### 5.11.1. Salarios y prestaciones dejadas de percibir (reintegro o salarios caídos)

Esta categoría reconstruye el salario y las cuatro prestaciones sociales (cesantías, intereses a las
cesantías, primas, vacaciones) que un trabajador habría devengado durante un período en que **no estuvo
contratado** — típicamente un reintegro por despido declarado nulo, o el período de "salarios caídos".
No es un finiquito: no hay fecha de terminación de contrato ni mora del Art. 65 CST, porque no había
contrato vigente en ese período. Reutiliza el mismo motor de reajuste anual (IPC o SMMLV) que ya usan las
cuotas alimentarias de Civil/Familia, aplicado aquí al salario en vez de a una cuota.

1. Dentro del Detalle de un expediente Laboral, haz clic en **"Agregar obligación"**.
2. En **Categoría**, elige **"Salarios y prestaciones dejadas de percibir (reintegro)"**. El formulario
   cambia: aparece el combo **"Reajuste anual"** y desaparecen "Despido sin justa causa" y "Incluir
   cotizaciones de seguridad social no pagadas" (esta categoría no los admite — si el caso también
   necesita indemnización por despido injustificado o seguridad social no pagada, regístralos en una
   obligación separada con la categoría "Liquidación de contrato laboral").
3. Llena:
   - **Concepto**: por ejemplo, "Salarios y prestaciones dejadas de percibir — reintegro Juan Pérez".
   - **Valor**: el salario mensual al **inicio** del período (antes de cualquier reajuste).
   - **Fecha de inicio del periodo (DESDE)**: el primer día del período sin contrato.
   - **Fecha de fin del periodo (HASTA)**: el último día del período sin contrato.
   - **Reajuste anual**: "Ninguno" (el salario queda constante todo el período), "SMMLV (Salario
     Mínimo)" o "IPC (Índice de Precios al Consumidor)". El programa no impone cuál usar — el criterio
     de cuál índice aplica a cada tipo de proceso queda a tu juicio profesional (ver
     `docs/despacho/Preguntas-Para-Abogado-Abiertas.md`).
4. Haz clic en **"Guardar"** y luego en **"Liquidar"**.

**Cómo se calcula:** el período se parte en un bloque por cada **año calendario** que toca (el primer y
el último bloque pueden ser parciales, si el período no empieza el 1° de enero o no termina el 31 de
diciembre). El salario se reajusta el 1° de enero de cada año siguiente al de inicio, según el índice
elegido. Dentro de cada bloque se calcula, con los mismos divisores de un finiquito normal (360 días para
salario/cesantías/intereses/primas, 720 para vacaciones):

- **Salario dejado de percibir** del bloque = salario del bloque × (días del bloque / 30).
- **Cesantías**, **Intereses a las cesantías**, **Prima de junio + Prima de diciembre** y
  **Vacaciones**, con la misma fórmula que un finiquito normal (sección 5.11), aplicada a los días y al
  salario de ese bloque específico.

Todos los bloques se suman en un solo total ("GRAN TOTAL"). Los abonos que registres contra esta
obligación se restan de ese total, igual que en cualquier otra área.

**Ejemplo numérico (año calendario completo, salario $1.200.000, sin reajuste):**
- Salario dejado de percibir: `1.200.000 × 360 / 30 = $14.400.000` (12 meses).
- Cesantías: `1.200.000 × 360 / 360 = $1.200.000`.
- Intereses a las cesantías: `1.200.000 × 0,12 = $144.000`.
- Prima de junio + prima de diciembre: `600.000 + 600.000 = $1.200.000`.
- Vacaciones: `1.200.000 × 360 / 720 = $600.000`.
- Total del bloque: `$17.544.000`.

**Verificación de este cálculo:** la lógica de bloques anuales + reajuste + divisores 360/720 está
verificada con casos sintéticos calculados a mano en
`tests/services/test_salarios_dejados_de_percibir.py`, pero **no** está reconciliada línea por línea
contra la planilla real del despacho (el archivo de referencia no está disponible en el entorno donde se
desarrolló este sprint) — se recomienda un chequeo cruzado manual antes de confiar en este cálculo para un
caso real de reintegro o salarios caídos.

### 5.12. Editar o eliminar un expediente

En la Lista de Expedientes, cada fila tiene dos botones al final: **Editar** y **Eliminar**.

**Editar:**

1. Haz clic en el botón **"Editar"** de la fila del expediente que quieres modificar.
2. Se abre el mismo formulario que al crear un expediente, pero ya lleno con los datos actuales
   (radicado, demandante, demandado, área del derecho, juzgado y fecha de corte). Todos los campos se
   pueden cambiar, incluido el radicado.
3. Haz clic en **"Guardar"** para aplicar los cambios, o cierra la ventana sin guardar para descartarlos.

**Eliminar:**

Eliminar un expediente también borra **todas** sus obligaciones, abonos y registros de auditoría
asociados, de forma permanente — por eso el programa pide confirmación en dos pasos:

1. Haz clic en el botón **"Eliminar"** de la fila del expediente.
2. Aparece una ventana de advertencia preguntando si estás seguro; explica que se borrará el expediente
   junto con todos sus datos asociados y que la acción no se puede deshacer. Haz clic en **"Sí"** para
   continuar, o en "No" para cancelar sin borrar nada.
3. Si confirmaste, aparece una segunda ventana pidiéndote **escribir el radicado exacto** del expediente
   como confirmación adicional. Si lo que escribes no coincide exactamente con el radicado (o cierras esa
   ventana sin escribir nada), el programa avisa "Eliminación cancelada" y **no borra nada**.
4. Si el radicado coincide, el expediente se elimina de inmediato y desaparece de la tabla.

### 5.13. Ver el historial de auditoría y reconstruir una liquidación pasada

Cada vez que liquidas un expediente, el programa guarda automáticamente un
registro: quién lo hizo, cuándo, con qué área del derecho y con qué fecha de
corte. Esto queda visible en la pantalla de Detalle, debajo del botón
"Liquidar", en la sección **"Historial de auditoría"**.

1. Cada fila muestra: fecha y hora de ejecución, usuario del computador que
   liquidó, área del derecho, y fecha de corte usada.
2. Las liquidaciones más recientes aparecen primero.
3. Para volver a ver el resultado exacto de una liquidación anterior (aunque
   las tasas hayan cambiado desde entonces), haz **doble clic** en esa fila:
   el programa te lleva a la pantalla de Resultado de Liquidación mostrando
   ese cálculo tal como quedó guardado, sin recalcularlo.

El historial de auditoría es de solo lectura: no se puede editar ni borrar
una fila individualmente (solo desaparece si se elimina el expediente
completo, ver [sección 5.12](#512-editar-o-eliminar-un-expediente)).

### 5.14. Editar tasas y topes legales (Configuraciones → Parámetros)

> **Esta sección está escrita para ti si eres abogado junior o estudiante de Consultorio Jurídico y nunca
> has tocado esta pantalla.** No necesitas saber programar ni entender cómo está hecho el software por
> dentro. Lo único que necesitas es poder leer un título ejecutivo, una sentencia o una norma y saber
> **en qué fila de la tabla se traduce ese dato**. Eso es lo que te enseña esta sección: a convertir un
> "hecho del caso" (una fecha, una tasa, un plazo que aparece en el expediente o en la ley) en el "campo
> del software" correcto, sin adivinar.
>
> **⚠️ Por qué esto no es un detalle menor:** BASTIUM usa estos valores para calcular intereses, topes de
> usura, prescripciones y honorarios en la liquidación que después firma un abogado y se presenta ante un
> juez, un cliente o la contraparte. Si cargas un valor equivocado — una tasa que no corresponde, una fecha
> de vigencia mal escrita, un plazo de prescripción tomado de la norma incorrecta — el programa **no tiene
> forma de saber que te equivocaste**: va a calcular en silencio con el dato malo y va a entregar una
> liquidación incorrecta como si fuera correcta. Esa liquidación mal calculada no es solo "un error
> técnico" — es un error que firma el abogado responsable del caso, y puede generar **responsabilidad
> disciplinaria** frente al cliente, la contraparte o el juez. Por eso, cada vez que vayas a agregar o
> cambiar un valor en esta pantalla, dedica un minuto a confirmar contra la norma o el documento del
> expediente que el número, la fecha y la unidad son exactamente los correctos **antes** de hacer clic en
> "Guardar" — y si tienes dudas, pídele a un abogado con más experiencia que lo revise contigo antes de
> guardarlo.

Antes, si el multiplicador de usura, un tope de cuota litis, un plazo de prescripción o el valor del
SMLMV de un año nuevo cambiaban, había que pedirle a un programador que editara el código. Ya no: desde
la sección **"Parámetros"** de la pantalla **"⚙ Configuraciones"** cualquier abogado puede consultar y
agregar esos valores directamente.

**Dónde está:** haz clic en el botón **"⚙ Configuraciones"** del panel lateral de navegación (sidebar) —
está siempre visible, sin importar en qué pantalla estés (Lista de Expedientes, Detalle de Expediente o
Resultado de Liquidación), y entra mostrando la sección "Parámetros" por defecto. Si estás viendo la
sección "Apariencia", haz clic en **"Parámetros"** en el submenú de la izquierda.

**Qué muestra la tabla principal:** una fila por cada parámetro que el programa sabe manejar, con siete
columnas:

- **Categoría**: agrupa los parámetros en "Topes legales", "Plazos de prescripción y caducidad" o
  "Indicadores históricos".
- **Parámetro**: el nombre del valor (ej. "Multiplicador del tope de usura sobre el IBC", "Salario
  Mínimo Legal Mensual Vigente").
- **Valor vigente hoy**: el valor que el programa usaría si liquidara algo hoy mismo. Si dice
  "(sin dato)", es que todavía no se ha cargado ningún valor para ese parámetro (o ninguno aplica a la
  fecha de hoy). Si el parámetro tiene más de un valor histórico cargado, esta columna lo indica
  directamente con el texto "— Ver N valores históricos", para que sepas que hay más detrás del valor
  actual sin tener que adivinar que el doble clic (ver más abajo) existe.
- **Vigente desde**: la fecha desde la que rige ese valor vigente.
- **Vigente hasta**: la fecha hasta la que rige. Para el SMLMV, el índice IPC acumulado y la UVT — los
  tres parámetros que el gobierno fija año a año — esta columna calcula automáticamente el 31 de
  diciembre del año de "Vigente desde" y lo marca como "(calculado)", en vez de dejarla vacía. El IBC y
  la Tasa de Usura (los únicos dos con un rango de vigencia guardado explícitamente) muestran su fecha
  real. El resto de parámetros, que no tienen fecha de cierre, muestran "Indefinido".
- **Área**: el área o áreas del derecho a las que aplica ese parámetro (ej. "Civil / Familia,
  Comercial"), asignadas al agregar el valor. Para los valores de fábrica no se pueden cambiar después;
  para los que tú mismo agregaste, sí (ver "Editar y eliminar valores que tú mismo cargaste" más abajo).
- **Unidad**: la unidad de medida del valor (ej. "%", "COP", "meses", "índice"), también asignada al
  agregar el valor, con la misma regla: fija para los valores de fábrica, editable para los tuyos.

**Cómo traducir un "hecho del caso" a una fila de esta tabla:** lo primero que hay que entender es que
cada fila de la tabla **no es una variable de programación** — es la respuesta a una pregunta jurídica
concreta que tú, como abogado, ya sabes resolver leyendo el expediente o la norma. La tabla solo agrupa
esas respuestas en dos categorías que vas a usar constantemente:

- **"Topes legales"**: responde preguntas del tipo *"¿hasta qué tasa o qué porcentaje puedo cobrar sin
  incurrir en usura, sin superar el tope de cuota litis, sin exceder el interés civil legal?"*. Ejemplos
  reales de filas en esta categoría: "Multiplicador del tope de usura sobre el IBC" (Ley 45/1990, art. 72),
  "Tope de honorarios fijos + cuota litis (% del beneficio obtenido)" (Art. 35 Num. 4 Ley 1123/2007) y
  "Tasa de interés civil legal anual" (Art. 1617 Código Civil).
- **"Plazos de prescripción y caducidad"**: responde preguntas del tipo *"¿cuánto tiempo tiene el
  acreedor para cobrar esta obligación antes de que prescriba o caduque la acción?"*. Ejemplos reales:
  "Plazo de prescripción de la acción ejecutiva (meses)", "Plazo de prescripción de la acción ordinaria
  (meses)", "Plazo de prescripción de honorarios profesionales (meses)" y varias filas de prescripción y
  caducidad cambiaria (cheques, letras, pagarés — Arts. 789/790/791 C.Co.).

**Ejemplo completo — de la lectura del título ejecutivo al campo del software:** supón que estás
revisando un pagaré para cobro ejecutivo y necesitas saber si la acción ya prescribió. En el expediente
o en la norma encuentras el **hecho**: "la acción ejecutiva derivada de un título valor prescribe en 5
años" (el software la mide en meses: 60). Ese hecho jurídico **no se escribe en ningún campo de texto
libre** — se traduce así:

1. Vas a la tabla principal de esta pantalla y ubicas la fila cuya columna "Parámetro" dice
   **"Plazo de prescripción de la acción ejecutiva (meses)"**, dentro de la categoría "Plazos de
   prescripción y caducidad".
2. Si el valor que trae el sistema ya corresponde a lo que dice la norma vigente (60 meses), no tienes
   que hacer nada — el software ya lo aplica solo, tomando como referencia el campo **"Fecha de origen"**
   que tú cargaste al crear la obligación (ver [sección 5.3](#53-agregar-una-obligación-puntual-una-deuda-de-una-sola-vez)),
   es decir, el hecho de cuándo nació la deuda en el mundo real (la fecha de la factura, del pagaré o del
   hecho que la originó).
3. Si una reforma legal cambia ese plazo, o detectas que el valor cargado no corresponde a la norma
   aplicable a tu caso, ahí es donde usas **"+ Agregar valor nuevo"** (ver el paso a paso más abajo):
   eliges ese mismo parámetro en el desplegable, escribes el número correcto de meses en "Valor", y en
   "Vigente desde" la fecha desde la que rige ese plazo — nunca la fecha de tu obligación puntual, sino la
   fecha desde la que la norma nueva empezó a regir.

La misma lógica aplica para "Topes legales": si el título ejecutivo dice que se pactó una tasa de
interés (el hecho del caso que cargas en el campo **"Tasa efectiva anual (%)"** al crear la obligación,
ver [sección 5.3](#53-agregar-una-obligación-puntual-una-deuda-de-una-sola-vez)) y necesitas confirmar
que no es usuraria, esa tasa pactada no se compara a ojo — se valida contra la fila **"Multiplicador del
tope de usura sobre el IBC"** de esta pantalla, que el programa combina automáticamente con el Interés
Bancario Corriente vigente en la fecha de origen de la obligación para calcular el tope real en ese
momento.

> **⚠️ Antes de guardar cualquier valor nuevo, verifica tres cosas contra la fuente (la ley, el decreto o
> la certificación oficial), no de memoria:** (1) que elegiste la fila correcta — dos parámetros de
> prescripción cambiaria se parecen mucho en el nombre pero aplican a hechos distintos (prescripción
> cambiaria "directa" contra el obligado principal, no es lo mismo que "de regreso" del tenedor contra los
> endosantes); (2) que el número y la unidad son los que dice la norma (meses, no años; porcentaje, no
> veces); y (3) que la fecha de "Vigente desde" es la fecha real en la que ese valor empezó a regir, no la
> fecha en la que tú lo estás cargando en el sistema. Un solo dato mal cargado aquí no genera un error
> visible en pantalla — se propaga en silencio a **todas** las liquidaciones que se calculen después con
> ese parámetro, y es el abogado que firma la liquidación, no el software, quien responde por ese error.

**Cómo agregar un valor nuevo:**

1. Haz clic en el botón **"+ Agregar valor nuevo"**, encima de la tabla.
2. En el formulario que se abre, llena:
   - **Parámetro**: elige de la lista cuál de los valores legales estás actualizando.
   - **Valor**: el número nuevo (ej. `1.5` para el multiplicador de usura, o `1300000` para un SMLMV).
   - **Vigente desde**: la fecha a partir de la cual rige este valor (para SMLMV, IPC o UVT, lee la
     advertencia más abajo **antes** de guardar).
   - **Vigente hasta**: **solo aplica a dos parámetros** — el Interés Bancario Corriente (IBC, línea
     Consumo y Ordinario) y la Tasa de Usura de esa misma línea, dentro de "Indicadores históricos". El
     campo siempre está visible, pero para todos los demás parámetros aparece deshabilitado (en gris) con
     una nota explicando por qué: el valor rige desde "Vigente desde" hacia adelante, sin fecha de corte,
     hasta que se agregue un valor más nuevo.
   - **Área(s) del derecho**: una casilla de verificación por cada área (Civil / Familia, Comercial,
     Laboral, Sancionatorio, Honorarios / Litigio, Tributario) — marca una o varias, según a cuál(es)
     aplica este parámetro. El programa preselecciona la propuesta más probable en cuanto eliges el
     parámetro en el campo de arriba; puedes ajustarla antes de guardar. Para un valor que trae la app de
     fábrica, ya no se puede cambiar después de guardado; para uno que agregaste tú, sí puedes editarla
     después (ver "Editar y eliminar valores que tú mismo cargaste" más abajo).
   - **Unidad**: la unidad de medida del valor (ej. `%`, `COP`, `meses`, `índice`). Igual que el área, el
     programa la pre-rellena según el parámetro elegido y se puede ajustar antes de guardar, con la misma
     regla: fija para los valores de fábrica, editable después para los que agregaste tú.
   - **Usuario**: tu nombre o usuario, para que quede registrado quién hizo el cambio. Es obligatorio.
   - **Motivo (opcional)**: por qué se agrega este valor (ej. "Actualización SMLMV 2027, Decreto XXXX").
     No es obligatorio, pero se recomienda diligenciarlo — queda guardado para siempre junto con el valor.
3. Haz clic en **"Guardar"**.

> **⚠️ Importante — el SMLMV, el índice IPC acumulado y la UVT son estrictos con la fecha, y no avisan si
> te equivocas:**
>
> Los tres parámetros de "Indicadores históricos" marcados como series **anuales** — el **SMLMV**, el
> **índice IPC acumulado** y la **UVT** — solo quedan "vigentes" para un año si el campo **"Vigente desde" es
> exactamente el 1 de enero de ese año**. Por ejemplo, para cargar el SMLMV del 2027, "Vigente desde"
> tiene que ser `01/01/2027` — ni un día antes ni un día después, y tampoco sirve una fecha del 2026 con
> la idea de que "ya queda lista para cuando llegue el 2027".
>
> Si pones cualquier otra fecha (ej. `15/01/2027` o `01/01/2026` con la intención de que cubra el 2027),
> el programa **guarda el valor sin ningún mensaje de error**, pero ese valor nunca va a aparecer como
> "vigente" para ningún cálculo — la columna "Valor vigente hoy" seguirá mostrando el valor anterior (o
> "(sin dato)"), y cualquier liquidación que necesite ese SMLMV seguirá usando el año anterior, en
> silencio. Si cargaste un SMLMV o un IPC nuevo y no ves que cambie el "Valor vigente hoy", lo primero que
> hay que revisar es que "Vigente desde" haya quedado exactamente en el 1 de enero del año correcto —
> ábrelo con doble clic en la tabla para confirmar la fecha exacta con la que quedó guardado, y si está
> mal, simplemente agrega un valor nuevo con la fecha correcta (no hace falta ni se puede "corregir" la
> fila anterior).
>
> Esto **no** les pasa a los demás parámetros: los topes legales (usura, cuota litis, honorarios) y los
> plazos de prescripción/caducidad rigen desde cualquier fecha que pongas en "Vigente desde" hacia
> adelante, sin exigir que sea un 1 de enero. El IBC y la Tasa de Usura (los dos parámetros con "Vigente
> hasta") tampoco exigen una fecha exacta — rigen dentro del rango completo que hayas escrito entre
> "Vigente desde" y "Vigente hasta".

Si dejas el campo Usuario vacío, o escribes un valor que no es un número, el programa avisa "Datos
inválidos" y no deja guardar.

**Los valores de fábrica nunca se editan ni se borran — solo se agregan:** cuando cambias un valor legal
que trae la app de fábrica, no estás corrigiendo la fila anterior, estás agregando una fila nueva. La fila
vieja se queda intacta para siempre, para que cualquier liquidación calculada en el pasado (ver
[sección 5.13](#513-ver-el-historial-de-auditoría-y-reconstruir-una-liquidación-pasada)) se pueda
reconstruir exactamente con el valor que estaba vigente en ese momento, no con el valor de hoy. Los
valores que tú mismo agregas sí puedes editarlos o eliminarlos después (ver más abajo) — la protección de
"solo agregar" aplica exclusivamente a los valores de fábrica. Para ver el historial completo de un
parámetro (todos los valores que ha tenido, con su fecha de vigencia, quién lo agregó y el motivo), haz
**doble clic** sobre su fila en la tabla principal.

**Caso especial: el índice IPC acumulado.** Es el único de los parámetros cuyo valor se calcula con una
fórmula, a partir de la variación % anual del IPC (índice = índice del año anterior × (1 + variación
anual / 100)). Al abrir su historial con doble clic, la tabla muestra una columna extra, **"Variación
anual (%)"**, con el dato crudo de cada año junto al índice ya calculado, más una nota al pie con la
fórmula completa y su fuente.

**Modo oscuro / claro (Sprint 50, movido a Apariencia en el Sprint 66):** el interruptor **"Modo oscuro"**
ya no vive en esta pantalla — se movió a la sección **"Apariencia"** de "⚙ Configuraciones" (haz clic en
**"Apariencia"** en el submenú de la izquierda). Márcalo para cambiar toda la aplicación a un tema oscuro
(incluida la gráfica del Dashboard, que recalcula sus colores para seguir siendo legible), o desmárcalo
para volver al tema claro de siempre — el cambio se aplica de inmediato, sin reiniciar el programa, y
queda recordado para la próxima vez que abras BASTIUM.

**Restablecer datos de fábrica (Configuraciones → Restablecer):** borra TODOS los expedientes,
obligaciones, abonos, eventos, descuentos y los parámetros legales que hayas cargado tú mismo — los
parámetros de sistema no se tocan y el tema vuelve a claro. Antes de borrar se crea automáticamente una
copia de seguridad en la carpeta `backups/`. Pide escribir "RESTABLECER" para confirmar; no hay papelera
ni deshacer, solo restaurar el backup manualmente si te equivocas. Con historiales grandes (meses o años de
expedientes), la copia y el borrado pueden tardar unos segundos — mientras corren, ves una ventana de
progreso y el botón queda deshabilitado; el programa no se congela ni parece colgado.

**Editar y eliminar valores que tú mismo cargaste:** dentro del historial de una clave (doble clic sobre
su fila en la tabla), cada valor que tú hayas agregado tiene sus propios botones "Editar" y "Eliminar" —
los valores que trae la app de fábrica no los tienen, para que nunca se puedan tocar por accidente.
Editar permite cambiar el valor, las fechas de vigencia, las áreas del derecho, la unidad, el usuario y el
motivo (no la clave del parámetro); eliminar borra el valor definitivamente, sin papelera.

**Vigente hasta / Indefinido:** al agregar un valor nuevo, el campo "Vigente hasta" ahora explica por qué
está deshabilitado cuando no aplica — solo los parámetros de "rango cerrado" (ej. tramos históricos de
IBC/usura) piden una fecha de fin real; el resto queda vigente indefinidamente hasta que cargues un valor
nuevo.

**Unidad:** ahora es un desplegable con las unidades ya usadas (%, COP, meses, índice, veces, puntos); si
ninguna aplica, elige "Otros..." para escribir la que corresponda.

### 5.15. Agregar una obligación tributaria

Cuando el expediente tiene **Área del derecho = Tributario**, el formulario de "Agregar obligación"
oculta el campo "Tipo" (toda obligación tributaria se guarda como Puntual — un impuesto o una sanción es
un hecho único, no una cuota que se repite cada mes) y la "Tasa efectiva anual (%)" tampoco aplica (el
interés de esta área nunca se pacta manualmente, ver más abajo). En su lugar, el campo **Categoría**
ofrece 5 opciones, y cada una muestra sus propios campos:

1. Dentro del Detalle de un expediente Tributario, haz clic en **"Agregar obligación"**.
2. En **Categoría**, elige una de las 5 opciones:
   - **Impuesto a cargo**: el impuesto ya determinado (por la DIAN o por el propio contribuyente). Llena
     **Concepto**, **Fecha de origen** (la fecha del hecho que genera el cobro) y **Valor** (el monto del
     impuesto en pesos). El programa no calcula una tarifa sobre una base gravable — el valor que
     ingreses aquí ya es el impuesto determinado.
   - **Sanción por extemporaneidad**: la multa por declarar o pagar tarde. Llena **Concepto**, **Fecha de
     origen**, **Base de la sanción (impuesto a cargo o diferencia)** (el monto en pesos sobre el que se
     calcula el 5% mensual) y **Meses o fracción de atraso (extemporaneidad)** (cuántos meses de atraso
     hubo; cualquier fracción de mes se cobra como un mes completo).
   - **Sanción por inexactitud**: la multa por declarar un valor distinto al que correspondía. Llena
     **Concepto**, **Fecha de origen** y **Base de la sanción (impuesto a cargo o diferencia)** (la
     diferencia entre lo declarado y lo que se determinó). Si el contribuyente omitió activos o incluyó
     pasivos inexistentes, marca la casilla **"Agravada (omisión de activos o pasivos inexistentes)"** —
     la sanción sube de 160% a 200% de esa diferencia.
   - **Sanción por error aritmético**: la multa por un error de cálculo en la declaración. Llena
     **Concepto**, **Fecha de origen** y **Base de la sanción (impuesto a cargo o diferencia)** (la
     diferencia generada por el error).
   - **Depuración de renta líquida gravable**: el cálculo informativo de la base gravable de un período.
     Llena **Concepto**, **Fecha de origen** y los 5 campos de depuración, todos en pesos: **Ingresos
     brutos**, **Devoluciones/rebajas/descuentos**, **Costos**, **Deducciones** y **Rentas exentas**.
   - **Tipo de proceso** (opcional): elige **"Cobro coactivo de impuestos"** para que el programa muestre la
     prescripción de 5 años del art. 817 del E.T. y avise en el Dashboard antes de que venza. El término se
     cuenta desde la **Fecha de origen** de la obligación. Las interrupciones todavía no se capturan: si hubo
     mandamiento de pago, concordato o liquidación forzosa, el vencimiento real es posterior.
3. Haz clic en **"Guardar"**.

**El piso de 10 UVT:** al liquidar, ninguna de las tres sanciones (extemporaneidad, inexactitud, error
aritmético) puede quedar por debajo de 10 UVT del año del hecho — si el 5%, el 160%/200% o el 30%
calculado da un monto menor a esas 10 UVT, el programa cobra 10 UVT en su lugar. Este piso se aplica
automáticamente; no hay nada que marcar en el formulario para activarlo.

**La renta líquida gravable no es una deuda:** a diferencia del impuesto a cargo y las tres sanciones, la
obligación "Depuración de renta líquida gravable" no se suma al saldo de la liquidación — es informativa,
y el resultado la muestra en un bloque aparte. Un expediente tributario admite como máximo una obligación
de este tipo (un solo período gravable por expediente); si intentas liquidar un expediente con dos, el
programa avisa el error en vez de calcular algo incorrecto.

**El interés es automático, nunca pactado:** a diferencia de Comercial (donde tú ingresas la tasa
remuneratoria y moratoria pactadas), en Tributario el interés moratorio del E.T. art. 635 (usura vigente
menos dos puntos, resuelta automáticamente por tramos históricos) se aplica solo al **impuesto a cargo**;
las sanciones nunca lo acumulan por sí solas — por eso el campo "Tasa efectiva anual (%)" ni siquiera
aparece en el formulario de esta área.

**Mora superior a 3 años (Art. 867-1 E.T., corregido 2026-08-01):** si al momento de liquidar han pasado
más de 3 años desde la fecha de origen de una obligación tributaria, el programa agrega automáticamente
una actualización por IPC, sin nada que marcar en el formulario:
- **Impuesto a cargo**: conserva el interés E.T. 635 de siempre y además se indexa por IPC — si la suma de
  ambos superaría lo que produciría la tasa de usura plena (sin el descuento de los 2 puntos) sobre el
  mismo capital y período, el programa recorta automáticamente la indexación para no pasarse de ese techo.
- **Sanciones**: no acumulan interés (nunca lo hicieron) y en su lugar se indexan por IPC — la corrección
  hace que esa indexación sí quede reflejada en el resultado a partir de los 3 años.

**Cada obligación se liquida por separado:** desde esta misma corrección, cada obligación tributaria del
expediente (el impuesto, cada sanción) corre en su propia liquidación aislada — es la única forma de que
una sanción no acumule interés mientras el impuesto sí lo hace. Esto significa que **cada abono queda
ligado a la obligación desde la que lo registraste** (seleccionas la fila de la obligación en la tabla y
haces clic en "Agregar abono", igual que en las demás áreas) y solo se aplica a esa obligación: ya no
existe un orden automático de "primero sanciones, luego intereses, luego impuesto" que reparta un mismo
abono entre varias obligaciones — si quieres pagar tanto una sanción como el impuesto, registra un abono
para cada una desde su propia fila.

**Imputación proporcional (desde el Sprint 84, Art. 804 E.T.):** dentro de una obligación tributaria, cada
abono se reparte **en proporción** a lo que se debe de cada concepto (impuesto e intereses) en la fecha del
pago, no "primero intereses" como en lo civil. Si hay costas, se pagan primero.

**Demanda ante lo contencioso administrativo (art. 634 par. 2 E.T., desde el 2026-12-08):** en el formulario de
la obligación tributaria marca **"Hay demanda ante lo contencioso administrativo"** y llena la fecha de admisión de la
demanda (obligatoria). La **fecha de notificación de la sentencia** y la **fecha de ejecutoria** (la de la constancia
secretarial; marca "Registrar" para llenarla) son opcionales. El programa muestra el mes 24 de la admisión y la fecha
de reanudación del interés:
- con fecha de ejecutoria: el día siguiente a la ejecutoria;
- sin ejecutoria pero con notificación: la estima (10 días hábiles de apelación desde la notificación más un día
  hábil) y la marca **"(ejecutoria estimada)"**;
- sin notificación ni ejecutoria: **"Suspensión en curso"**: el interés se liquida hasta el mes 24 y no vuelve a
  correr hasta la fecha de corte.

El interés moratorio corre hasta el mes 24 inclusive y **no corre** desde el día siguiente hasta la ejecutoria
inclusive. El resultado trae la alerta "Intereses suspendidos por el art. 634, par. 2 del E.T. desde (fecha) hasta
(fecha)". Ejemplo: admisión 05/03/2022 y notificación 10/03/2024 → ejecutoria estimada 26/03/2024, sin interés del
06/03 al 26/03 y vuelve a correr el 27/03; con constancia de ejecutoria del 20/03/2024, vuelve el 21/03. Antes del
2026-12-08 el programa reanudaba el interés 11 días después de la notificación; esa regla no está en la norma y se
quitó. El programa rechaza una notificación o ejecutoria sin fecha de admisión, y una ejecutoria anterior a la
notificación.

### 5.16. Editar o eliminar una obligación o un abono

Dentro del Detalle de un expediente, tanto la tabla de **Obligaciones** como la de **Abonos** tienen
columnas **Editar** y **Eliminar** por fila — el mismo patrón que ya usaban los Eventos contractuales del
área Laboral.

**Editar una obligación:**

1. Haz clic en el botón **"Editar"** de la fila de la obligación.
2. Se abre el mismo formulario que al agregarla (ver las secciones 5.3, 5.4, 5.7, 5.9, 5.10, 5.11 o 5.15
   según el área del expediente), ya lleno con los datos actuales.
3. Cambia lo que necesites y haz clic en **"Guardar"**.

**Eliminar una obligación:**

1. Haz clic en **"Eliminar"** en la fila de la obligación.
2. El programa pide confirmación: "¿Eliminar esta obligación? Esta acción no se puede deshacer." Si la
   obligación es una Recurrente con reajuste anual que ya generó cuotas mensuales (ver
   [sección 5.4](#54-agregar-una-obligación-recurrente-una-cuota-que-se-repite-cada-mes)), el mensaje
   además avisa cuántas cuotas se eliminarán junto con ella.
3. Al confirmar, se elimina la obligación (y sus cuotas hijas, si las tenía) junto con todos sus abonos y
   eventos laborales asociados, de forma permanente.

**Editar o eliminar un abono:** igual que con las obligaciones — la tabla de Abonos tiene sus propios
botones **"Editar"** y **"Eliminar"** por fila. Eliminar pide confirmación ("¿Eliminar este abono? Esta
acción no se puede deshacer.") antes de borrar.

> Si haces clic en "Editar" o "Eliminar" sobre una fila que ya no existe (por ejemplo, porque acabas de
> eliminar la obligación a la que pertenecía y la tabla todavía no se había refrescado), el programa
> muestra el aviso "Registro ya no existe" en vez de un error técnico, y actualiza la tabla sola.

---

## 6. Áreas del derecho: cuáles funcionan hoy

Al crear un expediente, el campo "Área del derecho" muestra 6 opciones, y **las seis calculan de verdad
hoy**:

| Área | ¿Funciona? |
|---|---|
| Civil / Familia | ✅ Sí — interés del Art. 1617 C.C. (6% anual o la tasa que se pacte), sobre obligaciones puntuales y recurrentes, con abonos. |
| Comercial | ✅ Sí — Art. 884 C.Co., tasa remuneratoria antes del vencimiento y tasa moratoria después. Si alguna tasa supera el tope de usura (1.5× el IBC que ingreses), se liquida igual y se resta del saldo la sanción legal (doble del exceso cobrado). Ver [sección 5.7](#57-agregar-una-obligación-comercial). |
| Laboral | ✅ Sí — dos categorías: liquidación final (finiquito) de un contrato (cesantías, intereses a cesantías, prima, vacaciones, indemnización moratoria bifásica del Art. 65 CST, indemnización por despido injustificado del Art. 64 CST —ambas coexisten sin excluirse—, y opcionalmente cotizaciones de seguridad social —pensión, salud, ARL, FSP— más incapacidades y suspensiones contractuales; ver [sección 5.11](#511-agregar-una-obligación-laboral-y-liquidar-un-contrato-terminado)), o salarios y prestaciones dejadas de percibir con reajuste anual IPC/SMMLV para un período sin contrato vigente (reintegro/salarios caídos; ver [sección 5.11.1](#5111-salarios-y-prestaciones-dejadas-de-percibir-reintegro-o-salarios-caídos)). |
| Sancionatorio | ✅ Sí — multas en SMLMV o UVT (Ley 1955/2019 art. 49): SMLMV para hechos anteriores al 2020-01-01, UVT (tabla histórica 2006-2026) desde esa fecha en adelante. Ver [sección 5.9](#59-agregar-una-obligación-sancionatoria). |
| Honorarios / Litigio | ✅ Sí — honorarios profesionales y cuota litis, validando el tope único del 50% acumulado del beneficio obtenido; las costas judiciales se ingresan como un porcentaje manual (el que haya fijado el juez en el auto). Ver [sección 5.10](#510-agregar-una-obligación-de-honorarios--litigio). |
| Tributario | ✅ Sí — impuesto a cargo (interés E.T. 635), sanciones por extemporaneidad/inexactitud/error aritmético (con piso de 10 UVT), actualización IPC adicional para mora superior a 3 años (Art. 867-1 E.T.), y depuración de Renta Líquida Gravable informativa. Cada obligación liquida y recibe abonos por separado. Ver [sección 5.15](#515-agregar-una-obligación-tributaria). |

Si en algún momento se intenta liquidar un área cuya lógica todavía no esté lista (ver
[sección 8](#8-funciones-pendientes-o-en-desarrollo)), el programa muestra el mensaje "Área no
implementada" en vez de calcular — nunca da un resultado numérico inventado o incorrecto.

---

## 7. Valores legales y parámetros: dónde están y cómo consultarlos o cambiarlos

Todos los valores fijos que usa el programa (tasas legales, categorías disponibles, áreas habilitadas)
están guardados en archivos de texto dentro del código, **no** escondidos ni cifrados. Aquí está
exactamente dónde encontrarlos y qué significa cada uno.

**Nota:** varios de los valores descritos abajo (el multiplicador de usura, los topes de cuota litis, los
plazos de prescripción/caducidad, la tasa civil legal, el descuento del interés moratorio tributario, y
las series de SMLMV/IPC/IBC-Usura) ya no requieren tocar código para cambiarse — se administran desde la
sección "Parámetros" de la pantalla **"⚙ Configuraciones"**, ver
[sección 5.14](#514-editar-tasas-y-topes-legales-configuraciones--parámetros).
Lo que sigue documenta además dónde vive cada valor por dentro, para quien programa.

### 7.1. Tasa de interés civil (6% anual, Art. 1617 C.C.)

- **Dónde se ve/edita en la app**: en el formulario de "Agregar obligación", el campo **"Tasa efectiva
  anual (%)"** viene pre-llenado con `6.00`, pero es editable por cada obligación — no hace falta tocar
  código para usar una tasa distinta en un caso puntual.
- **Dónde vive el valor por defecto en el código**: `app/views/obligaciones.py`, línea del campo
  `self.campo_tasa = QLineEdit("6.00")`.
- **Cómo se convierte esa tasa anual a diaria (desde el Sprint 76, 2026-11-19)**: con la fórmula **lineal
  simple** `i_diario = i_anual ÷ 365`, confirmada por el despacho para el interés civil del Art. 1617/2232 C.C.
  y las tasas pactadas sin capitalización (Civil/Familia, Honorarios y Comercial en modo IPC + interés civil).
  Usar una fórmula compuesta en deuda civil pura violaría la prohibición de anatocismo. Código:
  `app/engine/interest/rate_conversion.py`, `EffectiveRateConverter.annual_simple_to_daily`.
- **Ejemplo numérico completo**: con el 6% anual, `i_diario = 0,06 ÷ 365 ≈ 0,000164384` (0,0164% diario).
  Sobre **$10.000.000** durante **30 días**: `10.000.000 × 0,06 × 30 ÷ 365 = $49.315,07`, y eso es lo que muestra el
  programa.
- **Cómo se redondea el interés (desde el Sprint 131, bloque B):** el interés de cada tramo entre dos eventos (abono,
  cuota, cambio de tasa) se calcula con la tasa completa y se redondea **una sola vez por tramo**, a centavos
  (ROUND_HALF_UP), así que la liquidación se puede reproducir a mano o en una hoja de cálculo. Antes se redondeaba el
  interés de cada día (en el ejemplo anterior daba $49.315,20); por eso una liquidación hecha antes puede diferir en
  centavos, o en unos pesos si el capital es grande. Respuesta del despacho del 27/11/2026 (Sprint 118, pregunta 3).
- **Qué sigue con fórmula efectiva compuesta** (`(1 + i_anual)^(1/365) - 1`): las tasas comerciales pactadas
  del Art. 884 C.Co., la tasa de usura/IBC, la mora laboral, la DTF y Sancionatorio. Las tasas pactadas en
  Comercial están en confirmación con el despacho (Sprint 119, pregunta 5).
- **Validación con un caso real:** con la fórmula lineal y el redondeo una vez por tramo, el caso de prueba Radicado
  2224 da un Gran Total de **$8.002.495,51**; el Excel del despacho da **$7.999.230,14** (0,04 % de diferencia, porque
  el Excel aproxima el interés mes a mes con un 0,50 % fijo y redondea el reajuste del SMMLV). Antes de la fórmula
  lineal el programa daba $7.990.356,08, y con el redondeo diario anterior, $8.002.521,44.

### 7.1.1. Tope de usura comercial (1.5x IBC, Ley 45/1990 art. 72)

- **Dónde se ve/edita en la app**: en el formulario de "Agregar obligación" de un expediente Comercial,
  el campo **"IBC vigente aplicable (%)"** — lo diligencias tú con el IBC certificado por la
  Superfinanciera para la fecha del caso, no hay un valor por defecto.
- **Dónde vive la lógica en el código**: `app/engine/interest/usury_validator.py`, función
  `calcular_tope_usura`, más `ComercialStrategy._calcular_sancion_usura`/`_aplicar_sanciones_usura` en
  `app/services/area_strategy/`. Se evalúa automáticamente al liquidar, tanto para la tasa
  remuneratoria como para la moratoria.
- **Qué pasa si se excede el tope**: el programa **no** rechaza la liquidación ni recorta la tasa. Calcula
  cuánto interés se cobró de más frente al tope legal, dobla ese exceso (sanción del Art. 72 Ley 45/1990)
  y lo resta del saldo total como un rubro adicional visible en el resultado — puede dejar saldo a favor
  del deudor.

### 7.2. Categorías de obligación disponibles (área Civil/Familia)

- **Dónde se ven**: en el desplegable "Categoría" del formulario de "Agregar obligación".
- **Dónde se editan**: `app/core/constants.py`, lista `CATEGORIAS_CIVIL_FAMILIA`. Cada línea es una
  categoría con su código interno y su nombre visible (ej. `("CHILD_SUPPORT", "Cuota alimentaria")`).
  Agregar una categoría nueva ahí la hace aparecer automáticamente en el formulario — no requiere tocar
  ningún otro archivo, **pero** el código de la categoría debe coincidir con uno de los reconocidos por
  el motor de cálculo (`app/engine/liquidation/engine.py`, variable `_capital_concepts`), o el programa
  no sabrá procesarla.

### 7.3. Áreas del derecho habilitadas

- **Dónde se editan**: `app/core/constants.py`, lista `AREAS_DERECHO`. Cada línea tiene el código del
  área, su nombre visible, y `True`/`False` según si está habilitada para calcular. Cambiar un `False` a
  `True` ahí **no hace que el área funcione** — solo la deja seleccionable en el formulario; la lógica de
  cálculo real de esa área tiene que estar implementada primero (ver [sección 8](#8-funciones-pendientes-o-en-desarrollo)
  y `Pendientes.md`).

### 7.4. Dónde queda guardada toda la información capturada

- Archivo `bastium.db`, en la raíz del proyecto. Es una base de datos SQLite — se puede abrir con
  cualquier programa visor de SQLite si alguna vez necesitas revisar los datos crudos, pero no es
  necesario para el uso normal del programa.

### 7.5. Conversión SMLMV→UVT para multas sancionatorias

- **Dónde se ve/edita en la app**: en el formulario de "Agregar obligación" de un expediente
  Sancionatorio, el campo **"Cantidad SMLMV/UVT (Sancionatorio)"** — ver
  [sección 5.9](#59-agregar-una-obligación-sancionatoria). No hay valores por defecto: cada multa trae su
  propia cantidad de salarios mínimos o UVT.
- **Dónde vive la lógica en el código**: `app/engine/indexation/smlmv_to_uvt.py`, función
  `resolver_base_sancion`. Se invoca automáticamente al liquidar (`SancionatorioStrategy.liquidar()` en
  `app/services/area_strategy/`). Los valores de SMLMV y de UVT por año están en
  `app/engine/indexation/historical_index.py` (funciones `get_smlmv_for_year` y `get_uvt_for_year`), y
  también se pueden consultar o corregir desde la sección "Parámetros" de "⚙ Configuraciones" (claves
  `SMLMV` y `UVT`, ver [sección 5.14](#514-editar-tasas-y-topes-legales-configuraciones--parámetros)).
- **Qué pasa si el hecho es posterior al 2020-01-01**: la ley pasó de expresar estas multas en SMLMV a
  expresarlas en UVT a partir de esa fecha; el programa ya tiene cargada la tabla histórica de UVT
  (2006-2026, ver `Pendientes.md`, Sprint 14) y convierte automáticamente. Solo lanza el error "UVT no
  disponible" si el hecho es de un año que la DIAN todavía no ha publicado (por ejemplo, un año futuro
  aún sin resolución) — en ese caso, en vez de adivinar un valor, no calcula nada.

### 7.6. Tope de honorarios (50% acumulado del beneficio obtenido)

- **Dónde se ve/edita en la app**: en el formulario de "Agregar obligación" de un expediente de
  Honorarios, los campos **"% Cuota litis pactada"** y **"Beneficio obtenido por el cliente"** — ver
  [sección 5.10](#510-agregar-una-obligación-de-honorarios--litigio). No hay valores por defecto.
- **Dónde vive la lógica en el código**: `app/services/area_strategy/`, clase `HonorariosStrategy`,
  método `_validar_obligacion_honorarios`. El tope ya no es una constante fija en el código — desde el
  Sprint 13 se lee como parámetro legal versionado (`get_parametro("HONORARIOS_TOTAL_PCT", ...)`),
  consultable y editable desde la sección "Parámetros" de "⚙ Configuraciones" (ver
  [sección 5.14](#514-editar-tasas-y-topes-legales-configuraciones--parámetros)) sin tocar código.
  **Corregido en el Sprint 4 (2026-08-01)** tras confirmación del despacho: no existen dos topes en
  cascada (30% individual + 50% total) — el único tope legal es el 50% acumulado de honorarios fijos +
  cuota litis sobre el beneficio obtenido. Una cuota litis alta por sí sola ya no bloquea nada si el
  total se mantiene dentro del 50%.
- **Qué pasa si se excede el tope**: el programa bloquea la liquidación con el error "Cuota litis excede
  el tope" al hacer clic en "Liquidar", citando "Honorarios Desproporcionados - Art. 35 Num. 4 Ley
  1123/2007" (alerta de riesgo disciplinario) — la validación ocurre al calcular, no al capturar el
  dato.
- **Nota (Sprint 24):** esto no impide que el mismo campo "% Cuota litis pactada" tenga, además, un chequeo
  de sanidad numérica independiente (rango 0%-100%, no el tope legal del 50%) que sí corre al hacer clic en
  "Guardar" en el formulario de la obligación (`ObligacionFormDialog._parse_campos_honorarios` en
  `app/views/obligaciones.py`) — son dos validaciones distintas, con propósitos y momentos diferentes.

### 7.6.1. Rango legal de costas manuales por cuantía

Corregido en el Sprint 18 (2026-08-01), respuesta del despacho: el porcentaje de costas manual
(`costas_pct_manual`, cualquier área que admita costas — ver sección 5.7-5.11) ya no acepta cualquier
número. Se valida contra el rango legal permitido según la cuantía de las pretensiones reconocidas (CGP
art. 25), en SMLMV vigentes en la fecha de origen de la obligación:

| Cuantía | Rango de pretensiones | % permitido |
|---|---|---|
| Mínima | Hasta 40 SMLMV | 0% – 10% |
| Menor | Más de 40 hasta 150 SMLMV | 3% – 7% |
| Mayor | Más de 150 SMLMV | 1% – 5% |

Si el porcentaje ingresado no cabe en el rango de su cuantía, el programa muestra "Costas fuera de rango"
al hacer clic en "Liquidar" y no calcula nada — **rechaza, no recorta** el valor al límite más cercano.
Esta tabla es distinta (más simple, y con rangos propios) de la tabla granular por tipo de proceso del
Acuerdo PSAA16-10554 que ya usa el cálculo automático (`costas_tipo_proceso`/`costas_instancia`, ver
[sección 8](#8-funciones-pendientes-o-en-desarrollo)) — solo aplica al porcentaje manual. Queda una
pregunta de seguimiento con el despacho (`Preguntas-Para-Abogado-Abiertas.md`, Sprint 18) sobre si esta tabla simple
en realidad reemplaza a la granular en vez de solo acotar el valor manual.

**Nota (Sprint 24):** igual que con la cuota litis (sección 7.6), el campo "% Costas judiciales" tiene
además un chequeo de sanidad numérica independiente (rango 0%-100%, no el rango legal por cuantía de la
tabla anterior) que corre al hacer clic en "Guardar" en el formulario de la obligación
(`ObligacionFormDialog._parse_campos_honorarios` en `app/views/obligaciones.py`) — son dos validaciones
distintas, con propósitos y momentos diferentes.

### 7.7. Indexación IPC (corrección monetaria)

- **Dónde se ve/edita en la app**: en el formulario de "Agregar obligación" de un expediente Civil/
  Familia, la casilla **"Aplica indexación IPC (corrección monetaria)"** — ver
  [sección 5.3](#53-agregar-una-obligación-puntual-una-deuda-de-una-sola-vez). No viene marcada por
  defecto: el abogado decide caso por caso si la obligación debe indexarse, además de generar intereses.
- **Dónde vive la lógica en el código**: `app/engine/indexation/ipc.py` (`IPCIndexation.calculate`) y
  `app/engine/indexation/historical_index.py` (`get_ipc_interpolado_mensual_for_date`, con fallback a
  `get_ipc_interpolado_for_date`), invocados desde `CivilFamiliaStrategy._evento_indexacion` en
  `app/services/area_strategy/`.
- **Cómo se calcula**: `Va = Vh × (IPC_final / IPC_inicial)`. Para una obligación **Puntual**, se indexa
  una sola vez desde la fecha de origen hasta la fecha de corte del expediente. Para una obligación
  **Recurrente** (cuotas mensuales), cada cuota se indexa individualmente desde su propia fecha de
  vencimiento — no todas desde el inicio de la obligación — porque cada cuota se deprecia un tiempo
  distinto.
- **Ejemplo numérico completo**: una obligación Puntual de **$5.000.000** con fecha de origen cuando el
  IPC acumulado era **100** (IPC_inicial), liquidada a una fecha de corte donde el IPC acumulado es
  **110** (IPC_final), queda indexada en `Va = 5.000.000 × (110 / 100) = $5.500.000` — el rubro de
  indexación que se suma a la liquidación es la diferencia, `$500.000`.
- **Fuente del IPC**: desde enero de 2003 en adelante, el programa usa el **índice IPC mensual real
  certificado por el DANE**, con interpolación lineal por días cuando la fecha no cae justo en el cierre
  de un mes — la fórmula exacta que exige el despacho para que el cálculo sea jurídicamente válido. Para
  un mes que el DANE todavía no ha certificado (fechas recientes o futuras), el programa lo **estima**
  con la media geométrica de la variación mensual de los últimos 12 meses conocidos, en vez de bloquear
  la liquidación o usar un valor desactualizado. Solo para fechas **anteriores a enero de 2003** (sin
  índice mensual disponible) el programa cae de vuelta a interpolar entre los índices de **cierre de
  año** — una aproximación menos precisa, documentada como límite conocido. Para fechas anteriores al
  1° de agosto de 1954 (antes de que existiera estadística nacional de IPC), el índice se fija en 1,00.
- **Interés sobre capital ya indexado (algoritmo "Suma Única")**: desde el Sprint 20, marcando la casilla
  adicional **"Interés sobre capital ya indexado (algoritmo Suma Única / Ley 80 de 1993)"** junto a "Aplica
  indexación IPC", el interés del 6% (Art. 1617 C.C.) se calcula sobre el capital ya indexado (`Va`), no
  sobre el capital histórico — el algoritmo "Suma Única" del PDF (pág. 21-22), que también aplica a los
  intereses de la Ley 80 de 1993 para contratos estatales (misma mecánica, sin campo propio). Sin esta
  casilla marcada, el comportamiento es el mismo de antes de este sprint (interés solo sobre el capital
  histórico). Cada obligación decide por sí sola: un mismo expediente puede tener obligaciones con y sin
  esta casilla marcada, cada una liquida con su propio criterio (Art. 1617 C.C., Sprint 21: cada obligación
  se liquida por separado con su propia tasa).

**Indexación IPC en las demás áreas (Sprint 43):** hasta el Sprint 43, la casilla "Aplica indexación IPC"
solo existía en Civil/Familia. El despacho confirmó que en las otras áreas la indexación tiene sentido
jurídico distinto, así que cada una tiene su propia regla — no es la misma casilla libre en todos lados:

- **Comercial**: la casilla sigue existiendo, pero **no se puede marcar sola** — el programa exige además
  marcar **"Pacto expreso de indexación en el título"**. Sin ese pacto expreso, intentar marcar "Aplica
  indexación IPC" muestra un error de validación (son mutuamente excluyentes con la tasa comercial: o se
  cobra la tasa comercial pactada, que ya incluye inflación, o se cobra capital indexado + interés civil
  puro del 6% anual, nunca ambas). Con las dos casillas marcadas, la obligación deja de liquidarse con la
  tasa comercial y pasa a liquidarse igual que Civil/Familia con "Suma Única".
- **Honorarios**: la casilla viene **disponible por defecto** (es compatible con el interés civil que ya
  cobra esta área) — fórmula `Capital × (IPC_final/IPC_inicial) + Interés civil 6% anual sobre el capital ya
  actualizado`.
- **Laboral**: la casilla es excluyente con la indemnización moratoria del Art. 65 CST. Si marcas ambas
  sobre la misma obligación, el programa **no bloquea** la liquidación, pero muestra una advertencia
  ("Doble Actualización Prohibida") — tanto en un aviso emergente al liquidar como en un recuadro de
  advertencia visible en la pantalla de resultado, para que quede registro aunque cierres el aviso.
  Desde el Sprint 131 (bloque M) aparece junto a ella una segunda advertencia, **"Indexación e intereses
  moratorios no se suman sobre el mismo capital"**, que también queda en la sección "Advertencias" del PDF y del
  Word.
- **Sancionatorio**: la casilla está disponible; el programa indexa desde la fecha de origen de la
  obligación.
- **Tributario**: **no hay casilla** — aquí la indexación IPC es automática cuando la mora supera 3 años
  (Art. 867-1 E.T., ya construido desde el Sprint 15), no una elección manual del abogado. Si el tope de
  usura recorta la indexación combinada con el interés de mora, aparece la misma advertencia visible
  ("Techo de usura alcanzado"). Hay además una casilla nueva, **"Protegida por indexación inflacionaria
  propia (UVR, etc.)"**, que bloquea con error si se intenta indexar por IPC una obligación que ya trae su
  propia protección contra la inflación (para evitar doble corrección).

**Dónde se ven las advertencias no bloqueantes:** un aviso emergente de 6 segundos al terminar de liquidar,
y un recuadro de advertencia (⚠) en la parte superior de la pantalla de resultado, que se mantiene visible
mientras esa liquidación esté en pantalla — incluyendo al reabrir una liquidación guardada desde el
historial de un expediente. **Desde el Sprint 77**, las exportaciones a PDF y Word también incluyen una
sección "Advertencias" con cada mensaje (mismo criterio aditivo que la Depuración de Renta Líquida o el
Log de Diferencias de un memorial: solo aparece cuando la liquidación efectivamente generó alguna) — no
hace falta volver a abrir la app para dejar constancia escrita de una advertencia.

### 7.8. TRM y obligaciones en moneda extranjera

- **Dónde se ve/edita en la app**: en el formulario de "Agregar obligación" de un expediente Comercial,
  el campo **"Moneda"** y, si se elige "USD", los campos opcionales **"TRM aplicable (COP por USD)"** y
  **"Fecha de referencia de la TRM"** — ver [sección 5.7](#57-agregar-una-obligación-comercial).
- **Dónde vive la lógica en el código**: `app/engine/currency/converter.py` (`convertir_a_pesos`) y
  `app/engine/currency/trm_provider.py` (`SFCTRMProvider`, el proveedor en vivo; `ManualTRMProvider`, la
  anulación manual), invocados desde `ComercialStrategy._valor_en_pesos_en_fecha` en
  `app/services/area_strategy/`.
- **Corregido en el Sprint 12 (2026-08-01)** tras respuesta del despacho: antes, el capital se convertía a
  pesos **una sola vez** con una TRM digitada por el abogado, y esa misma cifra en pesos se usaba durante
  toda la liquidación sin volver a considerar el tipo de cambio — el despacho calificó esto de "TRM
  congelada" y exigió eliminarla (Art. 874 C.Co.: la conversión debe hacerse según la tasa de cambio
  vigente en la fecha real de cada evento, no una sola vez al inicio).
- **Cómo se calcula ahora**: cada evento se convierte a pesos con la TRM de **su propia fecha**, consultada
  en vivo a la Superintendencia Financiera (`SFCTRMProvider`, vía el dataset abierto de datos.gov.co que
  espeja el servicio oficial de la SFC) — el capital, con la TRM de la fecha de origen de la obligación;
  **cada abono, con la TRM de su propia fecha de pago** (el cambio central de este sprint: dos abonos en
  fechas distintas de la misma obligación en USD pueden convertirse a un número distinto de pesos por
  dólar, según cómo se haya movido la TRM entre esas fechas).
- **Ejemplo numérico**: una obligación de USD 1.000 se paga con un abono de USD 1.000 el 2025-02-01. Si la
  TRM de esa fecha certificada por la SFC es $4.200/USD, el abono aplica $4.200.000 — sin importar qué TRM
  tenía la obligación cuando nació (la TRM "congelada" que ya no se usa por defecto).
- **Anulación manual (opcional)**: si diligencias **"TRM aplicable"**, ese valor fijo se usa para *todos*
  los eventos de esa obligación (capital y abonos), sin consultar la API — útil sin conexión a internet, o
  para reproducir exactamente una liquidación hecha antes de este sprint. Si lo dejas vacío (el caso
  normal desde este sprint), el programa siempre consulta la TRM real por fecha.
- **Qué pasa si la API no responde**: el programa muestra el mensaje "TRM no disponible" al hacer clic en
  "Liquidar" y no calcula nada — no aproxima ni usa un valor viejo en su lugar. En ese caso, diligencia la
  TRM manualmente como respaldo (ver punto anterior).
- **Qué NO hace todavía**: no soporta otras monedas extranjeras distintas de USD.

---

## 8. Funciones pendientes o en desarrollo

Estas funciones están planeadas pero **todavía no existen o no están conectadas**. El detalle técnico
completo de cada una (qué construir, qué documentos consultar, en qué orden) está en
[`Pendientes.md`](../plan/Pendientes.md), organizado en sprints. Aquí un resumen en lenguaje simple:

- 🟡 **Gestor de casos (solo demostración)** — casos, clientes, documentos `.docx` desde los formatos del
  despacho, verificador, vigilancia del expediente y control de calidad, en el navegador del mismo equipo.
  Ya está en la aplicación, pero **solo abre una copia de demostración con datos ficticios**: el uso con
  casos reales espera el cifrado en reposo y los permisos por rol (`Pendientes.md`, Sprint 131,
  bloque P); los respaldos cifrados y las contraseñas ya están. Para verlo, desde la carpeta de BASTIUM:

  ```
  python -m app.gestor demo
  ```

  Se abre en el navegador (dirección `http://127.0.0.1:8765`, solo accesible desde ese equipo) con
  clientes y casos inventados en la carpeta `Bastium-demo`, aparte de los datos reales. Cualquier otra orden
  del gestor se niega fuera de esa carpeta. Hoy no usa IA externa ni envía correos: la única conexión es la
  consulta pública del expediente en la Rama Judicial, por número de radicado. Para diseñar los formatos
  Word del despacho: [Guía de formatos del gestor](GUIA_FORMATOS_GESTOR.md).

  **Respaldos del gestor** (en *Ajustes → Respaldos cifrados*):
  1. *Configurar respaldos cifrados* muestra **una sola vez** una clave de recuperación de 14 grupos de
     cuatro letras y números. Imprímala o cópiela a mano y guárdela fuera del equipo: sin ella los respaldos
     no se abren en otro equipo.
  2. Desde ahí el gestor hace una copia cifrada cada día en la subcarpeta `respaldos` de sus datos. Para la
     copia fuera del equipo, escriba en `bastium.toml`, sección `[respaldos]`, la `segunda_carpeta` (una memoria
     USB, un disco externo o una carpeta de Drive u OneDrive; va cifrada).
  3. Cada tres meses el gestor avisa que toca *Probar restauración*: restaura el último respaldo en una carpeta
     temporal, revisa que todo esté completo y deja constancia en `registros/pruebas_restauracion.md`.
  4. Para recuperar los datos: `python -m app.gestor restaurar <respaldo .cifrado> <carpeta nueva>`. Si el
     equipo no tiene la llave, pide la clave de recuperación. Nunca escribe sobre los datos en uso.

  **Contraseñas del gestor** (en *Ajustes → Acceso con contraseña*):
  1. Mientras nadie tenga contraseña, quien abre el gestor trabaja como el administrador. Para activar el
     acceso, el administrador escribe su contraseña (mínimo 10 caracteres; sirve una frase) y la repite.
  2. Desde ese momento el gestor abre en la pantalla *Ingresar*: cada persona elige su nombre y escribe su
     contraseña. Todo lo que hace queda en la bitácora a su nombre. La sesión se cierra con *Salir* (abajo en
     el menú), al cerrar Bastium o sola tras 8 horas sin uso.
  3. Para dar acceso a otra persona, en la tabla de usuarios pulse *Dar acceso*: aparece **una sola vez** una
     contraseña temporal (tres grupos de cuatro letras y números) para entregar en persona. Al entrar con
     ella, el gestor le pide cambiarla por una propia (*Mi contraseña*, en el menú).
  4. Cinco intentos fallidos bloquean al usuario 15 minutos. Si alguien olvida su contraseña, el administrador
     pulsa *Restablecer contraseña*. Si el olvidado es el administrador:
     `python -m app.gestor clave-temporal` en el equipo del despacho le da una temporal.
  5. Con el acceso activo, solo un administrador crea o edita usuarios y entrega contraseñas.
- ✅ **Seguridad social, incapacidades y suspensiones en el área Laboral** — cotizaciones de pensión,
  salud, ARL y FSP, más incapacidades (común/laboral) y suspensiones contractuales, ya calculan como
  parte de la liquidación judicial de un contrato Laboral. Ver
  [sección 5.11](#511-agregar-una-obligación-laboral-y-liquidar-un-contrato-terminado)
  (`Pendientes.md`, Sprint 16).
- ✅ **Tabla histórica de UVT** (2006-2026) ya está cargada y conectada — el área Sancionatorio convierte
  a pesos tanto los hechos anteriores al 2020-01-01 (vía SMLMV) como los posteriores (vía UVT). Ver
  [sección 7.5](#75-conversión-smlmvuvt-para-multas-sancionatorias) (`Pendientes.md`, Sprint 14).
- ✅ **Costas judiciales (agencias en derecho) por tabla real de tarifas** — el motor de cálculo
  automático según el Acuerdo PSAA16-10554/2016 del Consejo Superior de la Judicatura (las 18 categorías
  de proceso de su art. 5°) ya existe y está conectado en Civil/Familia, Comercial, Laboral,
  Sancionatorio y Honorarios (`Pendientes.md`, Sprint 18). El porcentaje manual (`costas_pct_manual`, el
  que haya fijado el juez en el auto) sigue siendo la única forma de fijar costas desde esta pantalla, y
  solo está disponible en el formulario de Honorarios/Litigio (ver
  [sección 5.10](#510-agregar-una-obligación-de-honorarios--litigio)) — activar el cálculo automático por
  tabla de tarifas requiere todavía fijar `costas_tipo_proceso`/`costas_instancia` a nivel de datos, sin
  campos propios en ningún formulario de esta versión.
- ✅ **Anatocismo comercial condicionado (Art. 886 C.Co.)** — el área Comercial ya aplica interés sobre
  interés cuando se cumple una de las dos condiciones legales (demanda judicial o acuerdo posterior de
  capitalización, con al menos un año de intereses vencidos), capitalizando periódicamente cada
  aniversario desde la fecha de capitalización; el resto de la liquidación sigue en interés simple
  (`Pendientes.md`, Sprint 19). Ver [sección 5.7](#57-agregar-una-obligación-comercial).
- ✅ **Indexación por IPC** ya está conectada a Civil/Familia (Sprint 8) — ver
  [sección 7.7](#77-indexación-ipc-corrección-monetaria).
- ✅ **Prescripción y caducidad** (saber si una deuda ya "venció" el plazo legal para cobrarla) — el motor
  de cálculo (`app/engine/temporal/prescripcion.py`: fechas límite por tipo de acción, prescripción
  parcial cuota a cuota para cuotas alimentarias, e interrupción por demanda) ya está conectado al flujo
  real de liquidación desde el Sprint 42: cualquier obligación cuyo plazo ya venció **se marca, no se
  excluye**, con una advertencia visual en pantalla, en el PDF y en el Word exportados — nunca bloquea la
  liquidación, solo la señala. La tabla "Plazos próximos a vencer" del Dashboard
  ([sección 4](#4-tour-de-la-aplicación)) usa el mismo motor para avisar con anticipación, antes de que la
  obligación llegue a vencer (`Pendientes.md`, Sprint 7 y Sprint 42). **Desde el Sprint 61**, la alerta del
  Dashboard ya no se limita a la prescripción ejecutiva: en el formulario de "Agregar/Editar obligación"
  (cualquier área) hay un campo **"Tipo de proceso"** (antes "Tipo de acción/proceso"). Desde el
  02/12/2026, por pedido del despacho, **no se pregunta el término**: se elige el proceso o el título con
  el que se cobra (ej. "Proceso declarativo (ordinario)", "Título valor: cobro al deudor principal o su
  avalista", "Cheque", "Contrato de seguro (acción ordinaria)"), y debajo el programa muestra **"Término
  que aplica el sistema"**: la prescripción o caducidad, su norma y la fecha de vencimiento (ej.
  "Prescripción de 3 años (Código de Comercio, art. 789). Vence el 05/01/2027."). Ese término alimenta la
  tabla de alertas del Dashboard, con el plazo legal cargado en Parámetros. Si no se elige nada, el
  programa asume **proceso ejecutivo** (5 años, art. 2536 C.C.), igual que antes. **Desde el 09/12/2026**, en
  el área **Laboral** el combo ofrece además "Fuero sindical: acción del trabajador", "Fuero sindical: acción
  del empleador" (1 año, Ley 2452 de 2025, art. 298) y "Estabilidad laboral reforzada (reintegro)" (2 años,
  art. 300). El nuevo Código Procesal del Trabajo rige para las demandas radicadas desde el 06/04/2026; antes,
  el fuero sindical prescribía en 2 meses y la estabilidad reforzada en 3 años. Como el formulario todavía no
  pide la fecha de radicación, el programa toma **la fecha de hoy** como radicación estimada y lo dice en el
  texto del término (ej. "Prescripción de 1 año (Ley 2452 de 2025, art. 298). Vence el 04/05/2027. El
  régimen se toma con la fecha de hoy como radicación de la demanda."). Esa fecha también alimenta las
  alertas del Dashboard. **Desde el 21/12/2026**, en el área **Tributario** el combo ofrece "Cobro coactivo de
  impuestos": prescripción de 5 años (Estatuto Tributario, art. 817) contada desde la fecha de origen (ej. origen
  01/03/2022 → "Vence el 01/03/2027."). Todavía no se capturan las interrupciones (notificación del mandamiento de
  pago, concordato, liquidación forzosa) ni la suspensión: el texto lo advierte, porque con ellas el vencimiento
  real es posterior.
- 🚧 **Calendario de días hábiles y términos procesales** — el motor ya existe y está probado
  (`CalendarUtils.es_dia_habil/sumar_dias_habiles/dias_habiles_entre/notificacion_surtida_el/
  vencimiento_calendario` en `app/engine/temporal/calendar.py`, y el modelador de términos con
  interrupción/suspensión/reanudación en `app/engine/temporal/terminos.py`), pero todavía no está
  conectado a ninguna pantalla — hoy sirve como base interna para el motor de prescripción y caducidad
  del Sprint 7 (`Pendientes.md`, Sprint 6). La vacancia judicial de fin de año va del 20 de diciembre al
  **10 de enero** inclusive (desde el Sprint 131; antes llegaba al 11), así que un término que corre en
  enero puede vencer un día antes que con versiones anteriores. El motor ya distingue perfiles de
  calendario: judicial ordinario (por defecto), tutela y hábeas corpus (todos los días hábiles) y
  administrativo (sin vacancia judicial), además del mercantil convencional (los días del plazo pactado se
  cuentan todos y, si el último es inhábil, pasa al siguiente hábil). Desde el Sprint 131 también calcula el
  vencimiento de un término con la lista de días saltados y su motivo; aún no aparece en pantalla.
- ✅ **Derecho Tributario** ya está conectado como sexta área operable: impuesto a cargo, las tres
  sanciones (extemporaneidad, inexactitud, error aritmético, con piso legal de 10 UVT), interés moratorio
  automático del E.T. art. 635 sobre el impuesto, actualización IPC adicional para mora superior a 3 años
  (Art. 867-1 E.T., cada obligación liquidada y pagada por separado) y depuración de Renta Líquida
  Gravable informativa. Ver [sección 5.15](#515-agregar-una-obligación-tributaria)
  y [sección 6](#6-áreas-del-derecho-cuáles-funcionan-hoy) (`Pendientes.md`, Sprint 15). **Qué queda
  explícitamente fuera de alcance:** el cálculo de la tarifa del impuesto sobre la renta líquida gravable
  (el usuario ingresa el impuesto a cargo ya determinado, el programa no aplica una tarifa
  automáticamente sobre la base gravable), la compensación de pérdidas fiscales de años anteriores, la
  integración en vivo con la DIAN, y varios períodos gravables en un mismo expediente (un expediente
  tributario admite una sola obligación "Depuración de renta líquida gravable" — un solo período gravable
  por expediente).
- ✅ **TRM y obligaciones en moneda extranjera** ya está conectada al área Comercial (Sprint 12) — ver
  [sección 7.8](#78-trm-y-obligaciones-en-moneda-extranjera).
- ✅ **Parámetros legales versionados** (sección "Parámetros" de "⚙ Configuraciones") — el Sprint 13,
  planeado originalmente como un motor de reglas configurable de alcance mucho mayor, se reemplazó por
  este dominio más acotado: tasas, topes, plazos e indicadores históricos editables desde la GUI, con
  historial completo. Ver [sección 5.14](#514-editar-tasas-y-topes-legales-configuraciones--parámetros).

---

## 9. Preguntas frecuentes y solución de problemas

**"La liquidación muestra 'Pendiente de Certificación Oficial'."**
Desde el Sprint 110 (2026-11-19), por instrucción del despacho, el programa **nunca inventa** una tasa de usura
que la Superintendencia Financiera no ha certificado. Si la fecha de corte es posterior al último mes cargado en
la tabla de usura (hoy julio de 2026), los intereses moratorios se calculan solo hasta ese último día y el resto
queda pendiente, con esta alerta en pantalla y en el PDF/Word. Para completar el cálculo, carga las tasas de los
meses nuevos en "⚙ Configuraciones" → "Parámetros" y vuelve a liquidar.

**"El interés de una obligación con costas bajó respecto a una liquidación anterior."**
Es esperado: desde el Sprint 79 las costas ya no generan intereses (antes se mezclaban con el capital). Las
liquidaciones guardadas antes del cambio no se recalculan solas; vuelve a liquidar para ver la cifra nueva.

**"Las fechas ahora se ven como día/mes/año."**
Es esperado: desde el Sprint 106 todos los campos y tablas de fecha usan el formato **dd/mm/aaaa**, sin
importar la configuración regional del computador. Las "fechas anuales fijas" de una obligación recurrente
se capturan con un selector de día y mes (botones Agregar/Quitar); el 29 de febrero cae el 28 en años no
bisiestos.

**"El interés civil cambió un poco respecto a una liquidación anterior."**
Es esperado: desde el Sprint 76 el interés civil del 6% usa la fórmula lineal (6% ÷ 365) que confirmó el
despacho, en vez de la efectiva compuesta. Ver [sección 7.1](#71-tasa-de-interés-civil-6-anual-art-1617-cc).

**"Al instalar me sale un error de rutas largas / Long Path."**
Ver [sección 2.5](#25-problema-conocido-rutas-largas-en-windows).

**"Al hacer doble clic en `Iniciar BASTIUM.bat` sale `No module named 'PySide6'` (o de otra pieza)."**
Significa que el entorno virtual `.venv` existe pero le faltan las dependencias. Desde el Sprint 117 el
lanzador lo detecta y las instala solo la próxima vez que lo abras (la primera vez puede tardar varios
minutos y necesita internet — deja la ventana negra abierta). Si prefieres hacerlo a mano, con la terminal
en la carpeta del proyecto: `.venv\Scripts\python.exe -m pip install -r requirements.txt`. Si la
instalación se queda "pegada" sin avanzar durante más de 10 minutos, lo más probable es que tu Python sea
un problema de descarga de `PySide6` (pasó una vez con 3.14): borra la carpeta `.venv` y vuelve a crearla
con Python 3.15 (`py -3.15 -m venv .venv`) o 3.13, luego repite el comando anterior. Desde el Sprint 122 el
lanzador crea el `.venv` con 3.15 si está instalado.

**"Al abrir el programa sale `no such column: ...` (por ejemplo `obligaciones.salario_diario`)."**
Tu `bastium.db` es de una versión anterior y le falta una columna. No hace falta borrarla: el programa
agrega las columnas faltantes solo al abrir (ver [sección 2.7](#27-actualizar-a-una-versión-nueva-si-ya-tenías-bastium-instalado)).
Si ves este error con la versión más reciente del código, avisa a soporte con el mensaje completo — es
una migración que falta registrar (ocurrió con la del Sprint 96, corregida en el Sprint 117). Antes de
tocar nada, guarda una copia de `bastium.db`.

**"No sé si el programa quedó bien instalado."**
Corre `.venv\Scripts\python.exe -m pytest -q` (ver [sección 2.6](#26-verificar-que-todo-quedó-instalado-correctamente-opcional-recomendado)).
Si todo termina en "N passed" sin "failed", está bien.

**"Presioné Liquidar y no pasó nada / me salió un mensaje de error."**
Revisa que el expediente tenga al menos una obligación cargada. Si el mensaje dice "Área no
implementada", es porque el área seleccionada aún no calcula (ver sección 6). Si dice "No se pudo
liquidar" con otro texto, anota el mensaje exacto — puede ser una validación de datos.

**"Al liquidar un expediente Sancionatorio me sale 'UVT no disponible'."**
Desde el Sprint 14, esto solo ocurre si la "Fecha de origen" de la multa cae en un año para el que la
DIAN todavía no ha publicado la UVT (por ejemplo, un año futuro sin resolución vigente) — la tabla
histórica cubre 2006-2026. Revisa la fecha de origen, o agrega el valor de UVT del año faltante desde la
sección "Parámetros" de "⚙ Configuraciones" en cuanto la DIAN lo publique (ver
[sección 7.5](#75-conversión-smlmvuvt-para-multas-sancionatorias)).

**"Cargué el SMLMV/IPC nuevo pero la liquidación sigue usando el valor del año pasado."**
Casi siempre es un problema de fecha, no del programa: el SMLMV y el índice IPC acumulado solo se
reconocen como vigentes si "Vigente desde" quedó en **exactamente el 1 de enero** del año que querías
cargar (ej. `01/01/2027`, no el `15/01/2027` ni el `01/01/2026`). El programa guarda el valor igual, sin
avisar del error — ábrelo con doble clic en la tabla de la sección "Parámetros" (dentro de "⚙
Configuraciones") para revisar la fecha exacta con la que quedó, y si está mal, agrega un valor nuevo con
la fecha correcta. Ver la advertencia completa en
[sección 5.14](#514-editar-tasas-y-topes-legales-configuraciones--parámetros).

**"¿Dónde quedan guardados mis expedientes si cierro el programa?"**
En el archivo `bastium.db` dentro de la carpeta del proyecto. No lo borres si quieres conservar la
información.

**"¿Necesito internet para usar BASTIUM?"**
No. Todo el cálculo y almacenamiento ocurre en tu computador.

---

## 10. Para quien programa: comandos útiles

```
# Instalar/reinstalar dependencias
.venv\Scripts\python.exe -m pip install -r requirements.txt

# Iniciar la aplicación
.venv\Scripts\python.exe main.py

# Correr toda la suite de pruebas
.venv\Scripts\python.exe -m pytest -q

# Correr solo las pruebas de un módulo (ejemplo: la vista de expedientes)
.venv\Scripts\python.exe -m pytest tests/views/test_expedientes.py -v
```

Para entender la arquitectura del código, empezar por `docs/arquitectura/specifications/` (un archivo por motor interno) y
`docs/historico/superpowers/specs/2026-07-14-mvp-captura-liquidacion-civil-familia-design.md` (diseño del MVP). El
trabajo futuro está en [`Pendientes.md`](../plan/Pendientes.md), organizado en sprints autocontenidos.
