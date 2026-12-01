# Bastium · guía rápida (instalar y usar en 10 minutos)

## 1. Instalar (una sola vez)

1. Instale **Python 3.13 o superior** desde https://www.python.org/downloads/ y marque
   **«Add python.exe to PATH»** en la primera pantalla del instalador.
2. Descomprima el ZIP de Bastium en una carpeta **sin sincronización en la nube**, por ejemplo
   `C:\Bastium`.
3. Haga doble clic en **`Bastium.bat`** (en Mac o Linux: `./bastium.sh`).

La primera vez aparece una ventana pequeña: «Preparando Bastium…». Instala lo necesario (unos minutos,
con internet) y abre el navegador. Las siguientes veces abre en segundos, sin consola.

¿Quiere mirar antes de usar datos reales? Abra **`Bastium.bat demo`** (o `./bastium.sh demo`): usa una
carpeta aparte con casos ficticios.

Opcional y recomendado: **LibreOffice** (para el PDF del paquete de evidencia) y `pip install pypdf`
(para leer el texto de anexos y estados en PDF).

## 2. Dónde quedan los datos

En su equipo, fuera de la carpeta del programa:
- Windows: `%LOCALAPPDATA%\Bastium` · Mac/Linux: `~/.local/share/Bastium`

Allí están la base (`bastium_gestor.db`), una carpeta por caso (documentos, anexos, expediente, correos
del juzgado), los formatos del despacho, el corpus de conocimiento, los correos listos para enviar
(`salida_correo`) y `bastium.toml` (configuración). Active el cifrado de disco del sistema (BitLocker o
FileVault) y programe cada día la copia de seguridad: `python -m bastium respaldar`.

## 3. Configurar el despacho (bastium.toml)

Abra `bastium.toml` con el Bloc de notas y complete al menos:

```toml
[despacho]
nombre = "Bastium · La ciencia de resolver lo complejo"
ciudad = "Neiva"
abogado = "Nombre del abogado"
abogado_documento = "1.075.000.000"
abogado_genero = "M"          # F o M, para «identificado/identificada»
tarjeta_profesional = "000.000"
correo = "correo inscrito en el Registro Nacional de Abogados"

[envio]
modo = "bandeja_eml"          # el borrador llega como correo listo para abrir y enviar
```

En **Ajustes → Usuarios** registre a cada abogado con su correo: el responsable de un caso recibe sus
avisos y sus borradores.

## 4. Subir los formatos del despacho (una vez por formato)

**Plantillas → Subir o actualizar un formato.** Bastium lee las `{{ variables }}` del Word, marca en
verde las que conoce y en rojo las que no. Corrija en Word, súbalo otra vez con la misma clave y pulse
**Aprobar para casos reales**. La convención completa está en [GUIA_FORMATOS.md](GUIA_FORMATOS.md) y en
**Plantillas → Guía de variables (.docx)**. Mientras no suba un formato, Bastium usa su plantilla base.

## 5. Trabajar un caso

1. **Nuevo caso** → cliente, tipo de proceso y el relato tal como lo contó. Bastium propone los datos,
   **cada uno con la frase que lo respalda** (con IA o, sin ella, con reglas prudentes). Desmarque lo que
   no corresponda y aplique.
2. Arriba de la ficha verá las **etapas**, el **siguiente paso**, lo que falta para liquidar, el próximo
   vencimiento y los documentos de la etapa.
3. Complete los datos que falten. **Con los datos completos, la liquidación y los plazos de prescripción
   y caducidad se calculan solos**; cada abono que registre recalcula el saldo.
4. **Anexos**: suba el título, los recibos, los registros civiles… Bastium sugiere fecha y clase, los
   numera por fecha y arma la **línea de tiempo** del caso.
5. **Preguntas jurídicas**: «Preparar y resolver con el corpus». Lo que quede abierto puede exportarlo
   a NotebookLM (sin datos personales) y pegar la respuesta: Bastium comprueba cada cita.
6. **Borrador blindado**: elija el escrito y pulse el botón. Bastium calcula, responde las preguntas,
   redacta las secciones argumentativas (si hay IA), verifica cada dato, **ataca el escrito como lo haría
   la contraparte** y le entrega al responsable un correo con el .docx editable y cómo blindarlo.
7. Después de firmar y radicar, suba la **versión final** en la pantalla de blindaje: Bastium mide qué
   corrigió para mejorar el formato.

## 6. Buscador de actualizaciones procesales

- **Radicado de 23 dígitos**: consulta pública de la Rama Judicial (sin CAPTCHA ni credenciales).
- **Sin radicado o con micrositio del juzgado**: pegue el enlace https; Bastium avisa cuando aparece un
  documento nuevo que menciona su radicado.
- **Carpeta del expediente** compartida por OneDrive: sincronícela y pegue la ruta.
- **Buzón judicial**: complete `[buzon]` en `bastium.toml` y la variable `BASTIUM_BUZON_CLAVE`; los
  correos de los juzgados se leen sin marcarlos ni borrarlos y se unen al caso por el radicado.
- **Si el portal falla**: en Actuaciones → «Importar de la Consulta de Procesos», pegue la tabla o suba el
  JSON/CSV.

Todo entra como **actuación propuesta** con un término **provisional**. Al confirmar la fecha real de
notificación quedan los términos definitivos.

## 7. Clientes y calidad

En **Clientes**, cada uno muestra hace cuántos días no sabe de su caso. Al registrar un contacto puede
anotar la calificación del cliente, cuánto tardó la respuesta y si algo salió mal. La ficha muestra la
**trazabilidad** completa (contactos, compromisos, documentos, entregas, actuaciones).

**Calidad** reúne los indicadores del periodo, el Pareto de fallas y los eventos abiertos; cada evento se
cierra con su causa raíz y la acción de mejora. Informe en Markdown o CSV: `python -m bastium calidad 30`.

## 8. Inteligencia artificial (opcional)

Sin IA Bastium funciona completo. Para activarla, cree una variable de entorno con su llave y reinicie:

| Proveedor | Variable | Dónde obtener la llave |
|---|---|---|
| Google Gemini | `GEMINI_API_KEY` | Google AI Studio |
| Anthropic Claude | `ANTHROPIC_API_KEY` | console.anthropic.com |
| Qwen (Alibaba) | `DASHSCOPE_API_KEY` | Alibaba Cloud Model Studio |
| Local y gratis | — | instale Ollama (ollama.com) y ejecute `ollama pull qwen2.5:7b-instruct` |

Antes de enviar texto a la nube, Bastium reemplaza nombres y documentos por marcadores y respeta un tope
diario de tokens. La IA nunca calcula ni escribe cifras; quien ataca el escrito es un proveedor distinto
del que lo redactó.

## 9. Órdenes útiles

| Orden | Para qué |
|---|---|
| `python -m bastium app documentos` | abrir solo un aplicativo (casos, clientes, documentos, vigilancia, conocimiento, calidad…) |
| `python -m bastium formatos C:\Formatos` | registrar de una vez los .docx de una carpeta |
| `python -m bastium diagnostico BAS-2026-0001` | etapa, faltantes y siguiente paso de un caso |
| `python -m bastium borrador BAS-2026-0001 poder_especial` | producir y entregar un borrador blindado |
| `python -m bastium importar-actuaciones BAS-2026-0001 tabla.csv` | actuaciones descargadas del portal |
| `python -m bastium vigilar` | revisar todos los expedientes (para el Programador de tareas) |
| `python -m bastium estado` | carpeta, módulos, IA y conteos |

## 10. Si algo falla

- La ventana de carga dice qué pasó; el detalle técnico queda en `logs/arranque.log`.
- El registro de la aplicación está en la carpeta de datos, `registros/bastium.log`.
- Una fuente de vigilancia que falla tres veces queda en pausa y avisa; revise el expediente a mano o
  importe las actuaciones mientras tanto.
