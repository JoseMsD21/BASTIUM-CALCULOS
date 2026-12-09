"""Flujo completo: preguntas jurídicas → redacción de secciones → verificación → ataque de la
contraparte → evidencia → correo al abogado. Con IA simulada y sin IA."""

import email
import json
import zipfile
from datetime import date

import pytest

from app.gestor.casos.auto_calculo import CalculoAutomatico
from app.gestor.conocimiento.corpus import Corpus
from app.gestor.conocimiento.servicio import ServicioConocimiento
from app.gestor.documentos.ooxml import Documento, parrafo
from app.gestor.documentos.servicio import ServicioDocumentos
from app.gestor.flujo.envio import EnvioAbogado
from app.gestor.flujo.orquestador import Orquestador
from app.gestor.flujo.preguntas import ServicioPreguntas
from app.gestor.motor import ParametrosManuales
from app.gestor.nucleo.errores import DatoInvalido
from app.gestor.verificador.adversarial import ServicioAdversarial, revisar_determinista
from tests.gestor.ayudas import CODIGO_CIVIL, enrutador


class ProveedorPorTarea:
    """Responde según la tarea (lo dice el mensaje de sistema), sin depender del orden."""

    def __init__(self, nombre, respuestas):
        self.nombre, self.es_local, self.respuestas, self.tareas = nombre, False, respuestas, []

    def generar(self, modelo, solicitud):
        from app.gestor.agentes.base import Respuesta

        for marca, texto in self.respuestas.items():
            if marca in solicitud.sistema:
                self.tareas.append(marca)
                return Respuesta(texto, self.nombre, modelo, 100, 50)
        from app.gestor.agentes.base import ErrorProveedor

        raise ErrorProveedor("tarea no prevista")


@pytest.fixture
def corpus(ctx, tmp_path):
    """El texto de prueba en la colección de familia (la del caso de alimentos)."""
    c = Corpus(ctx)
    ruta = tmp_path / "cc.txt"
    ruta.write_text(CODIGO_CIVIL, encoding="utf-8")
    c.ingerir(ruta, "FAMILIA", "Código Civil (extracto)", "norma", "Código Civil", verificado=True)
    return c


@pytest.fixture
def caso_listo(casos, caso_alimentos):
    casos.agregar_parte(
        caso_alimentos,
        "demandado",
        "Carlos Andrés Pérez",
        genero="M",
        documento_numero="1075222333",
        direccion="Calle 5 # 10-20, Neiva",
    )
    casos.agregar_parte(
        caso_alimentos,
        "alimentario",
        "Sofía Pérez Gómez",
        genero="F",
        fecha_nacimiento="2015-03-12",
    )
    casos.aplicar_datos(
        caso_alimentos,
        {
            "ciudad_juzgado": "Neiva",
            "titulo_ejecutivo": "Acta de conciliación",
            "fecha_titulo": "2024-05-10",
            "autoridad_titulo": "Comisaría Segunda",
            "cuota_mensual": "300000",
            "dia_pago": "5",
            "tipo_reajuste": "Ninguno",
            "cuotas_adeudadas_desde": "2026-06-05",
        },
    )
    casos.agregar_hecho(caso_alimentos, "El demandado no paga la cuota desde junio de 2026.")
    return caso_alimentos


def _formato(ruta):
    return (
        Documento(pie="Formato")
        .agregar(
            parrafo("Señor JUEZ DE FAMILIA DE {{ caso.ciudad_juzgado|upper }}"),
            parrafo(
                "{{ cliente.art }} {{ cliente.tratamiento }} {{ cliente.nombre }} demanda a "
                "{{ contraparte.nombre }} por {{ liquidacion.saldo.legal }}."
            ),
            parrafo("FUNDAMENTOS: {{ ia.fundamentos }}"),
        )
        .guardar(ruta)
    )


def _orquestador(ctx, casos, corpus, proveedores=None):
    e = enrutador(ctx, proveedores, ("falso:m1", "otro:m2")) if proveedores else None
    conocimiento = ServicioConocimiento(corpus, e)
    docs = ServicioDocumentos(ctx, casos, corpus, e)
    preguntas = ServicioPreguntas(ctx, casos, conocimiento)
    envio = EnvioAbogado(ctx)
    return (
        Orquestador(
            casos,
            docs,
            preguntas,
            ServicioAdversarial(ctx, e),
            envio,
            CalculoAutomatico(casos),
            e,
            corpus,
        ),
        docs,
        preguntas,
    )


def test_sin_datos_no_redacta_y_pide_lo_que_falta(ctx, casos, caso_alimentos, corpus, tmp_path):
    orq, docs, _ = _orquestador(ctx, casos, corpus)
    r = orq.producir_y_enviar_borrador(caso_alimentos, "demanda_ejecutiva_alimentos")
    assert r.estado == "faltan_datos" and r.preguntas
    assert ctx.conexion.execute("SELECT COUNT(*) FROM documentos").fetchone()[0] == 0


def test_flujo_sin_ia_genera_blinda_y_deja_eml(ctx, casos, caso_listo, corpus, tmp_path):
    orq, docs, preguntas = _orquestador(ctx, casos, corpus)
    docs.registro.registrar(
        _formato(tmp_path / "f.docx"), "demanda_bastium", "Demanda", tipo="demanda", area="FAMILIA"
    )
    r = orq.producir_y_enviar_borrador(caso_listo, "demanda_bastium", convertir_pdf=False)
    assert r.estado == "preparado"
    assert any("Cálculo: liquidación nueva" == p for p in r.pasos)  # el motor se activó solo
    # La contraparte (reglas) ve que faltan el poder y el título ejecutivo entre los anexos.
    tipos = {a["ataque"].split(":")[0] for a in r.revision["ataques"]}
    assert r.revision["riesgo"] == "critico"
    assert any("título ejecutivo" in a["ataque"] for a in r.revision["ataques"])
    assert any("poder" in a["ataque"] for a in r.revision["ataques"]) and tipos
    with zipfile.ZipFile(r.paquete) as zf:
        assert {"blindaje.json", "verificacion.json", "liquidacion.json"} <= set(zf.namelist())
    eml = email.message_from_bytes(r.envio["eml"].read_bytes())
    assert eml["To"] == "litigio@bastium.co" and "riesgo critico" in eml["Subject"]
    adjuntos = [p.get_filename() for p in eml.walk() if p.get_filename()]
    assert adjuntos == ["demanda_bastium-v1.docx"]
    cuerpo = next(p for p in eml.walk() if p.get_content_type() == "text/plain")
    assert "Blindaje:" in cuerpo.get_payload(decode=True).decode("utf-8")
    assert {p["clave"] for p in preguntas.listar(caso_listo)} >= {
        "competencia",
        "titulo_ejecutivo",
        "prescripcion_cuotas",
        "medidas_cautelares",
    }
    envio = ctx.conexion.execute("SELECT modo, estado FROM envios_abogado").fetchone()
    assert (envio["modo"], envio["estado"]) == ("bandeja_eml", "preparado")
    calidad = ctx.conexion.execute(
        "SELECT COUNT(*) FROM calidad_eventos WHERE tipo = 'riesgo_adversarial'"
    ).fetchone()[0]
    assert calidad == 1


def test_flujo_con_ia_redacta_cita_verifica_y_ataca(ctx, casos, caso_listo, corpus, tmp_path):
    # Respuestas: preguntas (texto libre con cita válida), redacción, revisor, contraparte.
    fid = corpus.buscar("interés legal mora", "FAMILIA")[0].id
    redaccion = json.dumps(
        {
            "secciones": {
                "fundamentos": f"El interés legal es del seis por ciento anual [F{fid}]."
            },
            "pendientes": ["Copia auténtica del acta"],
        }
    )
    redactor = ProveedorPorTarea(
        "falso",
        {
            "responder una consulta": f"Respuesta con fuente [F{fid}].",
            "redactar SOLO las secciones": redaccion,
        },
    )
    contraparte = ProveedorPorTarea(
        "otro",
        {
            "revisar como contraparte": json.dumps({"observaciones": []}),
            "apoderado de la CONTRAPARTE": json.dumps(
                {
                    "ataques": [
                        {
                            "tipo": "merito",
                            "gravedad": "alta",
                            "texto_documento": "seis por ciento anual",
                            "ataque": "El interés aplicable debe probarse.",
                            "norma": "C.C. art. 1617",
                            "blindaje": "Cite el título y la norma.",
                        },
                        {
                            "tipo": "dato",
                            "gravedad": "critica",
                            "texto_documento": "frase inexistente",
                            "ataque": "Inventado",
                            "norma": "",
                            "blindaje": "",
                        },
                    ]
                }
            ),
        },
    )
    orq, docs, preguntas = _orquestador(ctx, casos, corpus, [redactor, contraparte])
    docs.registro.registrar(
        _formato(tmp_path / "f.docx"), "demanda_bastium", "Demanda", tipo="demanda", area="FAMILIA"
    )
    r = orq.producir_y_enviar_borrador(caso_listo, "demanda_bastium", convertir_pdf=False)
    texto = docs.informe(r.documento["id"])
    assert "(Código Civil, art. 1617)" in r.documento["texto"]  # cita legible, no «[F#]»
    assert "[F" not in r.documento["texto"]
    ataques_ia = [a for a in r.revision["ataques"] if a["origen"] == "ia"]
    assert [a["ataque"] for a in ataques_ia] == ["El interés aplicable debe probarse."]
    assert any(h["control"] == "redaccion_pendiente" for h in texto["informe"]["hallazgos"])
    assert any(p["estado"] == "respondida" for p in preguntas.listar(caso_listo))
    assert "apoderado de la CONTRAPARTE" in contraparte.tareas  # otro proveedor ataca
    assert "apoderado de la CONTRAPARTE" not in redactor.tareas
    ultima = orq.adversarial.ultima(r.documento["id"])
    assert len(ultima["ataques"]) == len(r.revision["ataques"])


def test_redaccion_con_cita_inventada_se_descarta(ctx, casos, caso_listo, corpus, tmp_path):
    redaccion = json.dumps(
        {"secciones": {"fundamentos": "Según [F999] procede todo."}, "pendientes": []}
    )
    redactor = ProveedorPorTarea(
        "falso", {"responder una consulta": "Sin citas.", "redactar SOLO las secciones": redaccion}
    )
    revisor = ProveedorPorTarea(
        "otro",
        {
            "revisar como contraparte": json.dumps({"observaciones": []}),
            "apoderado de la CONTRAPARTE": json.dumps({"ataques": []}),
        },
    )
    orq, docs, _ = _orquestador(ctx, casos, corpus, [redactor, revisor])
    docs.registro.registrar(
        _formato(tmp_path / "f.docx"), "demanda_bastium", "Demanda", tipo="demanda", area="FAMILIA"
    )
    r = orq.producir_y_enviar_borrador(
        caso_listo, "demanda_bastium", convertir_pdf=False, enviar=False
    )
    assert "pendiente de redacción" in r.documento["texto"]
    assert r.estado == "generado" and r.envio is None


def test_modo_de_envio_invalido(ctx):
    ctx.config.datos["envio"] = {"modo": "whatsapp"}
    with pytest.raises(DatoInvalido, match="modo"):
        _ = EnvioAbogado(ctx).modo


def test_preguntas_notebooklm_ida_y_vuelta(ctx, casos, caso_listo, corpus, tmp_path):
    preguntas = ServicioPreguntas(ctx, casos, ServicioConocimiento(corpus))
    preguntas.preparar(caso_listo, "demanda")
    ruta = preguntas.exportar(caso_listo, tmp_path)
    contenido = ruta.read_text(encoding="utf-8")
    assert "### [competencia]" in contenido and "Carlos Andrés Pérez" not in contenido
    r = preguntas.importar(
        caso_listo,
        "### [competencia] x\nJuez de familia (art. 1617 del "
        "Código Civil).\n### [inventada] y\nNada.\n",
    )
    assert r == {"registradas": 1, "sin_respaldo": 0, "desconocidas": 1}
    fila = next(p for p in preguntas.listar(caso_listo) if p["clave"] == "competencia")
    assert fila["estado"] == "respondida" and fila["fuente"] == "notebooklm"
    preguntas.marcar(fila["id"], "verificada")
    with pytest.raises(DatoInvalido, match="sin respuesta"):
        abierta = next(p for p in preguntas.listar(caso_listo) if not p["respuesta"])
        preguntas.marcar(abierta["id"], "verificada")
    assert [p["clave"] for p in preguntas.para_redactar(caso_listo)] == ["competencia"]


def test_contraparte_determinista_prescripcion_abonos_e_inmediatez(casos, clientes, ctx):
    cliente = clientes.crear("Rosa Prueba", "3000", genero="F", autoriza_datos=True)
    tutela = casos.abrir_caso(cliente, "CONST_TUTELA", "Salud", "demandante")
    casos.aplicar_datos(tutela, {"fecha_vulneracion": "2025-01-10"})
    r = revisar_determinista(
        casos.obtener(tutela), {"hallazgos": []}, "tutela", date(2026, 11, 30)
    )
    assert any("inmediatez" in a.ataque for a in r.ataques) and r.riesgo == "alto"
    peticion = casos.abrir_caso(cliente, "CIV_EJECUTIVO_SINGULAR", "Cobro")
    casos.aplicar_datos(peticion, {"capital": "1000000", "fecha_exigibilidad": "2010-01-01"})
    casos.calcular_plazos_sustantivos(peticion)
    casos.liquidar(peticion, date(2026, 11, 30), parametros=ParametrosManuales())
    ctx.conexion.execute("UPDATE liquidaciones SET creado_en = '2026-09-01T09:00:00'")
    casos.registrar_abono(peticion, "2026-10-01", "50000")
    r = revisar_determinista(
        casos.obtener(peticion), {"hallazgos": []}, "demanda", date(2026, 11, 30)
    )
    textos = " ".join(a.ataque for a in r.ataques)
    assert "prescripción" in textos and "abonos" in textos and "días" in textos
    assert r.riesgo == "critico"


def test_el_borrador_nunca_sale_del_equipo(ctx, casos, caso_listo, corpus, tmp_path, monkeypatch):
    """Aunque haya SMTP y clave configurados, el gestor no envía correo (ADR-010, bloque P)."""
    monkeypatch.setenv("BASTIUM_SMTP_CLAVE", "secreta")
    ctx.config.datos["notificaciones"] = {
        "correo_smtp": "smtp.despacho.co:587",
        "correo_usuario": "bastium@despacho.co",
    }
    ctx.config.datos["envio"] = {"modo": "adjunto_smtp"}
    with pytest.raises(DatoInvalido, match="modo"):
        _ = EnvioAbogado(ctx).modo

    ctx.config.datos["envio"] = {"modo": "enlace_local"}
    orq, docs, _ = _orquestador(ctx, casos, corpus)
    docs.registro.registrar(
        _formato(tmp_path / "f.docx"), "demanda_bastium", "Demanda", tipo="demanda", area="FAMILIA"
    )
    r = orq.producir_y_enviar_borrador(caso_listo, "demanda_bastium", convertir_pdf=False)
    assert r.envio["estado"] == "preparado" and r.envio["eml"].exists()
    eml = email.message_from_bytes(r.envio["eml"].read_bytes())
    assert [p.get_filename() for p in eml.walk() if p.get_filename()] == []
    historial = EnvioAbogado(ctx).historial(caso_listo)
    assert [h["estado"] for h in historial] == ["preparado"]
