"""Cálculo automático: cuando el caso tiene los datos, el motor se activa solo.

Escucha los eventos del gestor (datos aplicados, partes, abonos) y:
1. recalcula los plazos sustantivos (prescripción, caducidad) si su fecha base existe;
2. liquida la obligación si el proceso tiene módulo de dinero disponible y están los datos
   mínimos; es idempotente por huella de entrada (mismos datos + abonos + corte = nada nuevo);
3. si el régimen todavía vive en el motor de escritorio, deja una alerta con la entrada lista
   para cargar allí, en vez de inventar la cifra.

La IA no interviene aquí: solo datos validados del catálogo y el motor determinista.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.gestor.casos.servicio import ServicioCasos
from app.gestor.motor import ParametrosEscritorio
from app.gestor.nucleo.errores import BastiumError
from app.gestor.nucleo.huella import json_canonico

registro = logging.getLogger("app.gestor.casos.auto_calculo")

# Datos mínimos por módulo de cálculo para que la liquidación tenga sentido jurídico.
MINIMOS = {
    "alimentos": ("cuota_mensual", "fecha_titulo", "dia_pago", "cuotas_adeudadas_desde"),
    "mora_civil": ("capital", "fecha_exigibilidad"),
    "mora_comercial": ("capital", "fecha_vencimiento"),
    "laboral": ("salario_mensual", "fecha_inicio_relacion", "fecha_terminacion"),
    "pensional": ("fecha_solicitud", "semanas_cotizadas"),
}
MODULOS_GESTOR = {"alimentos", "mora_civil"}


@dataclass
class ResultadoAuto:
    caso_id: int
    terminos: list[int] = field(default_factory=list)
    liquidacion_id: int | None = None
    liquidacion_nueva: bool = False
    faltan: list[str] = field(default_factory=list)
    aviso: str = ""

    def resumen(self) -> dict[str, Any]:
        return {
            "caso_id": self.caso_id,
            "terminos": self.terminos,
            "liquidacion_id": self.liquidacion_id,
            "nueva": self.liquidacion_nueva,
            "faltan": self.faltan,
            "aviso": self.aviso,
        }


class CalculoAutomatico:
    def __init__(self, casos: ServicioCasos) -> None:
        self.casos = casos
        self.ctx = casos.ctx

    def conectar(self) -> None:
        for evento in ("caso.datos", "caso.abono", "caso.parte"):
            self.ctx.suscribir(evento, self._al_cambiar)

    def _al_cambiar(self, datos: dict[str, Any]) -> None:
        self.ejecutar(int(datos["caso_id"]))

    def faltantes_para_liquidar(self, caso_id: int) -> list[str]:
        proceso = self.casos.proceso_de(caso_id)
        datos = self.casos.datos(caso_id)
        return [c for c in MINIMOS.get(proceso.modulo_calculo, ()) if not datos.get(c)]

    def ejecutar(self, caso_id: int, fecha_corte: date | None = None) -> ResultadoAuto:
        """Recalcula lo que los datos actuales permiten. Nunca lanza por datos incompletos."""
        resultado = ResultadoAuto(caso_id)
        fila = self.casos._fila_caso(caso_id)
        if fila["estado"] != "abierto":
            return resultado
        proceso = self.casos.proceso_de(caso_id)
        resultado.terminos = self._plazos(caso_id)
        modulo = proceso.modulo_calculo
        if modulo == "ninguno":
            return resultado
        resultado.faltan = self.faltantes_para_liquidar(caso_id)
        if resultado.faltan:
            return resultado
        corte = fecha_corte or self.ctx.reloj.hoy()
        if modulo not in MODULOS_GESTOR:
            resultado.aviso = self._avisar_escritorio(caso_id, modulo)
            return resultado
        huella = self.casos.huella_entrada(caso_id, corte)
        if existente := self.casos.liquidacion_por_entrada(caso_id, huella):
            resultado.liquidacion_id = existente
            return resultado
        reajuste = self.casos.datos(caso_id).get("tipo_reajuste", "Ninguno").upper()
        parametros = None if reajuste in {"", "NINGUNO"} else ParametrosEscritorio()
        try:
            resultado.liquidacion_id = self.casos.liquidar(caso_id, corte, parametros=parametros)
            resultado.liquidacion_nueva = True
        except BastiumError as exc:
            resultado.aviso = exc.mensaje
            return resultado
        except (ImportError, LookupError, ArithmeticError, ValueError) as exc:
            # Series oficiales ausentes o incompletas en esta instalación (el motor de
            # escritorio informa con ValueError): se avisa, nunca se adivina el valor.
            resultado.aviso = (
                "No se pudo leer la serie oficial para el reajuste: "
                f"{str(exc)[:160]} Liquide a mano con parámetros verificados."
            )
            return resultado
        liq = self.casos.liquidacion(resultado.liquidacion_id)
        self.ctx.publicar(
            "caso.liquidado",
            {
                "caso_id": caso_id,
                "liquidacion_id": resultado.liquidacion_id,
                "saldo_total": liq["resultado"]["saldo_total"],
                "huella": liq["huella"],
            },
        )
        self.ctx.publicar(
            "alerta",
            {
                "nivel": "informativa",
                "caso_id": caso_id,
                "titulo": f"Liquidación actualizada · {fila['codigo']}",
                "cuerpo": f"Saldo al {corte.isoformat()}: {liq['resultado']['saldo_total']} "
                f"(huella {liq['huella'][:12]}). Revísela antes de usarla.",
            },
        )
        return resultado

    def _plazos(self, caso_id: int) -> list[int]:
        """Solo recalcula si cambió la fecha base (no anula y recrea en cada evento)."""
        proceso = self.casos.proceso_de(caso_id)
        datos = self.casos.datos(caso_id)
        pendientes = []
        for plazo in proceso.plazos_sustantivos:
            base = datos.get(plazo.desde_campo)
            if not base:
                continue
            vigente = self.ctx.conexion.execute(
                "SELECT fecha_inicio FROM terminos WHERE caso_id = ? AND descripcion = ?"
                " AND actuacion_id IS NULL AND estado = 'abierto'",
                (caso_id, plazo.descripcion),
            ).fetchone()
            if vigente is None or vigente["fecha_inicio"] != base:
                pendientes.append(plazo)
        if not pendientes:
            return []
        try:
            return self.casos.calcular_plazos_sustantivos(caso_id)
        except BastiumError as exc:
            registro.warning("Plazos del caso %s: %s", caso_id, exc)
            return []

    def _avisar_escritorio(self, caso_id: int, modulo: str) -> str:
        """Régimen aún no unificado: entrada lista para el motor de escritorio (una vez)."""
        datos = self.casos.datos(caso_id)
        entrada = {
            "modulo": modulo,
            "datos": {c: datos[c] for c in MINIMOS[modulo]},
            "abonos": self.casos.abonos(caso_id),
        }
        aviso = (
            f"El cálculo «{modulo}» se hace en el motor de escritorio (Iniciar BASTIUM). "
            "La entrada quedó preparada en la bitácora del caso."
        )
        marca = json_canonico(entrada)
        ya = self.ctx.conexion.execute(
            "SELECT 1 FROM bitacora WHERE entidad = 'caso' AND entidad_id = ? AND accion ="
            " 'CALCULO_ESCRITORIO' AND datos_json = ?",
            (str(caso_id), marca),
        ).fetchone()
        if ya is None:
            self.ctx.auditar("CALCULO_ESCRITORIO", "caso", caso_id, entrada)
            self.ctx.publicar(
                "alerta",
                {
                    "nivel": "advertencia",
                    "caso_id": caso_id,
                    "titulo": "Cálculo pendiente en escritorio",
                    "cuerpo": aviso,
                },
            )
        return aviso
