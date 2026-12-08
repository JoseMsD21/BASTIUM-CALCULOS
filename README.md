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
  <img src="https://img.shields.io/badge/versi%C3%B3n-0.2.0-blue" alt="Versión 0.2.0">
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

## Suite de gestión (casos, clientes, documentos, vigilancia, conocimiento, calidad)

Doble clic en `Bastium.bat` (o `./bastium.sh`): ventana de carga y Bastium abre en el navegador, con los
datos en este equipo. `Bastium.bat demo` abre datos ficticios; `python -m bastium app <aplicativo>` abre
uno solo. Guía: [docs/plataforma/GUIA_RAPIDA.md](docs/plataforma/GUIA_RAPIDA.md) · formatos del
despacho: [docs/plataforma/GUIA_FORMATOS.md](docs/plataforma/GUIA_FORMATOS.md) · arquitectura:
[docs/plataforma/ARQUITECTURA_SUITE.md](docs/plataforma/ARQUITECTURA_SUITE.md) · decisiones:
[docs/plataforma/ESPECIFICACION_SUITE_CONECTADA.md](docs/plataforma/ESPECIFICACION_SUITE_CONECTADA.md).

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

## Estado actual (2026-11-30)

- **Formato colombiano de cifras (Sprint 131, bloque A):** pantalla, PDF y Word muestran `$1.500.000,00`,
  `−$1.500.000,00` y `6,00 %`, como pidió el despacho el 27/11/2026. Solo cambia la presentación.
- **Vacancia judicial hasta el 10 de enero y perfiles de calendario (Sprint 131, bloque D, parte 1):** el 11 de enero
  vuelve a ser hábil (Ley 31/1971); el calendario distingue judicial ordinario, tutela, hábeas corpus y
  administrativo. Cambian algunos plazos de enero, ningún monto.
- **Perfil mercantil convencional y vencimientos con trazabilidad (Sprint 131, bloque D, parte 2):** el motor calcula
  el vencimiento de un término (días hábiles, días calendario, meses o años) y lista cada día que saltó y por qué.
  Todavía no se usa en las liquidaciones; ninguna cifra cambia.

- **Redondeo del interés una vez por tramo (Sprint 131, bloque B):** el interés se calcula con la tasa completa y se
  redondea a centavos una sola vez por tramo entre eventos, no cada día, así que la liquidación se reproduce a mano.
  Cambia cifras: centavos (unos pesos en capitales grandes) frente a liquidaciones anteriores; el Radicado 2224 pasa
  de $8.002.521,44 a $8.002.495,51.
- **Respuestas del despacho del 27/11/2026:** respondió las preguntas de los Sprints 18, 79, 97/98 y 118-129. Plan de
  implementación por bloques en [Pendientes, Sprint 131](docs/plan/Pendientes.md) (formato colombiano de cifras, redondeo
  una vez por tramo, imputación intereses → capital, vacancia hasta el 10 de enero, pagos anticipados, laboral,
  tributario, pensional, agencias en derecho, fruto civil, gráficas del juzgado) y adopción de la API y del gestor de
  casos. Cinco puntos contradictorios se repreguntaron ([Preguntas abiertas](docs/despacho/Preguntas-Para-Abogado-Abiertas.md)).
- **Sprint 122:** identidad visual oficial. Logos en `app/assets/marca/`, ícono de ventana, monograma en el panel
  lateral, membrete con logo en PDF y Word, y la [guía de identidad](docs/identidad/GUIA_DE_IDENTIDAD.md) del
  equipo.
- **Noviembre (Sprints 117-121):** interés civil lineal confirmado por el despacho (el caso real Radicado 2224
  cuadra al centavo); costas sin intereses; usura sin extrapolar; horas extra, fruto civil y Suma Única con abonos
  en pantalla; tipo de proceso y título ejecutivo en el expediente.
- **Plataforma:** [parche del 17-nov](docs/historico/REVISION_PLATAFORMA_2026-11-17.md) revisado; el motor ya funciona sin base de
  datos (Sprint 130) y el despacho adoptó la API y el gestor de casos.
- **Esperando al despacho:** las 5 repreguntas del Sprint 131.

Historia completa en el [CHANGELOG](CHANGELOG.md).

## Licencia y seguridad

Código bajo [Apache 2.0](LICENSE). Para reportar una vulnerabilidad, ver [SECURITY.md](docs/SECURITY.md). Los logos
y la mascota de BASTIUM son la identidad del proyecto: no los uses para otro producto.

> **Mantenimiento:** cuando un sprint cambia lo que la aplicación hace, se actualizan este README,
> [Funcionalidades](docs/producto/FUNCIONALIDADES.md) y la [Guía de usuario](docs/usuario/GUIA_USUARIO.md) en el mismo PR.
