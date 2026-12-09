"""Inicio de sesión por usuario en la interfaz: activación, temporales, salida y vencimiento."""

import re

import pytest

pytest.importorskip("starlette")
pytest.importorskip("multipart")

from app.gestor.web.acceso import COOKIE_USUARIO  # noqa: E402

CLAVE_ADMIN = "caballo-correcto-bateria"


def _guardar_sesion(cliente, respuesta):
    galleta = respuesta["cabeceras"].get("set-cookie", "")
    encontrada = re.match(rf"{COOKIE_USUARIO}=([^;]*)", galleta)
    if encontrada and encontrada.group(1) not in ("", '""'):
        cliente.cookies[COOKIE_USUARIO] = encontrada.group(1)
    else:
        cliente.cookies.pop(COOKIE_USUARIO, None)
    return respuesta


def _ingresar(cliente, usuario_id, clave):
    r = cliente.pedir("POST", "/ingresar", datos={"usuario_id": usuario_id, "clave": clave})
    return _guardar_sesion(cliente, r)


def _activar(cliente):
    r = cliente.pedir(
        "POST", "/mi-clave", datos={"nueva": CLAVE_ADMIN, "confirmacion": CLAVE_ADMIN}
    )
    assert r["estado"] == 303 and r["cabeceras"]["location"].startswith("/ingresar")
    return r


def test_sin_contrasenas_no_pide_ingreso(web):
    cliente, _ = web
    assert cliente.pedir("GET", "/")["estado"] == 200
    assert cliente.pedir("GET", "/ingresar")["cabeceras"]["location"] == "/"
    ajustes = cliente.pedir("GET", "/ajustes")["texto"]
    assert "Activar el acceso con contraseña" in ajustes


def test_activar_ingresar_trabajar_y_salir(web):
    cliente, sistema = web
    malo = cliente.pedir("POST", "/mi-clave", datos={"nueva": "corta", "confirmacion": "otra"})
    destino = malo["cabeceras"]["location"]
    assert "/ajustes" in destino and "error=" in destino
    _activar(cliente)

    # Sin sesión, todo lleva a la pantalla de ingreso (también un POST).
    assert cliente.pedir("GET", "/casos")["cabeceras"]["location"] == "/ingresar"
    assert cliente.pedir("POST", "/vigilar", datos={})["cabeceras"]["location"] == "/ingresar"
    pantalla = cliente.pedir("GET", "/ingresar")
    assert pantalla["estado"] == 200 and "Abogado titular" in pantalla["texto"]

    fallido = _ingresar(cliente, 1, "equivocada-123")
    assert "error=" in fallido["cabeceras"]["location"] and COOKIE_USUARIO not in cliente.cookies

    r = _ingresar(cliente, 1, CLAVE_ADMIN)
    assert r["cabeceras"]["location"].startswith("/?ok=")
    assert "HttpOnly" in r["cabeceras"]["set-cookie"]
    assert "samesite=strict" in r["cabeceras"]["set-cookie"].lower()
    inicio = cliente.pedir("GET", "/")
    assert inicio["estado"] == 200 and "Abogado titular" in inicio["texto"]
    assert "Salir" in inicio["texto"]
    assert cliente.pedir("GET", "/ingresar")["cabeceras"]["location"] == "/"

    cliente.pedir("POST", "/usuarios/crear", datos={"nombre": "Laura", "rol": "abogado"})
    creado = sistema.ctx.conexion.execute(
        "SELECT usuario_id FROM bitacora WHERE accion = 'USUARIO' ORDER BY id DESC"
    ).fetchone()
    assert creado["usuario_id"] == 1

    salida = _guardar_sesion(cliente, cliente.pedir("POST", "/salir", datos={}))
    assert salida["cabeceras"]["location"].startswith("/ingresar")
    assert cliente.pedir("GET", "/")["cabeceras"]["location"] == "/ingresar"
    acciones = [
        a for (a,) in sistema.ctx.conexion.execute("SELECT accion FROM bitacora ORDER BY id")
    ]
    assert acciones.count("INGRESO") == 1 and "SALIDA" in acciones
    assert "INGRESO_FALLIDO" in acciones


def test_temporal_obliga_a_cambiar_y_la_bitacora_queda_a_su_nombre(web):
    cliente, sistema = web
    laura = sistema.usuarios.crear("Laura Abogada", "abogado", "laura@despacho.co")
    _activar(cliente)
    _ingresar(cliente, 1, CLAVE_ADMIN)
    pagina = cliente.pedir("POST", "/usuarios/clave-temporal", datos={"usuario_id": laura})
    assert pagina["estado"] == 200 and pagina["cabeceras"]["cache-control"] == "no-store"
    temporal = re.search(r"[A-Za-z2-9]{4}-[A-Za-z2-9]{4}-[A-Za-z2-9]{4}", pagina["texto"])[0]
    cliente.pedir("POST", "/salir", datos={})

    r = _ingresar(cliente, laura, temporal)
    assert r["cabeceras"]["location"].startswith("/mi-clave")
    # Con temporal solo puede cambiarla (o salir).
    assert cliente.pedir("GET", "/casos")["cabeceras"]["location"] == "/mi-clave"
    assert "temporal" in cliente.pedir("GET", "/mi-clave")["texto"]
    distinta = cliente.pedir(
        "POST",
        "/mi-clave",
        datos={"actual": temporal, "nueva": "laura-clave-propia", "confirmacion": "otra-cosa-xx"},
    )
    assert "error=" in distinta["cabeceras"]["location"]
    hecho = cliente.pedir(
        "POST",
        "/mi-clave",
        datos={
            "actual": temporal,
            "nueva": "laura-clave-propia",
            "confirmacion": "laura-clave-propia",
        },
    )
    assert hecho["cabeceras"]["location"].startswith("/?ok=")
    assert cliente.pedir("GET", "/casos")["estado"] == 200

    # Lo que hace queda a su nombre; y no puede gestionar usuarios.
    cliente.pedir("POST", "/vigilar", datos={})
    negado = cliente.pedir("POST", "/usuarios/crear", datos={"nombre": "Otro", "rol": "consulta"})
    assert "Solo+un+administrador" in negado["cabeceras"]["location"]
    temporal_ajena = cliente.pedir("POST", "/usuarios/clave-temporal", datos={"usuario_id": 1})
    assert "Solo+un+administrador" in temporal_ajena["cabeceras"]["location"]
    cambio = sistema.ctx.conexion.execute(
        "SELECT usuario_id FROM bitacora WHERE accion = 'CLAVE_CAMBIADA'"
    ).fetchone()
    assert cambio["usuario_id"] == laura
    assert sistema.ctx.usuario_id == 1  # el contexto vuelve al administrador entre peticiones


def test_sesion_vence_y_se_cierra_al_desactivar_o_restablecer(web):
    cliente, sistema = web
    ana = sistema.usuarios.crear("Ana", "auxiliar")
    _activar(cliente)
    _ingresar(cliente, 1, CLAVE_ADMIN)
    sesion_admin = cliente.cookies[COOKIE_USUARIO]
    sistema.ctx.reloj.avanzar(hours=8, minutes=1)
    assert cliente.pedir("GET", "/")["cabeceras"]["location"] == "/ingresar"

    _ingresar(cliente, 1, CLAVE_ADMIN)
    assert cliente.cookies[COOKIE_USUARIO] != sesion_admin
    temporal = sistema.usuarios.asignar_temporal(ana)
    admin = cliente.cookies[COOKIE_USUARIO]

    cliente.cookies.pop(COOKIE_USUARIO)
    _ingresar(cliente, ana, temporal)
    sesion_ana = cliente.cookies[COOKIE_USUARIO]
    assert cliente.pedir("GET", "/mi-clave")["estado"] == 200

    # El administrador le restablece la contraseña: su sesión abierta se cierra.
    cliente.cookies[COOKIE_USUARIO] = admin
    cliente.pedir("POST", "/usuarios/clave-temporal", datos={"usuario_id": ana})
    cliente.cookies[COOKIE_USUARIO] = sesion_ana
    assert cliente.pedir("GET", "/mi-clave")["cabeceras"]["location"] == "/ingresar"

    # Si la desactivan, su sesión deja de servir.
    cliente.cookies.pop(COOKIE_USUARIO)
    nueva = sistema.usuarios.asignar_temporal(ana)
    _ingresar(cliente, ana, nueva)
    sistema.usuarios.actualizar(ana, activo=False)
    assert cliente.pedir("GET", "/mi-clave")["cabeceras"]["location"] == "/ingresar"
    assert "Ana" not in cliente.pedir("GET", "/ingresar")["texto"]


def test_ajustes_muestra_el_estado_del_acceso(web):
    cliente, sistema = web
    sistema.usuarios.crear("Laura", "abogado")
    _activar(cliente)
    _ingresar(cliente, 1, CLAVE_ADMIN)
    texto = cliente.pedir("GET", "/ajustes")["texto"]
    assert "Activo." in texto and "Dar acceso" in texto and "Restablecer contraseña" in texto
