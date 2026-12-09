"""Automatizador listo para formatos del despacho: registro, inspector, requisitos, paquete,
versión final y conservación del formato al renderizar."""

import zipfile
from datetime import date

import pytest

from app.gestor.documentos.diccionario import generar_guia, variables_validas
from app.gestor.documentos.ooxml import Documento, control, parrafo
from app.gestor.documentos.registro import RegistroPlantillas, inspeccionar
from app.gestor.documentos.render import _fusionar_runs, texto_docx
from app.gestor.documentos.servicio import ServicioDocumentos, comparar_versiones
from app.gestor.motor import ParametrosManuales
from app.gestor.nucleo.errores import DatoInvalido, ReglaIncumplida

RUN_PARTIDO = (
    "<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Señor </w:t></w:r><w:r><w:t>{{ deman</w:t>"
    "</w:r><w:r><w:rPr><w:i/></w:rPr><w:t>dante.nombre }}</w:t></w:r><w:r><w:rPr>"
    '<w:u w:val="single"/></w:rPr><w:t> fin</w:t></w:r></w:p>'
)


def formato(ruta, *bloques):
    return Documento(pie="Formato de prueba").agregar(*bloques).guardar(ruta)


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
    casos.liquidar(caso_alimentos, date(2026, 11, 30), parametros=ParametrosManuales())
    return caso_alimentos


def test_fusion_de_runs_conserva_negrita_y_subrayado():
    salida = _fusionar_runs(RUN_PARTIDO)
    assert "<w:b/></w:rPr><w:t>Señor </w:t>" in salida
    assert "{{ demandante.nombre }}" in salida and '<w:u w:val="single"/>' in salida
    assert "<w:i/>" not in salida  # el run del medio se unió al primero de la etiqueta


def test_inspector_clasifica_variables_y_errores(tmp_path, catalogo):
    ok = formato(
        tmp_path / "ok.docx",
        parrafo("{{ demandante.nombre }} {{ m.cuota_mensual.legal }}"),
        control("for h in hechos"),
        parrafo("{{ loop.index }}. {{ h }}"),
        control("endfor"),
        parrafo("{{ ia.fundamentos }} {{ caso.juzgado|upper }}"),
    )
    informe = inspeccionar(ok, catalogo)
    assert informe.valida and informe.secciones_ia == ["fundamentos"]
    assert "h" not in informe.variables and "demandante.nombre" in informe.variables
    malo = formato(
        tmp_path / "malo.docx", parrafo("{{ demandante.nombr }} {{ cuota }}"), parrafo("{% if %}")
    )
    informe = inspeccionar(malo, catalogo)
    assert informe.desconocidas == ["cuota", "demandante.nombr"] and informe.errores
    with pytest.raises(DatoInvalido):
        inspeccionar(tmp_path / "noexiste.txt", catalogo) if False else inspeccionar(
            _no_docx(tmp_path), catalogo
        )


def _no_docx(tmp_path):
    ruta = tmp_path / "x.docx"
    ruta.write_text("no soy word", encoding="utf-8")
    return ruta


def test_registro_versiona_aprueba_y_prevalece_sobre_la_base(ctx, catalogo, tmp_path):
    registro = RegistroPlantillas(ctx, catalogo)
    assert registro.obtener("poder_especial").origen == "base"
    archivo = formato(tmp_path / "poder.docx", parrafo("PODER de {{ cliente.nombre }}"))
    plantilla, informe = registro.registrar(
        archivo, "poder_especial", "Poder Bastium", tipo="poder", area="FAMILIA"
    )
    assert plantilla.origen == "despacho" and plantilla.version == 1 and not plantilla.revisada
    registro.aprobar("poder_especial")
    assert registro.obtener("poder_especial").revisada
    _, _ = registro.registrar(archivo, "poder_especial", "Poder Bastium", tipo="poder")
    assert registro.obtener("poder_especial").revisada  # mismo archivo: sigue aprobado
    otro = formato(tmp_path / "poder2.docx", parrafo("PODER ESPECIAL de {{ cliente.nombre }}"))
    p2, _ = registro.registrar(otro, "poder_especial", "Poder Bastium", tipo="poder")
    assert p2.version == 2 and not p2.revisada
    malo = formato(tmp_path / "m.docx", parrafo("{{ inventada }}"))
    registro.registrar(malo, "memorial_x", "Memorial", tipo="memorial")
    with pytest.raises(DatoInvalido):
        registro.aprobar("memorial_x")
    with pytest.raises(DatoInvalido):
        registro.registrar(archivo, "Clave Mala", "x")


def test_escanear_carpeta_lee_metadatos_json(ctx, catalogo):
    registro = RegistroPlantillas(ctx, catalogo)
    registro.carpeta.mkdir(parents=True, exist_ok=True)
    formato(registro.carpeta / "tutela_salud.docx", parrafo("{{ demandado.nombre }}"))
    (registro.carpeta / "tutela_salud.json").write_text(
        '{"titulo": "Tutela en salud", "tipo": "tutela", "area": "CONSTITUCIONAL",'
        ' "procesos": ["CONST_TUTELA"]}',
        encoding="utf-8",
    )
    [(clave, informe)] = registro.escanear_carpeta()
    assert clave == "tutela_salud" and informe.valida
    p = registro.obtener("tutela_salud")
    assert p.checklist == ("tutela_d2591",) and p.sirve_para(
        "CONST_TUTELA", "CONSTITUCIONAL", "preparacion"
    )


def test_generar_con_formato_del_despacho_secciones_y_paquete(ctx, casos, caso_listo, tmp_path):
    docs = ServicioDocumentos(ctx, casos)
    archivo = formato(
        tmp_path / "f.docx",
        parrafo("Señor JUEZ DE FAMILIA DE {{ caso.ciudad_juzgado|upper }}"),
        parrafo(
            "{{ cliente.art }} {{ cliente.tratamiento }} {{ cliente.nombre }} "
            "demanda a {{ contraparte.nombre }} por "
            "{{ liquidacion.saldo.legal }}."
        ),
        control("for a in anexos"),
        parrafo("Anexo {{ a.numero }}"),
        control("endfor"),
        parrafo("{{ ia.fundamentos }}"),
    )
    docs.registro.registrar(
        archivo,
        "demanda_alimentos_bastium",
        "Demanda de alimentos",
        tipo="demanda",
        area="FAMILIA",
        procesos=["FAM_EJECUTIVO_ALIMENTOS"],
        checklist=["art82_cgp", "art422_cgp", "alimentos_nna"],
    )
    sugeridos = {s["clave"] for s in docs.sugeridos(caso_listo)}
    assert "demanda_alimentos_bastium" in sugeridos
    r = docs.generar(
        caso_listo,
        "demanda_alimentos_bastium",
        secciones={"fundamentos": "Fundamento redactado y verificado."},
    )
    texto = r["texto"]
    assert "la señora María Fernanda Gómez Ruiz demanda a Carlos Andrés Pérez" in texto
    assert "Fundamento redactado y verificado." in texto
    with zipfile.ZipFile(r["paquete"]) as zf:
        nombres = set(zf.namelist())
    assert {"MANIFIESTO.txt", "verificacion.json", "liquidacion.json", "tramos.csv"} <= nombres
    r2 = docs.generar(caso_listo, "demanda_alimentos_bastium")
    assert "pendiente de redacción" in r2["texto"]
    assert any(h["control"] == "seccion_ia" for h in r2["informe"]["hallazgos"])


def test_requisitos_bloquean_salvo_borrador_forzado(ctx, casos, clientes):
    cliente = clientes.crear("Ana Ruiz", "36111222", genero="F", autoriza_datos=True)
    caso = casos.abrir_caso(cliente, "CONST_TUTELA", "Tutela salud")
    docs = ServicioDocumentos(ctx, casos)
    faltantes = docs.requisitos(caso, "accion_tutela")
    assert any("juramento" in r.mensaje.lower() or "otra tutela" in r.mensaje for r in faltantes)
    with pytest.raises(ReglaIncumplida):
        docs.generar(caso, "accion_tutela")
    casos.aplicar_datos(
        caso,
        {
            "derechos_vulnerados": "salud",
            "accion_u_omision": "niega",
            "pretension_tutela": "ordenar",
            "fecha_vulneracion": "2026-11-01",
        },
    )
    r = docs.generar(caso, "accion_tutela", forzar=True)
    assert r["estado"] == "bloqueado"


def test_version_final_mide_correcciones_y_alimenta_calidad(ctx, casos, caso_listo, tmp_path):
    docs = ServicioDocumentos(ctx, casos)
    r = docs.generar(
        caso_listo, "memorial_impulso", {"solicitud": "Se fije audiencia."}, forzar=True
    )
    final = formato(
        tmp_path / "final.docx",
        parrafo(
            r["texto"].replace(
                "Se fije audiencia.", "Se fije audiencia el 15 de diciembre de 2026 por $300.000."
            )
        ),
    )
    cambios = docs.registrar_version_final(r["id"], final)
    assert cambios["cambios"] >= 1 and "cifras" in cambios["por_tipo"]
    tipos = {f["tipo"] for f in ctx.conexion.execute("SELECT tipo FROM calidad_eventos")}
    assert "correccion_abogado" in tipos
    assert docs.informe(r["id"])["estado"] == "radicado"


def test_comparar_versiones_identicas():
    assert comparar_versiones("a b c", "a b c")["cambios"] == 0


def test_diccionario_y_guia(ctx, catalogo, tmp_path):
    validas = variables_validas(catalogo)
    for ruta in (
        "demandante.nombre",
        "m.cuota_mensual.legal",
        "f.fecha_titulo.larga",
        "liquidacion.saldo.legal",
        "cliente.identificado",
        "datos.objeto_peticion",
    ):
        assert ruta in validas
    guia = generar_guia(catalogo, tmp_path / "guia.docx")
    assert "{{ demandante.nombre }}" in texto_docx(guia)
