# Contribuir a BASTIUM

Gracias por tu interés en contribuir a BASTIUM. Esta guía explica cómo levantar el entorno de
desarrollo, correr las pruebas, la convención de commits del repositorio y cómo proponer un sprint
nuevo.

> Antes de contribuir código, lee el aviso legal en [SECURITY.md](docs/SECURITY.md) y en la parte
> superior de este [README](README.md): BASTIUM calcula montos con efectos jurídicos reales.

## Levantar el entorno

Requiere Python 3.13 o más nuevo; **recomendado 3.15** (`py -3.15 -m venv .venv`). La CI corre en 3.13, 3.14
y 3.15. Si `pip install` de `PySide6` se queda sin avanzar, borra el `.venv` y créalo de nuevo con 3.15 o 3.13. Instala
con `pip install --prefer-binary -r requirements.txt`: si un paquete aún no publicó su versión precompilada para tu
Python (pasó con lxml 6.2.1 en 3.14 y 3.15), pip usa la anterior en vez de intentar compilarlo y fallar.

```bash
# 1. Clona el repositorio y entra a la carpeta
git clone https://github.com/JoseMsD21/BASTIUM-CALCULOS.git
cd BASTIUM-CALCULOS

# 2. Crea y activa un entorno virtual
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

# 3. Instala las dependencias
pip install -r requirements.txt
```

## Correr las pruebas

```bash
python -m pytest
```

Para correr solo un archivo o un test puntual:

```bash
python -m pytest tests/engine/interest/test_legal_rates.py -v
python -m pytest -k "nombre_del_test"
```

Las pruebas de vistas (PySide6) instancian widgets reales y necesitan un display; si corres en un
entorno sin uno (una terminal remota, WSL sin X, o CI), exporta `QT_QPA_PLATFORM=offscreen` antes de
correr `pytest`.

### Dónde va cada prueba

`tests/` es un **espejo de `app/`**: la prueba de `app/<ruta>/<modulo>.py` vive en
`tests/<ruta>/test_<modulo>.py`. Ejemplos:

| Código | Prueba |
|---|---|
| `app/engine/liquidation/engine.py` | `tests/engine/liquidation/test_engine.py` |
| `app/engine/temporal/calendar.py` | `tests/engine/temporal/test_calendar.py` |
| `app/services/reajuste_anual.py` | `tests/services/test_reajuste_anual.py` |
| `app/views/abonos.py` | `tests/views/test_abonos.py` |
| `database/…` (y `database/migraciones/…`), `scripts/…`, `config/…` | `tests/database/` (y `tests/database/migraciones/`), `tests/scripts/`, `tests/config/` |

Además:
- `tests/casos/`: casos completos que cruzan varios módulos (un expediente de punta a punta, un caso real del
  despacho).
- `tests/proyecto/`: reglas del proyecto (arquitectura del motor, documentación, instalador, versión).
- Si el archivo de pruebas de un módulo crece demasiado (más de ~1.500 líneas), se convierte en carpeta con un archivo
  por área o tema, un `ayudas.py` con los ayudantes y un `conftest.py` con las fixtures. Así están
  `tests/services/area_strategy/`, `tests/views/obligaciones/` y `tests/views/expediente_detalle/`.
- No hace falta `__init__.py` (pytest usa `--import-mode=importlib`).
- Toda prueba corre sobre una base SQLite en memoria (fixture de `tests/conftest.py`), nunca sobre `bastium.db`. Una
  conexión que quede abierta es un **error** (`pyproject.toml`).

### Dónde va cada archivo

Qué hay en la raíz del repositorio:

| Carpeta o archivo | Qué es |
|---|---|
| `app/` | La aplicación: motor de cálculo (`engine/`), pantallas (`views/`), servicios, reportes y recursos visuales (`assets/`: fuentes, logos, íconos y temas) |
| `database/` | Modelos y sesión de la base SQLite, y sus migraciones (`database/migraciones/`, que la app aplica sola al arrancar) |
| `config/` | Política global de redondeo `Decimal` |
| `scripts/` | Herramientas que se corren a mano o desde GitHub: sincronización del tablero (`sincronizar_tablero.py`), recálculo de liquidaciones históricas, medición de velocidad del motor (`benchmark_motor_rendimiento.py`) y el ejemplo de liquidación (`generar_liquidacion_demo.py`, que deja su PDF en `salidas/`, ignorada por git) |
| `tests/` | Pruebas (espejo de `app/`, ver arriba) |
| `docs/` | Documentación, por carpetas temáticas (índice en [docs/README.md](docs/README.md)) |
| `instalador/` | Instalador de Windows (lo abre `Instalar BASTIUM.bat`) |
| `.github/` | CI, plantillas de issues y PR, flujo del tablero |
| `main.py`, `BASTIUM.pyw` | Arranque de la aplicación (`BASTIUM.pyw` es el del acceso directo, sin consola, y guarda los errores en `%LOCALAPPDATA%\BASTIUM\bastium.log`) |
| `Iniciar BASTIUM.bat`, `Instalar BASTIUM.bat` | Abrir la aplicación e instalarla en el equipo del despacho |
| `requirements-app.txt`, `requirements.txt` | Componentes de la aplicación; los de desarrollo incluyen los de la aplicación más pruebas y ruff |
| `pyproject.toml` | Configuración de ruff y de pytest |

Dentro de `app/`:

| Carpeta | Qué va ahí |
|---|---|
| `engine/` | El motor de cálculo puro (sin base de datos ni pantallas, ADR-008), por tema: `temporal/` (fechas, calendario judicial, términos, prescripción y generadores de cuotas), `interest/` (tasas e intereses), `indexation/`, `liquidation/`, `labor/`, `civil/`, `tax/`, `costs/`, `currency/`, `audit/`, `math/` (redondeo) y `reports/` (los datos de los reportes: tablas y resúmenes, sin formato) |
| `reports/` | Los documentos que se entregan: PDF, Word, gráficas y textos explicativos, armados con los datos de `engine/reports/` |
| `services/` | Lo que une el motor con la base de datos: reglas por área, parámetros legales, recálculos |
| `views/` | Las pantallas (PySide6) |
| `domain/` | Tipos del dominio jurídico compartidos (radicado, abonos) |
| `gestor/` | El gestor de casos del despacho, que entra por fases (ADR-010): `nucleo/` (huella de verificación, reloj, texto, fechas, dinero y el calendario, que es una capa sobre `engine/temporal/`), `plataforma/` (su base SQLite, bitácora, usuarios, licencias, respaldos), `motor.py` (única puerta al motor de cálculo), `casos/`, `clientes/`, `conocimiento/`, `extraccion/`, `documentos/` (escritos `.docx` desde plantillas), `verificador/`, `flujo/` (del caso al borrador verificado, que queda como `.eml` en el equipo), `vigilancia/` (consulta pública del expediente, carpeta sincronizada e importación manual), `calidad/`, `sistema.py` (arma todos los servicios), `web/` (interfaz local en 127.0.0.1), `__main__.py` (el lanzador `python -m app.gestor`, que hasta el bloque P solo abre la demostración) y `agentes/` (la IA, hoy sin ningún proveedor) |
| `core/` | Piezas transversales: formato de cifras, montos en letras, apariencia, constantes |
| `assets/` | Fuentes, logos, íconos y temas |

El orden del repositorio lo vigilan pruebas en `tests/proyecto/`; si una falla, el mensaje dice qué mover:

| Regla | Prueba |
|---|---|
| Cada carpeta de `tests/` tiene su par en el código (salvo `casos/` y `proyecto/`); en `tests/` solo van `test_*.py`, `conftest.py` y `ayudas.py`, y ninguna prueba suelta en su raíz | `test_estructura.py` |
| En la raíz del repositorio y en `docs/` solo están las carpetas y archivos de su lista. Un documento nuevo va en la carpeta temática que corresponda (índice en [docs/README.md](docs/README.md)) | `test_estructura.py` |
| Ningún enlace entre documentos queda roto (archivo ni título) | `test_enlaces_docs.py` |
| Todo módulo del código se alcanza desde la aplicación o un script; uno que solo usan las pruebas cuenta como sin usar | `test_codigo_alcanzable.py` |

Si un cambio de estructura es intencional (una carpeta nueva, un archivo nuevo en la raíz), se actualiza la lista de
la prueba **y** esta sección en el mismo PR. Un cálculo del motor cuya pantalla llega en otra tarjeta se anota en
`SIN_CONECTAR` (`test_codigo_alcanzable.py`) con el número de esa tarjeta; esa lista solo puede achicarse.

## Lint

El repositorio usa [ruff](https://docs.astral.sh/ruff/) como linter/formatter (configurado en
`pyproject.toml`: line-length 99, reglas `E`/`F`/`I`/`UP`/`B`, y versión de destino Python 3.13, la mínima que
soporta BASTIUM, para que ni el formateador ni las correcciones automáticas usen sintaxis que 3.13 no entiende):

```bash
python -m ruff check .   # errores
python -m ruff format .  # formato: déjalo aplicado antes de subir
```

El CI revisa las dos cosas: un error de ruff o un archivo sin formatear hace fallar el PR (el formato se exige desde
el 2026-12-08). Si falla por formato, basta con correr `python -m ruff format .` y subir el cambio.

## Flujo de trabajo del equipo (paso a paso)

`main` está protegida: **nadie sube cambios directamente a `main`**. Todo cambio entra mediante un
Pull Request (PR) que el responsable del proyecto (@JoseMsD21) revisa y aprueba antes de integrarse.
La CI (ruff, formato y pytest con cobertura mínima de 90%) también debe estar en verde.

### Una sola vez (configuración inicial)

1. Acepta la invitación al repositorio que llega a tu correo de GitHub.
2. Clona el repositorio y levanta el entorno (sección "Levantar el entorno" arriba).
3. Configura tu identidad en git (los commits quedan firmados con estos datos):

   ```bash
   git config user.name "Tu Nombre"
   git config user.email "tu-correo-de-github@ejemplo.com"
   ```

### Cada vez que vayas a hacer un cambio

1. **Parte siempre de `main` actualizada:**

   ```bash
   git checkout main
   git pull origin main
   ```

2. **Crea una rama nueva** con un nombre que diga qué haces (`tipo/descripcion-corta`):

   ```bash
   git checkout -b fix/redondeo-intereses-laboral
   ```

3. **Haz tus cambios y pruébalos localmente** antes de commitear:

   ```bash
   python -m ruff check .
   python -m pytest
   ```

4. **Commitea** siguiendo la [convención de commits](#convención-de-commits):

   ```bash
   git add app/engine/interest/archivo1.py tests/engine/interest/test_archivo1.py
   git commit -m "fix: corregir redondeo de intereses moratorios en liquidacion laboral"
   ```

   Agrega los archivos por nombre (no uses `git add .` a ciegas): así evitas subir por error
   `bastium.db`, respaldos o archivos locales.

5. **Sube tu rama** (nunca `main`):

   ```bash
   git push -u origin fix/redondeo-intereses-laboral
   ```

6. **Abre el Pull Request** en GitHub: entra al repositorio, pulsa "Compare & pull request" y llena
   la plantilla (qué cambia, por qué, cómo lo probaste y el checklist). Si tu cambio toca un cálculo
   legal, cita la norma o el artículo.

7. **Espera la revisión.** El responsable puede pedir cambios: hazlos en la misma rama, repite los
   pasos 3-5 (el PR se actualiza solo) y avísale. Cuando lo apruebe y la CI esté en verde, él
   integra el PR.

8. **Limpia tu entorno** después de que se integre:

   ```bash
   git checkout main
   git pull origin main
   git branch -d fix/redondeo-intereses-laboral
   ```

### Tablero Kanban

El trabajo se organiza en el tablero [BASTIUM - Kanban](https://github.com/users/JoseMsD21/projects/1) (público; los
colaboradores tienen rol **Write** para mover tarjetas). **Estados, etiquetas, asignación, revisión y bloqueos están
en [docs/equipo/FLUJO_DE_TRABAJO.md](docs/equipo/FLUJO_DE_TRABAJO.md)**: léelo antes de tomar tu primera tarea. Lo esencial:

- **Una tarjeta = un issue = una rama = un PR**, con `Closes #N` en la descripción del PR.
- Estados: Backlog → Listo (máx. 5) → En progreso → En revisión, más Bloqueado. Son los mismos que usa
  `docs/plan/Pendientes.md` en el título de cada sprint, y los dos se mantienen sincronizados. Al integrar, la
  tarjeta se archiva y el sprint pasa a `docs/plan/Sprints-Terminados.md`.
- Para tomar una tarea: asígnatela y muévela a "En progreso" a la vez. Una tarea a la vez.
- El PR lleva **notas de entrega** (qué cambió, por qué, qué documentar y cómo probarlo).
- Las tarjetas **se mueven solas** al asignar, abrir el PR, bloquear o integrar (flujo *Sincronizar tablero*); cada
  issue muestra su columna con una etiqueta `estado:*`.

### Google Drive del equipo

- [Actas y avances](https://drive.google.com/drive/project/1Vf9_sVuHZXNbO3Z8IKPsw2zZyB8jVodV): actas de reunión, avances semanales, soporte de las respuestas del despacho.
- [Propuestas, mockups y auditorías](https://drive.google.com/drive/folders/1ZYauFW9pEKFfjMCC1RIHtDJ2pwrut78f): material de trabajo del equipo.

Drive es para conversar y proponer; **el repositorio es la fuente de verdad**. Lo que se decide en Drive se pasa a un
issue del tablero o a la documentación del repo.

Detalle y ritmo de reuniones en [docs/historico/PLAN_INTEGRACION_NOVIEMBRE.md](docs/historico/PLAN_INTEGRACION_NOVIEMBRE.md#5-forma-de-trabajo-kanban).

### Reglas importantes

- **Un PR = un cambio con un solo propósito.** PRs pequeños se revisan más rápido.
- **No subas datos reales de clientes ni expedientes.** Este repositorio es público. Tampoco subas
  `bastium.db` (ni ningún `*.db`), `backups/`, PDFs/Excel generados con datos reales ni la carpeta
  `.venv` (ya están en `.gitignore`; si git te los ofrece, detente y consulta).
- **No subas secretos** (contraseñas, tokens, claves).
- **No reescribas el historial** de una rama ya publicada (`push --force`) sin acordarlo antes.
- Si tu rama quedó atrás de `main` (GitHub no deja integrar hasta ponerla al día) o avisa de conflictos, trae los cambios con
  `git fetch origin` y `git merge origin/main` en tu rama, resuelve los conflictos, vuelve a correr
  los tests y haz `git push`. Si no sabes resolverlos, pide ayuda antes de forzar nada.
- Si la CI falla, abre el detalle del check fallido en el PR, corrige en tu rama y vuelve a subir.

### Permisos y reglas de `main`

Configuración real en GitHub, verificada el 2026-11-23. Si cambias algo en *Settings*, actualiza esta sección en el
mismo PR.

**Roles en el repositorio:**

| Persona | Rol | Puede | No puede |
|---|---|---|---|
| @JoseMsD21 | Admin (responsable del proyecto) | Todo, incluida la configuración | — |
| Colaboradores del equipo | **Write** | Crear ramas, subir a sus ramas, abrir y comentar PR, gestionar issues | Subir a `main`, cambiar la configuración, saltarse las reglas |

**Regla "Main"** (*Settings → Rules → Rulesets → Main*), activa sobre la rama principal:

- Todo cambio entra por **Pull Request**; nadie sube directo a `main`.
- No se puede borrar `main` ni reescribir su historia (`push --force`).
- **1 aprobación del dueño del código** (`.github/CODEOWNERS`: @JoseMsD21). La aprobación se invalida si se suben
  cambios nuevos, la última subida necesita aprobación propia y todos los comentarios deben quedar resueltos.
- **Checks obligatorios:** `test (3.13)`, `test (3.14)` y `test (3.15)` (ruff + pytest con cobertura ≥ 90 %). El 3.15
  se agregó el 2026-11-23 al volverse la versión principal.
- **La rama debe estar al día con `main`** antes de integrar (activado el 2026-11-23). Si `main` avanzó después de
  abrir tu PR, GitHub muestra el botón **"Update branch"**: púlsalo (o haz `git merge origin/main` en tu rama) y
  espera a que la CI vuelva a pasar. Así la CI prueba exactamente el código que va a quedar en `main` (evita
  errores como el del Sprint 104, cuando una combinación "sin conflicto" dejó código en la función equivocada).
- **Quién puede saltarse la regla:** solo el rol Admin, y solo al integrar un PR (`gh pr merge --admin`, o en GitHub el
  botón "Merge without waiting for requirements to be met (bypass rules)"), nunca subiendo directo.

**Excepción vigente — "opción B" para los PR del responsable:** como @JoseMsD21 es el único dueño del código y
GitHub no deja aprobar el PR propio, sus PR se integran con `--admin` **después de que la CI esté en verde**. Así se
integraron sus PR desde noviembre de 2026. Condiciones: la CI completa en verde (las tres versiones), el PR documenta qué cambia y
por qué, y nunca se usa para PR de otras personas (esos esperan la aprobación normal). Decisión del 2026-11-23: se
mantiene "por ahora"; para cumplir la regla de "aprobación de otra persona" sin excepción, basta agregar un
compañero en `.github/CODEOWNERS` (por ejemplo `* @JoseMsD21 @usuario`).

**Tablero Kanban:** que el proyecto sea público solo permite verlo. Para mover tarjetas, cada colaborador debe estar
en *tablero → ⋯ → Settings → Manage access* con rol **Write**. Desde el 2026-11-23 los colaboradores del repositorio
están agregados al tablero con **Write**. Al sumar a alguien nuevo al equipo, agrégalo en los dos lugares:
repositorio (*Settings → Collaborators*) y tablero (*Manage access*).

**Cómo verificarlo tú mismo:**

```bash
gh api repos/JoseMsD21/BASTIUM-CALCULOS/collaborators --jq '.[] | {login, role_name}'
gh api repos/JoseMsD21/BASTIUM-CALCULOS/rulesets/27289585 --jq '.rules'
```

## Versiones

BASTIUM usa [Versionado Semántico](https://semver.org/lang/es/) en su forma previa a 1.0: `0.MENOR.PARCHE`. El número
vive en `app/_version.py` (única fuente) y se sube **a mano, en un PR propio**, cuando se cierra un hito.

**Cuándo se sube:**

| Versión | Cuándo | Qué la marca |
|---|---|---|
| 0.2.0 | 2026-12-02 | Todo lo construido desde la 0.1.0 (Sprints 29 a 131 en curso) |
| 0.3.0 | Diciembre de 2026, sin esperar el cierre del Sprint 131 | Gestor de casos en modo demostración, reorganización del repositorio y los bloques del Sprint 131 ya integrados (A, B, E y G completos; partes de D, F, H y J) |
| 0.4.0 | Al cerrar el Sprint 131 | El resto de sus bloques integrados o descartados (respuestas del despacho del 27 y el 29/11/2026) |
| 0.5.0 | Al terminar lo que pidió el despacho para después del 131 | Pantalla de carga sin consola, separadores de miles al escribir, cifra en letras e identidad en documentos |
| 0.6.0 y siguientes | Una por cada fase de la plataforma que falte (Sprint 123): gestor con datos reales, API | Cada fase integrada con sus pruebas |
| 1.0.0 | Cuando el despacho valide la aplicación con casos reales | Primera versión estable para uso en procesos |
| 0.x.**y** (parche) | Cuando haga falta | Solo correcciones urgentes sobre la versión publicada, sin funciones nuevas |

**Cómo se publica una versión:**

1. Rama `release/vX.Y.Z`: subir `__version__` en `app/_version.py` y en `tests/proyecto/test_version.py`, la insignia de versión
   del `README.md`, y en `CHANGELOG.md` convertir `[Unreleased]` en `## [X.Y.Z] - AAAA-MM-DD` con un resumen al
   inicio (y los enlaces de comparación al final).
2. PR normal; al integrarlo, etiquetar el commit de integración: `git tag -a vX.Y.Z -m "BASTIUM vX.Y.Z"` y
   `git push origin vX.Y.Z`.
3. Crear el lanzamiento en GitHub desde esa etiqueta, con el resumen del CHANGELOG como notas.

## Convención de commits

Los commits siguen un prefijo según el tipo de cambio, seguido de un resumen corto en español que
explica el *por qué* del cambio, no solo el *qué*:

- `feat:` — funcionalidad nueva.
- `fix:` — corrección de un bug.
- `docs:` — cambios de documentación únicamente.
- `test:` — cambios que solo agregan o corrigen pruebas.
- `chore:` — tareas de mantenimiento (dependencias, configuración, housekeeping) que no cambian
  comportamiento de la aplicación.
- `merge:` — cierre de un sprint completo, integrando en `main` el trabajo ya revisado de una rama o
  worktree de sprint (es el prefijo que usan casi todos los sprints recientes al cerrarse).
- `refactor:` — reestructuración de código existente sin cambiar su comportamiento observable.
- `perf:` — mejora de rendimiento (ej. resolver un patrón N+1 de consultas) sin cambiar comportamiento.
- `style:` — cambios de formato/estilo de código (espaciado, orden de imports) sin efecto funcional.
- `build:` — cambios al empaquetado, dependencias o pipeline de build/CI.

Ejemplo: `fix: corregir redondeo de intereses moratorios en liquidacion laboral`.

## Cómo proponer un sprint nuevo

El trabajo del proyecto se organiza en "sprints" documentados en [`Pendientes.md`](docs/plan/Pendientes.md).
Para proponer uno nuevo, agrega una sección al final del archivo siguiendo el mismo formato que los
sprints existentes, y crea su tarjeta en el tablero con la plantilla **"Tarjeta de sprint"** (*Issues → New issue*),
que pide las mismas partes:

- Un encabezado `## Sprint N — Título corto`.
- **Hallazgos:** qué problema o carencia motiva el sprint, con evidencia concreta (archivo, línea,
  comportamiento observado — no una intuición vaga).
- **Código nuevo a crear:** lista concreta de archivos o módulos a crear/modificar.
- **Definición de Hecho:** condiciones verificables (tests en verde, comportamiento específico
  confirmado) que indican que el sprint terminó.

No edites sprints ya cerrados salvo para corregir un hallazgo de su propio cierre; si encuentras un
problema nuevo relacionado con un sprint cerrado, ábrelo como un hallazgo dentro de un sprint futuro
en vez de reabrir el ya cerrado.

Si tu sprint introduce o cambia una **decisión de arquitectura** (no un detalle de UI ni un bugfix
puntual — ej. una librería nueva, un cambio en cómo se persisten los datos, una decisión de seguridad),
agrégala como un ADR nuevo en [docs/arquitectura/ARQUITECTURA_ADR.md](docs/arquitectura/ARQUITECTURA_ADR.md).

## Al contribuir

Al enviar una contribución (issue, pull request, o cualquier otro aporte), aceptas que se licencie
bajo los mismos términos del proyecto: [Apache License 2.0](LICENSE).
