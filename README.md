<p align="center">
  <img src="app/assets/marca/bastium-logo-horizontal.png" alt="Bastium — La ciencia de resolver lo complejo" width="420">
</p>

<p align="center">
  <b>Liquidaciones judiciales colombianas, calculadas con rigor forense y explicadas paso a paso.</b>
</p>

<p align="center">
  <a href="docs/usuario/GUIA_USUARIO.md">Guía de usuario</a> ·
  <a href="docs/producto/FUNCIONALIDADES.md">Qué calcula</a> ·
  <a href="https://github.com/users/JoseMsD21/projects/1">Tablero Kanban</a> ·
  <a href="docs/despacho/Preguntas-Para-Abogado-Abiertas.md">Preguntas al despacho</a> ·
  <a href="CONTRIBUTING.md">Cómo contribuir</a> ·
  <a href="docs/README.md">Toda la documentación</a>
</p>

<p align="center">
  <a href="https://github.com/JoseMsD21/BASTIUM-CALCULOS/actions/workflows/ci.yml"><img src="https://github.com/JoseMsD21/BASTIUM-CALCULOS/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/versi%C3%B3n-0.3.0-blue" alt="Versión 0.3.0">
  <img src="https://img.shields.io/badge/Python-3.15-blue" alt="Python 3.15">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-Apache%202.0-blue" alt="Licencia Apache 2.0"></a>
</p>

> [!WARNING]
> BASTIUM es una herramienta de **apoyo**: no sustituye la asesoría de un abogado ni garantiza exactitud jurídica.
> Verifica los resultados contra la norma vigente antes de usarlos en un proceso real
> ([aviso legal completo](docs/SECURITY.md#aviso-legal)).

## Qué es

BASTIUM es una aplicación de escritorio para abogados y despachos en Colombia. Registras un expediente con sus
deudas (obligaciones) y pagos (abonos), y el programa calcula la liquidación: capital, intereses, indexación y
saldo final. Cada número sale con su fecha, su tasa y la norma que lo sustenta, y se exporta a PDF o Word con el
membrete de BASTIUM.

**Tus datos no salen de tu computador.** Todo se guarda en un archivo local (`bastium.db`). No hay cuentas, nube ni
telemetría ([por qué](docs/arquitectura/ARQUITECTURA_ADR.md#adr-005-sin-telemetría-ni-analítica-remota)). La única consulta a
internet es opcional: la TRM certificada para obligaciones en dólares.

## Qué calcula

| Área | Lo principal |
|---|---|
| **Civil / Familia** | Interés legal del 6 % anual (Art. 1617 C.C.), indexación IPC, Suma Única con abonos tramo a tramo, cuotas alimentarias con reajuste anual y vigencia por edad, fruto civil |
| **Comercial** | Tasas pactadas, tope de usura (1,5 × IBC) con sanción, obligaciones en dólares con TRM por fecha, anatocismo solo cuando la ley lo permite |
| **Laboral** | Liquidación final (cesantías, intereses, prima, vacaciones), indemnizaciones de los Arts. 64 y 65 CST, horas extra (Ley 2466), seguridad social, salarios dejados de percibir |
| **Tributario** | Impuesto, sanciones con piso de 10 UVT, interés moratorio del Art. 635 E.T., imputación de pagos propia del área |
| **Sancionatorio** | Multas en SMLMV o UVT según la fecha del hecho (Ley 1955/2019) |
| **Honorarios / Litigio** | Honorarios y cuota litis con el tope del 50 % (Ley 1123/2007) |

Además, en todas las áreas:
- **Imputación de pagos** en el orden legal de cada área (costas → intereses → capital en Civil).
- **Alertas de prescripción y caducidad** para 13 tipos de acción.
- **Parámetros legales versionados** (tasas, SMLMV, IPC, UVT, usura) editables sin tocar código.
- **Historial de auditoría:** cualquier liquidación pasada se reconstruye exactamente con doble clic.
- **Precisión forense:** `Decimal` en todo el dinero, nunca `float`, y redondeo `ROUND_HALF_UP`.

El detalle completo, área por área, está en [Funcionalidades](docs/producto/FUNCIONALIDADES.md). Lo que todavía no hace está
en la [Guía de usuario, sección 8](docs/usuario/GUIA_USUARIO.md#8-funciones-pendientes-o-en-desarrollo).

## Para usuarios: instalar y abrir

**En Windows (recomendado):**

1. Descarga el proyecto (botón verde **Code → Download ZIP**, o `git clone`) y descomprímelo en una carpeta
   que no se sincronice con la nube. El paquete es liviano: solo trae el código.
2. Haz doble clic en **`Instalar BASTIUM.bat`**. Explica qué va a descargar y **pide tu autorización**; luego
   instala Python 3.13 si el equipo no lo tiene, descarga los componentes (unos 400 MB, entre 5 y 15 minutos)
   y crea el ícono **BASTIUM** en el Escritorio y en el menú Inicio. No pide permisos de administrador.
3. Desde ahí, abre BASTIUM con ese ícono: abre sin ventana de consola. Si algo falla al abrir, el detalle
   queda en `%LOCALAPPDATA%\BASTIUM\bastium.log`.

Quien ya tenga Python 3.13 o superior también puede abrir directo con **`Iniciar BASTIUM.bat`**.

La base de datos se actualiza sola al abrir: no hay que correr scripts ni borrar `bastium.db`. Para actualizar a una
versión nueva, descarga la nueva versión (o `git pull`) y vuelve a abrir con el mismo `.bat`.

¿Algo falla? La [Guía de usuario](docs/usuario/GUIA_USUARIO.md#2-instalación-paso-a-paso) explica la instalación paso a
paso y tiene una sección de problemas frecuentes (por ejemplo, qué hacer si `PySide6` no termina de
instalarse).

## Para el equipo de desarrollo

```bash
py -3.15 -m venv .venv && .venv\Scripts\activate    # Python 3.13 o más nuevo; recomendado 3.15
pip install -r requirements.txt
python main.py                                      # abre la aplicación
python -m pytest -q                                 # más de 2.000 pruebas
python -m ruff check .                              # estilo (la CI lo exige)
```

**Cómo trabajamos:**
- `main` está protegida: cada cambio va en su rama y entra por Pull Request con la CI en verde (Python 3.13, 3.14 y
  3.15) y la aprobación del responsable. Paso a paso en [CONTRIBUTING.md](CONTRIBUTING.md); roles, reglas y la
  excepción vigente en [Permisos y reglas de `main`](CONTRIBUTING.md#permisos-y-reglas-de-main).
- **Flujo de trabajo:** estados, asignación, revisión y bloqueos en [docs/equipo/FLUJO_DE_TRABAJO.md](docs/equipo/FLUJO_DE_TRABAJO.md).
- **Tablero Kanban público:** [BASTIUM - Kanban](https://github.com/users/JoseMsD21/projects/1). Una tarjeta = un
  issue = una rama = un PR. Columnas Backlog → Listo → En progreso → En revisión, más **Bloqueado** para lo
  que espera respuesta del despacho. Lo terminado se archiva y su sprint pasa a
  [Sprints-Terminados](docs/plan/Sprints-Terminados.md).
- **Google Drive del equipo** (acceso solo para el equipo): actas de reunión y avances en la
  [carpeta de actas](https://drive.google.com/drive/project/1Vf9_sVuHZXNbO3Z8IKPsw2zZyB8jVodV); propuestas,
  mockups y auditorías en la [carpeta de propuestas](https://drive.google.com/drive/folders/1ZYauFW9pEKFfjMCC1RIHtDJ2pwrut78f).
  Lo que se decide en Drive se pasa al repositorio (docs o issues), que es la fuente de verdad.
- **Dudas jurídicas:** nunca se resuelven en el código por cuenta propia. Van a
  [Preguntas abiertas](docs/despacho/Preguntas-Para-Abogado-Abiertas.md) y, con la respuesta del despacho, a
  [Respondidas](docs/despacho/Preguntas-Para-Abogado-Respondidas.md).

**Estructura del proyecto:**

```
app/
  engine/       Motores de cálculo puros (interés, indexación, tiempo, pagos, laboral...)
  services/     Estrategia de liquidación por área del derecho
  views/        Pantallas (PySide6)
  reports/      PDF y Word
  assets/       Fuentes (Ancizar Sans) y logos oficiales (marca/)
database/       Modelos SQLAlchemy y migraciones automáticas
scripts/        Migraciones idempotentes y utilidades
tests/          Pruebas automáticas (pytest)
docs/           Documentación por carpeta: producto, usuario, equipo, arquitectura, despacho, plan... (ver docs/README.md)
```

## Documentación

| Si buscas... | Lee |
|---|---|
| Usar la aplicación | [Guía de usuario](docs/usuario/GUIA_USUARIO.md) |
| Qué calcula, área por área | [Funcionalidades](docs/producto/FUNCIONALIDADES.md) |
| Hacia dónde va el producto | [Visión y alcance](docs/producto/VISION_Y_ALCANCE.md) (incluye el mapa de flujo) |
| Colores, logos, tipografía y mockups | [Guía de identidad](docs/identidad/GUIA_DE_IDENTIDAD.md) |
| Por qué está construido así | [Decisiones de arquitectura (ADR)](docs/arquitectura/ARQUITECTURA_ADR.md) |
| Qué falta y en qué va cada sprint | [Pendientes](docs/plan/Pendientes.md) y el [tablero Kanban](https://github.com/users/JoseMsD21/projects/1) |
| Qué cambió en cada versión | [CHANGELOG](CHANGELOG.md) |
| Cualquier otro documento | [Índice de la documentación](docs/README.md) |

## Estado actual (2026-12-09)

- **Gestor de casos (`app/gestor/`), solo en modo demostración:** casos y clientes, documentos con verificador,
  flujo de borradores, vigilancia judicial, control de calidad e interfaz web local (`python -m app.gestor demo`).
  Ya tiene **respaldos cifrados** con prueba de restauración y **contraseñas e inicio de sesión** por usuario (la
  bitácora queda a nombre de quien trabaja). Para usarlo con datos reales faltan el cifrado del equipo y los permisos
  por rol, que esperan la respuesta del despacho ([Preguntas abiertas, bloque P](docs/despacho/Preguntas-Para-Abogado-Abiertas.md)).
- **Respuestas del despacho del 27 y el 29/11/2026 (Sprint 131):** ya están en la aplicación el formato colombiano de
  cifras, el redondeo del interés una vez por tramo, la vacancia hasta el 10 de enero, el pago anticipado, el fruto
  civil (buena fe, equidad y base de costas), el retroactivo pensional, la suspensión de intereses tributarios y, en
  Laboral, la prescripción de la Ley 2452, las horas de la Ley 2101, el tope del auxilio de transporte, las horas
  extra en la base de prestaciones y los aportes con la tarifa del período. Varias de estas **cambian cifras**: cada
  entrada del [CHANGELOG](CHANGELOG.md) lo dice.
- **Repositorio reorganizado (diciembre):** `app/` ordenada por capas, reglas por área en un archivo por área,
  migraciones junto a la base de datos, formato de código uniforme y pruebas que vigilan el orden.
- **Versiones:** la 0.3.0 salió el 20/12/2026 con lo integrado hasta entonces (gestor en demostración
  incluido), sin esperar el cierre del Sprint 131; el resto de ese sprint sale en la 0.4.0. Su resumen está en el
  [CHANGELOG](CHANGELOG.md).
- **Esperando al despacho:** el cierre del plazo (`modo_cierre_plazo`), los supuestos por confirmar de los bloques F,
  G, H, J y K, los plazos de tutela del gestor y las preguntas del bloque P (cifrado del equipo y permisos).

Historia completa en el [CHANGELOG](CHANGELOG.md).

## Licencia y seguridad

Código bajo [Apache 2.0](LICENSE). Para reportar una vulnerabilidad, ver [SECURITY.md](docs/SECURITY.md). Los logos
y la mascota de BASTIUM son la identidad del proyecto: no los uses para otro producto.

> **Mantenimiento:** cuando un sprint cambia lo que la aplicación hace, se actualizan este README,
> [Funcionalidades](docs/producto/FUNCIONALIDADES.md) y la [Guía de usuario](docs/usuario/GUIA_USUARIO.md) en el mismo PR.
