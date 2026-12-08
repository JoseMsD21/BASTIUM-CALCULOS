"""Contexto (auditoría y eventos), usuarios y respaldos del gestor."""

import zipfile

import pytest

from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado
from app.gestor.plataforma import bitacora
from app.gestor.plataforma.contexto import MAX_INTENTOS
from app.gestor.plataforma.respaldo import respaldar, verificar_respaldo
from app.gestor.plataforma.usuarios import ServicioUsuarios


def test_eventos_se_entregan_una_vez_y_se_reintentan(ctx):
    recibidos = []
    ctx.suscribir("caso_abierto", recibidos.append)
    ctx.publicar("caso_abierto", {"caso": 1})
    assert ctx.despachar() == 1
    assert ctx.despachar() == 0
    assert recibidos == [{"caso": 1}]

    def roto(_datos):
        raise RuntimeError("manejador caído")

    ctx.suscribir("aviso", roto)
    ctx.publicar("aviso", {"x": 1})
    assert ctx.despachar() == 0
    fila = ctx.conexion.execute("SELECT intentos, error FROM bandeja_salida WHERE tipo = 'aviso'")
    intentos, error = fila.fetchone()
    assert (intentos, error) == (1, "manejador caído")
    assert MAX_INTENTOS == 5


def test_auditar_y_eventos_de_calidad(ctx):
    ctx.auditar("PRUEBA", "caso", 3, {"campo": "valor"})
    assert bitacora.ultimos(ctx.conexion, 1)[0]["accion"] == "PRUEBA"
    evento = ctx.registrar_calidad("casos", "bloqueo", "x" * 600, severidad="alta")
    fila = ctx.conexion.execute("SELECT * FROM calidad_eventos WHERE id = ?", (evento,))
    assert len(fila.fetchone()["descripcion"]) == 500


def test_usuarios_roles_y_responsable(ctx):
    usuarios = ServicioUsuarios(ctx)
    ana = usuarios.crear("Ana Abogada", correo="ANA@Despacho.co")
    assert usuarios.obtener(ana)["correo"] == "ana@despacho.co"
    with pytest.raises(DatoInvalido):
        usuarios.crear("Sin rol válido", rol="jefe")
    with pytest.raises(DatoInvalido):
        usuarios.crear("   ")
    with pytest.raises(DatoInvalido):
        usuarios.crear("Correo malo", correo="no-es-correo")

    usuarios.actualizar(ana, rol="auxiliar", activo=False)
    assert [u["nombre"] for u in usuarios.listar(solo_activos=True)] == ["Abogado titular"]
    with pytest.raises(DatoInvalido):
        usuarios.actualizar(1, activo=False)
    with pytest.raises(NoEncontrado):
        usuarios.obtener(99)
    with pytest.raises(DatoInvalido):
        usuarios.asignar_responsable(1, ana)  # inactiva
    with pytest.raises(NoEncontrado):
        usuarios.asignar_responsable(12345, 1)  # el caso no existe


def test_respaldo_con_manifiesto_de_huellas(ctx, tmp_path):
    carpeta = ctx.config.carpeta
    (carpeta / "casos" / "1").mkdir(parents=True)
    (carpeta / "casos" / "1" / "demanda.txt").write_text("Señor Juez", encoding="utf-8")
    archivo = respaldar(ctx.conexion, carpeta, tmp_path / "respaldos", ctx.reloj)
    assert archivo.name == "bastium-respaldo-20261130-090000.zip"
    assert verificar_respaldo(archivo) == []

    alterado = tmp_path / "alterado.zip"
    with zipfile.ZipFile(archivo) as origen, zipfile.ZipFile(alterado, "w") as destino:
        for nombre in origen.namelist():
            datos = origen.read(nombre)
            if nombre == "casos/1/demanda.txt":
                datos = b"Otro texto"
            destino.writestr(nombre, datos)
    assert verificar_respaldo(alterado) == ["casos/1/demanda.txt"]
