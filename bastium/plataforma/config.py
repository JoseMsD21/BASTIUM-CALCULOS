"""Configuración del despacho: un archivo `bastium.toml` en la carpeta de datos.

La carpeta de datos vive FUERA del repositorio (los datos de clientes nunca se versionan):
- Windows: `%LOCALAPPDATA%\\Bastium`
- Linux/macOS: `~/.local/share/Bastium`
- O la que indique la variable `BASTIUM_DATOS`.

Las llaves de los servicios de IA se leen de variables de entorno (recomendado) o del
archivo `bastium.toml` de la carpeta de datos, que el sistema operativo protege por usuario.
"""

from __future__ import annotations

import os
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PLANTILLA_TOML = """\
# Configuración de Bastium. Edite y reinicie. Las líneas con # son comentarios.

[despacho]
nombre = "Bastium · La ciencia de resolver lo complejo"
ciudad = "Neiva"
abogado = ""
abogado_documento = ""
abogado_genero = "M"            # F o M: concordancia «identificada/identificado»
tarjeta_profesional = ""
correo = ""                     # el inscrito en el Registro Nacional de Abogados

[servidor]
puerto = 8765

[modulos]
# Módulos habilitados por la licencia. Cada uno funciona solo o junto a los demás.
habilitados = ["calculos", "casos", "clientes", "conocimiento", "documentos",
               "verificador", "vigilancia", "agentes", "calidad"]

[clientes]
dias_maximos_sin_contacto = 7

[ia]
# Sin llaves configuradas, Bastium funciona completo en modo determinista (sin IA).
seudonimizar = true             # reemplaza nombres y documentos antes de enviar a la nube
presupuesto_tokens_diario = 400000
# Cadena por nivel de complejidad: se usa el primer proveedor que tenga llave.
# Verifique los nombres de modelo vigentes en la consola de cada proveedor.
bajo  = ["ollama:qwen2.5:7b-instruct", "gemini:gemini-2.5-flash-lite",
         "anthropic:claude-haiku-5-5"]
medio = ["gemini:gemini-2.5-flash", "qwen:qwen-plus", "anthropic:claude-sonnet-5-5"]
alto  = ["gemini:gemini-2.5-pro", "anthropic:claude-opus-5-5", "qwen:qwen-max"]
# El verificador usa un proveedor DISTINTO del que redactó (no se califica a sí mismo).
verificador = ["anthropic:claude-sonnet-5-5", "gemini:gemini-2.5-pro", "qwen:qwen-max"]

[ia.proveedores]
# Las llaves también pueden ir en variables de entorno:
# GEMINI_API_KEY, ANTHROPIC_API_KEY, DASHSCOPE_API_KEY (Qwen), OPENAI_API_KEY.
ollama_url = "http://127.0.0.1:11434/v1"
qwen_url = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
openai_url = "https://api.openai.com/v1"

[notificaciones]
correo_smtp = ""        # p. ej. smtp.gmail.com:587
correo_usuario = ""
correo_destino = ""
telegram_chat_id = ""   # el token va en la variable TELEGRAM_BOT_TOKEN

[vigilancia]
intervalo_horas = 6
pausa_entre_consultas_segundos = 3

[buzon]
# Buzón judicial del despacho (IMAP sobre TLS, solo lectura). Vacío = desactivado.
# La contraseña va en la variable de entorno BASTIUM_BUZON_CLAVE.
servidor = ""           # p. ej. outlook.office365.com o imap.gmail.com
usuario = ""
puerto = 993
carpeta = "INBOX"

[envio]
# Cómo llega el borrador verificado al abogado responsable:
#   bandeja_eml  = correo .eml listo para abrir y enviar (nada sale del equipo)
#   enlace_local = correo sin adjuntos con la ruta del documento
#   adjunto_smtp = envía el .docx por el SMTP del despacho (solo servidor propio)
modo = "bandeja_eml"

[calidad]
horas_respuesta_maximas = 48    # una respuesta al cliente más lenta genera un evento
"""

ENV_LLAVES = {
    "gemini": "GEMINI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "qwen": "DASHSCOPE_API_KEY",
    "openai": "OPENAI_API_KEY",
}


def carpeta_datos_por_defecto() -> Path:
    if env := os.environ.get("BASTIUM_DATOS"):
        return Path(env)
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Bastium"
    return Path.home() / ".local" / "share" / "Bastium"


@dataclass
class Config:
    carpeta: Path
    datos: dict[str, Any] = field(default_factory=dict)

    @property
    def ruta_bd(self) -> Path:
        return self.carpeta / "bastium_gestor.db"

    @property
    def carpeta_casos(self) -> Path:
        return self.carpeta / "casos"

    @property
    def carpeta_corpus(self) -> Path:
        return self.carpeta / "corpus"

    @property
    def carpeta_plantillas(self) -> Path:
        return self.carpeta / "plantillas"

    @property
    def carpeta_respaldos(self) -> Path:
        return self.carpeta / "respaldos"

    @property
    def carpeta_registros(self) -> Path:
        return self.carpeta / "registros"

    def seccion(self, nombre: str) -> dict[str, Any]:
        actual: Any = self.datos
        for parte in nombre.split("."):
            actual = actual.get(parte, {}) if isinstance(actual, dict) else {}
        return actual if isinstance(actual, dict) else {}

    def valor(self, seccion: str, clave: str, defecto: Any = None) -> Any:
        return self.seccion(seccion).get(clave, defecto)

    def llave(self, proveedor: str) -> str | None:
        """Llave de API: primero la variable de entorno, luego el archivo."""
        env = ENV_LLAVES.get(proveedor)
        if env and os.environ.get(env):
            return os.environ[env]
        return self.valor("ia.proveedores", f"{proveedor}_api_key") or None

    @property
    def modulos(self) -> frozenset[str]:
        return frozenset(self.valor("modulos", "habilitados", []))


def cargar_config(carpeta: Path | None = None) -> Config:
    """Crea la carpeta y el archivo de configuración la primera vez; luego los lee."""
    carpeta = Path(carpeta) if carpeta else carpeta_datos_por_defecto()
    for sub in ("casos", "corpus", "plantillas", "respaldos", "registros"):
        (carpeta / sub).mkdir(parents=True, exist_ok=True)
    archivo = carpeta / "bastium.toml"
    if not archivo.exists():
        archivo.write_text(PLANTILLA_TOML, encoding="utf-8")
    with archivo.open("rb") as f:
        datos = tomllib.load(f)
    return Config(carpeta=carpeta, datos=datos)
