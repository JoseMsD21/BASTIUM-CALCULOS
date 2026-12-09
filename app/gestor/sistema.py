"""Raíz de composición: arma los módulos habilitados por la licencia y conecta sus eventos.

Un solo lugar decide qué existe. Un módulo no licenciado queda en `None` y la interfaz lo
oculta; el resto sigue funcionando (cada aplicativo se usa solo o en conjunto).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.gestor.agentes.enrutador import Enrutador
from app.gestor.calidad.servicio import ServicioCalidad
from app.gestor.casos.anexos import ServicioAnexos
from app.gestor.casos.auto_calculo import CalculoAutomatico
from app.gestor.casos.catalogo import Catalogo, cargar_catalogo
from app.gestor.casos.servicio import ServicioCasos
from app.gestor.clientes.servicio import ServicioClientes
from app.gestor.conocimiento.corpus import Corpus
from app.gestor.conocimiento.servicio import ServicioConocimiento
from app.gestor.documentos.plantillas_base import construir_plantillas
from app.gestor.documentos.servicio import ServicioDocumentos
from app.gestor.flujo.diagnostico import ServicioDiagnostico
from app.gestor.flujo.envio import EnvioAbogado
from app.gestor.flujo.orquestador import Orquestador
from app.gestor.flujo.preguntas import ServicioPreguntas
from app.gestor.motor import MotorCalculos
from app.gestor.nucleo.calendario import CalendarioJudicial
from app.gestor.nucleo.reloj import Reloj, RelojSistema
from app.gestor.plataforma import licencias
from app.gestor.plataforma.bd import conectar, migrar
from app.gestor.plataforma.config import Config, cargar_config
from app.gestor.plataforma.contexto import Contexto
from app.gestor.plataforma.llaves import AlmacenLlave, almacen_del_equipo
from app.gestor.plataforma.respaldo import ServicioRespaldos
from app.gestor.plataforma.usuarios import ServicioUsuarios
from app.gestor.verificador.adversarial import ServicioAdversarial
from app.gestor.vigilancia.notificador import Aviso, Notificador
from app.gestor.vigilancia.servicio import ServicioVigilancia


@dataclass
class Sistema:
    ctx: Contexto
    catalogo: Catalogo
    calendario: CalendarioJudicial
    motor: MotorCalculos
    casos: ServicioCasos
    anexos: ServicioAnexos
    auto: CalculoAutomatico
    diagnostico: ServicioDiagnostico
    clientes: ServicioClientes  # ficha básica siempre; seguimiento solo con licencia
    corpus: Corpus | None
    conocimiento: ServicioConocimiento | None
    documentos: ServicioDocumentos | None
    enrutador: Enrutador | None
    notificador: Notificador
    vigilancia: ServicioVigilancia | None
    preguntas: ServicioPreguntas
    adversarial: ServicioAdversarial
    envio: EnvioAbogado
    orquestador: Orquestador | None
    usuarios: ServicioUsuarios
    respaldos: ServicioRespaldos
    calidad: ServicioCalidad | None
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
    manejador = RotatingFileHandler(
        carpeta / "bastium.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz.addHandler(manejador)
    raiz.setLevel(logging.INFO)


def crear_sistema(
    carpeta: Path | None = None,
    reloj: Reloj | None = None,
    bd: str | None = None,
    solo: str | None = None,
    almacen_llave: AlmacenLlave | None = None,
) -> Sistema:
    """`solo`: abre un único aplicativo (con sus dependencias) en vez de la suite.
    `almacen_llave`: dónde vive la llave de los respaldos (por defecto, la del equipo)."""
    config = cargar_config(carpeta)
    if solo:
        reducidos = licencias.con_dependencias(solo, config.modulos)
        config.datos.setdefault("modulos", {})["habilitados"] = sorted(reducidos)
    configurar_registros(config.carpeta_registros)
    conexion = conectar(bd or config.ruta_bd)
    migrar(conexion)
    ctx = Contexto(conexion=conexion, config=config, reloj=reloj or RelojSistema())
    habilitados = config.modulos
    catalogo = cargar_catalogo(config.carpeta)
    calendario = CalendarioJudicial()
    motor = MotorCalculos()
    casos = ServicioCasos(ctx, catalogo, calendario, motor)
    auto = CalculoAutomatico(casos)
    auto.conectar()  # el motor se activa solo cuando el caso tiene los datos
    enrutador = Enrutador.desde_config(ctx) if "agentes" in habilitados else None
    corpus = Corpus(ctx) if "conocimiento" in habilitados else None
    conocimiento = ServicioConocimiento(corpus, enrutador) if corpus else None
    documentos = None
    if "documentos" in habilitados:
        construir_plantillas(config.carpeta_plantillas)
        verificador_corpus = corpus if "verificador" in habilitados else None
        documentos = ServicioDocumentos(
            ctx, casos, verificador_corpus, enrutador if "verificador" in habilitados else None
        )
    notificador = Notificador(ctx)
    vigilancia = None
    if "vigilancia" in habilitados:
        vigilancia = ServicioVigilancia(
            ctx,
            casos,
            notificador,
            conocimiento=conocimiento,
            documentos=documentos,
            enrutador=enrutador,
        )
    preguntas = ServicioPreguntas(ctx, casos, conocimiento)
    adversarial = ServicioAdversarial(ctx, enrutador if "verificador" in habilitados else None)
    envio = EnvioAbogado(ctx)
    orquestador = None
    if documentos is not None:
        orquestador = Orquestador(
            casos, documentos, preguntas, adversarial, envio, auto, enrutador, corpus
        )
    sistema = Sistema(
        ctx=ctx,
        catalogo=catalogo,
        calendario=calendario,
        motor=motor,
        casos=casos,
        anexos=ServicioAnexos(ctx, casos),
        auto=auto,
        diagnostico=ServicioDiagnostico(casos, documentos, auto),
        clientes=ServicioClientes(ctx, catalogo),
        corpus=corpus,
        conocimiento=conocimiento,
        documentos=documentos,
        enrutador=enrutador,
        notificador=notificador,
        vigilancia=vigilancia,
        preguntas=preguntas,
        adversarial=adversarial,
        envio=envio,
        orquestador=orquestador,
        usuarios=ServicioUsuarios(ctx),
        respaldos=ServicioRespaldos(ctx, almacen_llave or almacen_del_equipo(config.carpeta)),
        calidad=ServicioCalidad(ctx) if "calidad" in habilitados else None,
        errores_licencia=licencias.validar(habilitados),
    )
    ctx.suscribir(
        "alerta",
        lambda d: notificador.avisar(
            Aviso(
                d.get("nivel", "advertencia"),
                d.get("titulo", "Alerta"),
                d.get("cuerpo", ""),
                d.get("caso_id"),
            )
        ),
    )
    return sistema
