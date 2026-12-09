"""Interfaz web de punta a punta con un cliente ASGI mínimo (sin red ni httpx)."""

import re

import pytest

pytest.importorskip("starlette")
pytest.importorskip("multipart")

from app.gestor.web.app import leer_abonos  # noqa: E402


def test_seguridad_host_cookie_csrf_y_csp(web):
    cliente, _ = web
    assert cliente.pedir("GET", "/", host="malicioso.com")["estado"] == 400
    assert cliente.pedir("GET", "/", cookies=False)["estado"] == 403
    r = cliente.pedir("GET", "/?llave=llave-de-prueba", cookies=False)
    assert r["estado"] == 303 and "HttpOnly" in r["cabeceras"]["set-cookie"]
    r = cliente.pedir("GET", "/")
    assert r["estado"] == 200 and "script-src 'self'" in r["cabeceras"]["content-security-policy"]
    sin_ficha = cliente.pedir("POST", "/vigilar", datos={"csrf": "falsa"})
    assert sin_ficha["estado"] == 403
    assert cliente.pedir("GET", "/salud", cookies=False)["estado"] == 200


def test_todas_las_pantallas_responden(web):
    cliente, _ = web
    for ruta in (
        "/",
        "/casos",
        "/casos/nuevo",
        "/clientes",
        "/conocimiento",
        "/avisos",
        "/ajustes",
    ):
        r = cliente.pedir("GET", ruta)
        assert r["estado"] == 200, ruta
        assert "BASTIUM" in r["texto"]


def test_flujo_completo_desde_el_navegador(web):
    cliente, sistema = web
    r = cliente.pedir(
        "POST",
        "/casos/nuevo",
        {
            "nombre": "María Gómez",
            "documento": "52123456",
            "documento_tipo": "CC",
            "genero": "F",
            "tipo_persona": "natural",
            "autoriza": "si",
            "tipo_proceso": "FAM_EJECUTIVO_ALIMENTOS",
            "rol": "demandante",
            "titulo": "Alimentos Sofía",
            "relato": "Radicado 41001-31-10-002-2025-00123-00. No paga desde noviembre.",
        },
    )
    assert r["estado"] == 303 and r["cabeceras"]["location"].endswith("/propuesta")
    caso_id = int(re.search(r"/casos/(\d+)/", r["cabeceras"]["location"]).group(1))
    assert (
        "41001311000220250012300" in cliente.pedir("GET", f"/casos/{caso_id}/propuesta")["texto"]
    )
    r = cliente.pedir("POST", f"/casos/{caso_id}/propuesta", {"radicado": "si"})
    assert r["estado"] == 303
    r = cliente.pedir(
        "POST",
        f"/casos/{caso_id}/datos",
        {
            "ciudad_juzgado": "Neiva",
            "fecha_titulo": "2024-05-10",
            "cuota_mensual": "300.000",
            "dia_pago": "5",
            "tipo_reajuste": "Ninguno",
            "cuotas_adeudadas_desde": "2026-06-05",
            "titulo_ejecutivo": "Acta de conciliación",
            "autoridad_titulo": "Comisaría Segunda",
        },
    )
    assert "error" not in r["cabeceras"]["location"]
    cliente.pedir(
        "POST",
        f"/casos/{caso_id}/parte",
        {
            "rol": "demandado",
            "nombre": "Carlos Pérez",
            "documento": "1075222333",
            "genero": "M",
            "direccion": "Calle 5",
        },
    )
    cliente.pedir(
        "POST",
        f"/casos/{caso_id}/hecho",
        {"texto": "El demandado no paga la cuota desde junio de 2026."},
    )
    cliente.pedir(
        "POST",
        f"/casos/{caso_id}/parte",
        {
            "rol": "alimentario",
            "nombre": "Sofía Pérez",
            "genero": "F",
            "fecha_nacimiento": "2015-03-12",
        },
    )
    r = cliente.pedir(
        "POST",
        f"/casos/{caso_id}/liquidar",
        {"corte": "2026-11-30", "abonos": "20/07/2026; 100.000", "fuente_parametros": "manual"},
    )
    assert "ok=" in r["cabeceras"]["location"]
    r = cliente.pedir(
        "POST", f"/casos/{caso_id}/documento", {"plantilla": "demanda_ejecutiva_alimentos"}
    )
    assert "ok=" in r["cabeceras"]["location"], r["cabeceras"]["location"]
    pagina = cliente.pedir("GET", f"/casos/{caso_id}")["texto"]
    assert "Demanda ejecutiva de alimentos" in pagina and "Huella de verificación" in pagina
    doc_id = sistema.ctx.conexion.execute("SELECT id FROM documentos").fetchone()[0]
    descarga = cliente.pedir("GET", f"/documentos/{doc_id}")
    assert descarga["estado"] == 200 and descarga["cuerpo"][:2] == b"PK"
    assert cliente.pedir("GET", f"/documentos/{doc_id}/informe")["estado"] == 200


def test_error_de_dominio_se_muestra_en_espanol(web):
    cliente, _ = web
    r = cliente.pedir("GET", "/casos/999")
    assert r["estado"] == 404 and "No existe el caso 999" in r["texto"]


def test_api_letras_y_lectura_de_abonos(web):
    cliente, _ = web
    r = cliente.pedir("GET", "/api/letras?valor=1.500.000")
    assert "UN MILLÓN QUINIENTOS MIL PESOS" in r["texto"]
    assert len(leer_abonos("15/01/2026; 100.000\n\n2026-02-01;50.000;Consignación")) == 2


def test_respaldos_desde_ajustes(web):
    from app.gestor.plataforma.llaves import AlmacenEnMemoria

    cliente, sistema = web
    sistema.respaldos.almacen = AlmacenEnMemoria()
    texto = cliente.pedir("GET", "/ajustes")["texto"]
    assert "Configurar respaldos cifrados" in texto and "IA externa llega después" in texto
    assert "BASTIUM_BUZON_CLAVE" not in texto and "GEMINI_API_KEY" not in texto
    r = cliente.pedir("POST", "/respaldos/configurar", {})
    assert r["estado"] == 200 and r["cabeceras"]["cache-control"] == "no-store"
    clave = re.search(r"((?:[A-Z2-7]{4}-){13}[A-Z2-7]{4})", r["texto"]).group(1)
    assert "UNA sola vez" in r["texto"] and clave
    texto = cliente.pedir("GET", "/ajustes")["texto"]
    assert clave not in texto and "Respaldar ahora" in texto and "Falta la copia fuera" in texto
    r = cliente.pedir("POST", "/respaldos/ahora", {})
    assert r["estado"] == 303 and "Respaldo+cifrado" in r["cabeceras"]["location"]
    r = cliente.pedir("POST", "/respaldos/probar", {})
    assert (
        "Prueba+de+restauraci" in r["cabeceras"]["location"]
        and "ok=" in r["cabeceras"]["location"]
    )
    assert cliente.pedir("POST", "/respaldos/otra", {})["estado"] == 404
    assert cliente.pedir("POST", "/respaldos/configurar", {})["estado"] in (400, 409, 422)


def test_prueba_de_restauracion_fallida_se_muestra_como_error(web):
    from app.gestor.plataforma.llaves import AlmacenEnMemoria

    cliente, sistema = web
    sistema.respaldos.almacen = AlmacenEnMemoria()
    cliente.pedir("POST", "/respaldos/configurar", {})
    archivo = sorted(sistema.respaldos.carpeta.glob("*.cifrado"))[-1]
    datos = bytearray(archivo.read_bytes())
    datos[-1] ^= 0x01
    archivo.write_bytes(bytes(datos))
    r = cliente.pedir("POST", "/respaldos/probar", {})
    assert "error=" in r["cabeceras"]["location"]
