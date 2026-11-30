# Bastium · guía rápida (instalar y usar en 10 minutos)

## 1. Instalar (una sola vez)

1. Instale **Python 3.13 o superior** desde https://www.python.org/downloads/ y marque
   **«Add python.exe to PATH»** en la primera pantalla del instalador.
2. Descargue Bastium (botón verde **Code → Download ZIP** en GitHub, o el ZIP que le enviaron) y
   descomprímalo en una carpeta sin sincronización, por ejemplo `C:\Bastium`.
3. Haga doble clic en **`Bastium.bat`** (en Mac o Linux: `./bastium.sh`).

La primera vez aparece una ventana pequeña: «Preparando Bastium…». Instala lo necesario (unos minutos,
con internet) y abre el navegador. Las siguientes veces abre en segundos. No aparece la consola.

¿Quiere mirar antes de usar datos reales? Abra **`Bastium.bat demo`** (o `./bastium.sh demo`): usa una
carpeta aparte con dos casos ficticios.

## 2. Dónde quedan los datos

En su equipo, fuera de la carpeta del programa:
- Windows: `%LOCALAPPDATA%\Bastium` · Mac/Linux: `~/.local/share/Bastium`

Allí están la base (`bastium_gestor.db`), las carpetas de cada caso con sus documentos y su expediente,
las plantillas que usted edite, el corpus de conocimiento y `bastium.toml` (configuración).
Copia de seguridad: `python -m bastium respaldar` (o programe esa orden cada día).

## 3. Configurar el despacho (bastium.toml)

Abra `bastium.toml` con el Bloc de notas y complete:

```toml
[despacho]
nombre = "Bastium · La ciencia de resolver lo complejo"
ciudad = "Neiva"
abogado = "Nombre del abogado"
abogado_documento = "1.075.000.000"
abogado_genero = "M"          # F o M, para «identificado/identificada»
tarjeta_profesional = "000.000"
correo = "correo inscrito en el Registro Nacional de Abogados"
```

## 4. Trabajar un caso

1. **Nuevo caso** → elija o cree el cliente, el tipo de proceso y pegue el relato tal como lo contó.
2. Bastium muestra lo que leyó, **cada dato con la frase que lo respalda**. Desmarque lo que no
   corresponda y aplique.
3. En la ficha del caso verá **lo que falta**, en orden. Al completar las fechas, Bastium calcula la
   prescripción y la caducidad.
4. Al digitar valores, los puntos de miles se ponen solos y la **cifra aparece en letras** debajo.
5. **Liquidación**: elija la fecha de corte, escriba los abonos (una línea por abono: `15/01/2026; 100.000`)
   y pulse «Liquidar y sellar». Queda la tabla y su huella de verificación.
6. **Documentos**: elija el escrito (los de la etapa actual aparecen con ★) y pulse «Generar y verificar».
   Descargue el .docx, revíselo y fírmelo. El informe del verificador dice qué revisar.
7. **Vigilancia**: escriba el radicado de 23 dígitos. Si el juzgado compartió el expediente por OneDrive,
   sincronícelo en su equipo y pegue la ruta de esa carpeta: cada documento nuevo se copia al caso.

Cuando el juzgado actúe, recibirá un **aviso** con el término provisional, el análisis (si hay IA) y el
borrador. Al saber la fecha real de notificación, **confírmela**: ahí quedan los términos definitivos.

## 5. Clientes: contacto semanal

En **Clientes** cada uno muestra hace cuántos días no sabe de su caso (rojo: más de 7). En la ficha del
caso hay un **mensaje de estado** listo para copiar y enviar por WhatsApp o correo; después registre el
contacto y los compromisos (qué debe traer el cliente y para cuándo).

## 6. Conocimiento y NotebookLM

1. En **Conocimiento → Cargar fuente**, suba los códigos, leyes y sentencias que más usa, por área,
   **copiados de la fuente oficial** (Secretaría del Senado, Corte Constitucional, Rama Judicial).
2. Las preguntas devuelven el **fragmento exacto** con su artículo.
3. Para NotebookLM: «Preparar paquete» crea una carpeta por área con las fuentes y las instrucciones;
   súbala a su cuaderno. Cuando el cuaderno responda, pegue la respuesta en «Comprobar citas»: Bastium
   marca las citas que no puede respaldar.

## 7. Inteligencia artificial (opcional)

Sin IA Bastium funciona completo. Para activarla, cree una variable de entorno con su llave y reinicie:

| Proveedor | Variable | Dónde obtener la llave |
|---|---|---|
| Google Gemini | `GEMINI_API_KEY` | Google AI Studio |
| Anthropic Claude | `ANTHROPIC_API_KEY` | console.anthropic.com |
| Qwen (Alibaba) | `DASHSCOPE_API_KEY` | Alibaba Cloud Model Studio |
| Local y gratis | — | instale Ollama (ollama.com) y ejecute `ollama pull qwen2.5:7b-instruct` |

Windows: Inicio → «variables de entorno» → Variables de usuario → Nueva. Bastium reemplaza nombres y
documentos por marcadores antes de enviar texto a la nube y tiene un tope diario de tokens
(`presupuesto_tokens_diario` en `bastium.toml`).

## 8. Avisos por correo o Telegram (opcional)

En `bastium.toml`, sección `[notificaciones]`. La clave del correo va en la variable `BASTIUM_SMTP_CLAVE`
y el token de Telegram en `TELEGRAM_BOT_TOKEN`. Por esos canales solo viaja el código del caso, el tipo
de novedad y la fecha de vencimiento; el detalle se abre en Bastium.

## 9. Si algo falla

- La ventana de carga dice qué pasó; el detalle técnico queda en `logs/arranque.log`.
- `python -m bastium estado` muestra carpeta, módulos, IA y conteos.
- El registro de la aplicación está en la carpeta de datos, `registros/bastium.log`.
