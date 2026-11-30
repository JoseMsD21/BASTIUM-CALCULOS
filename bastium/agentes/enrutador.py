"""Enrutador de IA: elige proveedor y modelo por nivel, con caché, presupuesto y privacidad.

Orden de decisión en cada llamada:
1. Caché local por huella (misma tarea + modelo + entrada = cero tokens).
2. Presupuesto diario: si se agotó, solo se usan modelos locales; si no hay, se informa y el
   flujo sigue en modo determinista.
3. Cadena del nivel (`[ia] bajo/medio/alto/verificador` en `bastium.toml`): el primer
   proveedor con llave que responda. Un fallo pasa al siguiente.
4. Seudonimización si el proveedor es de nube; restauración de la respuesta.
5. Registro de consumo por tarea, proveedor y caso.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from bastium.agentes.base import ErrorProveedor, Nivel, Proveedor, Respuesta, Solicitud
from bastium.agentes.privacidad import Seudonimizador
from bastium.agentes.proveedores import (
    ProveedorAnthropic,
    ProveedorCompatibleOpenAI,
    ProveedorGemini,
)
from bastium.agentes.tareas import Tarea
from bastium.nucleo.errores import ServicioNoDisponible
from bastium.nucleo.huella import huella_texto
from bastium.plataforma.contexto import Contexto

CLAVES_NIVEL = {Nivel.BAJO: "bajo", Nivel.MEDIO: "medio", Nivel.ALTO: "alto"}


class SinIA(ServicioNoDisponible):
    """No hay proveedor disponible para el nivel pedido: el flujo sigue sin IA."""


@dataclass(frozen=True)
class Eslabon:
    proveedor: str
    modelo: str


def parsear_cadena(valores: list[str]) -> list[Eslabon]:
    """`["gemini:gemini-2.5-flash", "ollama:qwen2.5:7b"]` -> eslabones (el modelo puede
    contener dos puntos)."""
    cadena = []
    for valor in valores:
        proveedor, _, modelo = valor.partition(":")
        if proveedor and modelo:
            cadena.append(Eslabon(proveedor.strip(), modelo.strip()))
    return cadena


def extraer_json(texto: str) -> Any:
    """JSON de la respuesta, tolerando bloques ```json``` o texto alrededor."""
    limpio = texto.strip()
    if bloque := re.search(r"```(?:json)?\s*(.*?)```", limpio, re.DOTALL):
        limpio = bloque.group(1).strip()
    try:
        return json.loads(limpio)
    except json.JSONDecodeError:
        inicio = min((i for i in (limpio.find("{"), limpio.find("[")) if i >= 0), default=-1)
        if inicio < 0:
            raise
        fin = max(limpio.rfind("}"), limpio.rfind("]"))
        return json.loads(limpio[inicio:fin + 1])


class Enrutador:
    def __init__(self, ctx: Contexto, proveedores: dict[str, Proveedor],
                 cadenas: dict[str, list[Eslabon]], *, seudonimizar: bool = True,
                 presupuesto_diario: int = 400_000) -> None:
        self.ctx = ctx
        self.proveedores = proveedores
        self.cadenas = cadenas
        self.seudonimizar = seudonimizar
        self.presupuesto_diario = presupuesto_diario

    @classmethod
    def desde_config(cls, ctx: Contexto) -> Enrutador:
        cfg = ctx.config
        proveedores: dict[str, Proveedor] = {}
        if llave := cfg.llave("gemini"):
            proveedores["gemini"] = ProveedorGemini(llave)
        if llave := cfg.llave("anthropic"):
            proveedores["anthropic"] = ProveedorAnthropic(llave)
        if llave := cfg.llave("qwen"):
            proveedores["qwen"] = ProveedorCompatibleOpenAI(
                "qwen", cfg.valor("ia.proveedores", "qwen_url",
                                  "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"), llave)
        if llave := cfg.llave("openai"):
            proveedores["openai"] = ProveedorCompatibleOpenAI(
                "openai", cfg.valor("ia.proveedores", "openai_url", "https://api.openai.com/v1"),
                llave)
        if url := cfg.valor("ia.proveedores", "ollama_url"):
            proveedores["ollama"] = ProveedorCompatibleOpenAI("ollama", url, es_local=True)
        cadenas = {clave: parsear_cadena(cfg.valor("ia", clave, []) or [])
                   for clave in ("bajo", "medio", "alto", "verificador")}
        return cls(ctx, proveedores, cadenas,
                   seudonimizar=bool(cfg.valor("ia", "seudonimizar", True)),
                   presupuesto_diario=int(cfg.valor("ia", "presupuesto_tokens_diario", 400_000)))

    # ── Estado ─────────────────────────────────────────────────────────────────────────
    def consumo_hoy(self) -> int:
        fila = self.ctx.conexion.execute(
            "SELECT COALESCE(SUM(tokens_entrada + tokens_salida), 0) FROM consumo_ia "
            "WHERE fecha >= ? AND desde_cache = 0", (self.ctx.reloj.hoy().isoformat(),)
        ).fetchone()
        return int(fila[0])

    def disponible(self, nivel: Nivel) -> bool:
        return bool(self._candidatos(CLAVES_NIVEL.get(nivel, "alto"), None))

    def _candidatos(self, clave_cadena: str, excluir: str | None) -> list[Eslabon]:
        agotado = self.consumo_hoy() >= self.presupuesto_diario
        salida = []
        for eslabon in self.cadenas.get(clave_cadena, []):
            proveedor = self.proveedores.get(eslabon.proveedor)
            if proveedor is None or eslabon.proveedor == excluir:
                continue
            if agotado and not proveedor.es_local:
                continue
            salida.append(eslabon)
        return salida

    # ── Ejecución ──────────────────────────────────────────────────────────────────────
    def ejecutar(self, tarea: Tarea, entrada: str, *, caso_id: int | None = None,
                 nombres: tuple[str, ...] = (), documentos: tuple[str, ...] = (),
                 verificador: bool = False, excluir_proveedor: str | None = None) -> Respuesta:
        if tarea.nivel is Nivel.DETERMINISTA:
            raise ValueError("Una tarea determinista no se envía a un modelo.")
        clave_cadena = "verificador" if verificador else CLAVES_NIVEL[tarea.nivel]
        candidatos = self._candidatos(clave_cadena, excluir_proveedor)
        if not candidatos:
            raise SinIA(
                "No hay un modelo de IA configurado y disponible para esta tarea "
                f"({tarea.nombre}). Bastium continúa sin IA."
            )
        errores = []
        for eslabon in candidatos:
            proveedor = self.proveedores[eslabon.proveedor]
            clave = huella_texto("|".join(
                [tarea.nombre, eslabon.proveedor, eslabon.modelo, tarea.sistema, entrada]))
            if (cache := self.ctx.conexion.execute(
                    "SELECT respuesta FROM cache_ia WHERE clave = ?", (clave,)).fetchone()):
                self._registrar(tarea, eslabon, 0, 0, True, caso_id)
                return Respuesta(cache["respuesta"], eslabon.proveedor, eslabon.modelo,
                                 desde_cache=True)
            oculto = None
            if self.seudonimizar and not proveedor.es_local:
                oculto = Seudonimizador(list(nombres), list(documentos))
            texto = oculto.ocultar(entrada) if oculto else entrada
            sistema = oculto.ocultar(tarea.sistema) if oculto else tarea.sistema
            try:
                respuesta = proveedor.generar(eslabon.modelo, Solicitud(
                    sistema=sistema, usuario=texto, temperatura=tarea.temperatura,
                    max_tokens=tarea.max_tokens, json=tarea.json))
            except ErrorProveedor as exc:
                errores.append(f"{eslabon.proveedor}: {exc.mensaje}")
                continue
            final = oculto.restaurar(respuesta.texto) if oculto else respuesta.texto
            self.ctx.conexion.execute(
                "INSERT OR REPLACE INTO cache_ia (clave, respuesta, creado_en) VALUES (?,?,?)",
                (clave, final, self.ctx.ahora_iso()))
            self._registrar(tarea, eslabon, respuesta.tokens_entrada, respuesta.tokens_salida,
                            False, caso_id)
            return Respuesta(final, eslabon.proveedor, eslabon.modelo,
                             respuesta.tokens_entrada, respuesta.tokens_salida)
        raise SinIA("Ningún proveedor de IA respondió: " + " · ".join(errores))

    def ejecutar_json[T](self, tarea: Tarea, entrada: str, validar: Callable[[Any], T],
                      **opciones: Any) -> tuple[T, Respuesta]:
        """Ejecuta y valida. Si el JSON es inválido, un segundo intento con el error."""
        respuesta = self.ejecutar(tarea, entrada, **opciones)
        try:
            return validar(extraer_json(respuesta.texto)), respuesta
        except (ValueError, TypeError, KeyError) as exc:
            correccion = (f"{entrada}\n\nTu respuesta anterior no cumplió el formato ({exc}). "
                          "Devuelve solo el JSON pedido.")
            respuesta = self.ejecutar(tarea, correccion, **opciones)
            return validar(extraer_json(respuesta.texto)), respuesta

    def _registrar(self, tarea: Tarea, eslabon: Eslabon, entrada: int, salida: int,
                   cache: bool, caso_id: int | None) -> None:
        self.ctx.conexion.execute(
            "INSERT INTO consumo_ia (fecha, tarea, proveedor, modelo, tokens_entrada,"
            " tokens_salida, desde_cache, caso_id) VALUES (?,?,?,?,?,?,?,?)",
            (self.ctx.ahora_iso(), tarea.nombre, eslabon.proveedor, eslabon.modelo, entrada,
             salida, int(cache), caso_id))
