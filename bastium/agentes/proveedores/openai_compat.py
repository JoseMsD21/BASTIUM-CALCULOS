"""Cualquier servicio con la API `chat/completions` compatible con OpenAI.

Cubre con un solo adaptador: Qwen (DashScope, modo compatible), OpenAI, DeepSeek, LM Studio
y Ollama local (`http://127.0.0.1:11434/v1`, sin llave y sin salir del equipo).
"""

from __future__ import annotations

from bastium.agentes.base import ErrorProveedor, Respuesta, Solicitud
from bastium.agentes.http import Transporte, pedir_json, transporte_urllib


class ProveedorCompatibleOpenAI:
    def __init__(self, nombre: str, url_base: str, llave: str | None = None, *,
                 es_local: bool = False, transporte: Transporte = transporte_urllib) -> None:
        self.nombre = nombre
        self.es_local = es_local
        self._url = url_base.rstrip("/") + "/chat/completions"
        self._llave = llave
        self._transporte = transporte

    def generar(self, modelo: str, solicitud: Solicitud) -> Respuesta:
        cuerpo: dict[str, object] = {
            "model": modelo,
            "temperature": solicitud.temperatura,
            "max_tokens": solicitud.max_tokens,
            "messages": [
                {"role": "system", "content": solicitud.sistema},
                {"role": "user", "content": solicitud.usuario},
            ],
        }
        if solicitud.json:
            cuerpo["response_format"] = {"type": "json_object"}
        cabeceras = {"Authorization": f"Bearer {self._llave}"} if self._llave else {}
        espera = 300.0 if self.es_local else 60.0
        datos = pedir_json(self._url, cuerpo, cabeceras=cabeceras, espera=espera,
                           transporte=self._transporte)
        try:
            texto = datos["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ErrorProveedor(f"{self.nombre} no devolvió texto.") from exc
        uso = datos.get("usage", {}) or {}
        return Respuesta(texto=texto, proveedor=self.nombre, modelo=modelo,
                         tokens_entrada=int(uso.get("prompt_tokens", 0)),
                         tokens_salida=int(uso.get("completion_tokens", 0)))
