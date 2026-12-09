"""Configuración del despacho: un archivo `bastium.toml` en la carpeta de datos.

La carpeta de datos vive FUERA del repositorio (los datos de clientes nunca se versionan):
- Windows: `%LOCALAPPDATA%\\Bastium`
- Linux/macOS: `~/.local/share/Bastium`
- O la que indique la variable `BASTIUM_DATOS`.

En esta fase el gestor no tiene ninguna salida hacia afuera: sin IA externa, correo, Telegram
ni buzón. Esas secciones se agregan con sus módulos, cuando estén el cifrado y los roles
(Sprint 131, bloque P; ADR-009).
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

[vigilancia]
intervalo_horas = 6
pausa_entre_consultas_segundos = 3

[calidad]
horas_respuesta_maximas = 48    # una respuesta al cliente más lenta genera un evento

[respaldos]
# Copia cifrada automática cada día (Sprint 131, bloque P). Configúrela en Ajustes → Respaldos.
carpeta = ""                    # vacío: la subcarpeta «respaldos» de esta carpeta de datos
segunda_carpeta = ""            # copia fuera del equipo: memoria USB, disco externo o carpeta
                                # sincronizada (va cifrada). Ejemplo: "E:/Respaldos Bastium"
conservar = 30                  # respaldos que se guardan en cada carpeta (los más recientes)
horas_entre_respaldos = 24
dias_entre_pruebas = 90         # prueba de restauración trimestral
"""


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
