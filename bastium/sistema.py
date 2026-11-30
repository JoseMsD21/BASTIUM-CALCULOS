"""Raíz de composición: arma los módulos habilitados por la licencia y conecta sus eventos.

Un solo lugar decide qué existe. Un módulo no licenciado queda en `None` y la interfaz lo
oculta; el resto sigue funcionando (cada aplicativo se usa solo o en conjunto).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

from bastium.agentes.enrutador import Enrutador
from bastium.casos.catalogo import Catalogo, cargar_catalogo
from bastium.casos.servicio import ServicioCasos
from bastium.clientes.servicio import ServicioClientes
from bastium.conocimiento.corpus import Corpus
from bastium.conocimiento.servicio import ServicioConocimiento
from bastium.documentos.plantillas_base import construir_plantillas
from bastium.documentos.servicio import ServicioDocumentos
from bastium.motor import MotorCalculos
from bastium.nucleo.calendario import CalendarioJudicial
from bastium.nucleo.reloj import Reloj, RelojSistema
from bastium.plataforma import licencias
from bastium.plataforma.bd import conectar, migrar
from bastium.plataforma.config import Config, cargar_config
from bastium.plataforma.contexto import Contexto
from bastium.vigilancia.notificador import Aviso, Notificador
from bastium.vigilancia.servicio import ServicioVigilancia


@dataclass
class Sistema:
    ctx: Contexto
    catalogo: Catalogo
    calendario: CalendarioJudicial
    motor: MotorCalculos
    casos: ServicioCasos
    clientes: ServicioClientes  # ficha básica siempre; seguimiento solo con licencia
    corpus: Corpus | None
    conocimiento: ServicioConocimiento | None
    documentos: ServicioDocumentos | None
    enrutador: Enrutador | None
    notificador: Notificador
    vigilancia: ServicioVigilancia | None
    errores_licencia: list[str]

    @property
    def config(self) -> Config:
        return self.ctx.config

    def modulo(self, clave: str) -> bool:
        return clave in self.config.modulos

    def cerrar(self) -> None:
        self.ctx.conexion.close()


def configurar_registros(carpeta: Path) -> None:
    raiz = logging.getLogger("bastium")
    if any(isinstance(h, RotatingFileHandler) for h in raiz.handlers):
        return
    carpeta.mkdir(parents=True, exist_ok=True)
    manejador = RotatingFileHandler(carpeta / "bastium.log", maxBytes=2_000_000, backupCount=5,
                                    encoding="utf-8")
    manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz.addHandler(manejador)
    raiz.setLevel(logging.INFO)


def crear_sistema(carpeta: Path | None = None, reloj: Reloj | None = None,
                  bd: str | None = None) -> Sistema:
    config = cargar_config(carpeta)
    configurar_registros(config.carpeta_registros)
    conexion = conectar(bd or config.ruta_bd)
    migrar(conexion)
    ctx = Contexto(conexion=conexion, config=config, reloj=reloj or RelojSistema())
    habilitados = config.modulos
    catalogo = cargar_catalogo(config.carpeta)
    calendario = CalendarioJudicial()
    motor = MotorCalculos()
    casos = ServicioCasos(ctx, catalogo, calendario, motor)
    enrutador = Enrutador.desde_config(ctx) if "agentes" in habilitados else None
    corpus = Corpus(ctx) if "conocimiento" in habilitados else None
    conocimiento = ServicioConocimiento(corpus, enrutador) if corpus else None
    documentos = None
    if "documentos" in habilitados:
        construir_plantillas(config.carpeta_plantillas)
        verificador_corpus = corpus if "verificador" in habilitados else None
        documentos = ServicioDocumentos(ctx, casos, verificador_corpus,
                                        enrutador if "verificador" in habilitados else None)
    notificador = Notificador(ctx)
    vigilancia = None
    if "vigilancia" in habilitados:
        vigilancia = ServicioVigilancia(ctx, casos, notificador, conocimiento=conocimiento,
                                        documentos=documentos, enrutador=enrutador)
    sistema = Sistema(
        ctx=ctx, catalogo=catalogo, calendario=calendario, motor=motor, casos=casos,
        clientes=ServicioClientes(ctx, catalogo),
        corpus=corpus, conocimiento=conocimiento, documentos=documentos, enrutador=enrutador,
        notificador=notificador, vigilancia=vigilancia,
        errores_licencia=licencias.validar(habilitados),
    )
    ctx.suscribir("alerta", lambda d: notificador.avisar(Aviso(
        d.get("nivel", "advertencia"), d.get("titulo", "Alerta"), d.get("cuerpo", ""),
        d.get("caso_id"))))
    return sistema
