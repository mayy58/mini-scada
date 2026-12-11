"""
Panel HMI (la pantalla del operador).

Es un servidor web hecho con FastAPI que:
- lee el estado del PLC en vivo por Modbus,
- lee el historial de la base SQLite que llena el recolector,
- calcula las alarmas,
- y deja al operador prender o apagar la bomba y cambiar de modo.
- Pide login: el operador puede mandar órdenes; el visitante solo mirar.

Las pantallas están en static/ (index.html y login.html).
"""
import sqlite3
import threading

from fastapi import Cookie, Depends, FastAPI, Form, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pymodbus.client import ModbusTcpClient

import seguridad

# Mismo mapa de registros que el simulador
REG_NIVEL = 0
REG_BOMBA = 1
REG_MODO = 2

# Límites de alarma (más extremos que los del control automático)
ALARMA_NIVEL_BAJO = 15.0
ALARMA_NIVEL_ALTO = 95.0

BASE = "historial.db"

app = FastAPI(title="Mini SCADA - HMI")
app.mount("/static", StaticFiles(directory="static"), name="static")

plc = ModbusTcpClient("127.0.0.1", port=5020)
plc_lock = threading.Lock()  # un solo pedido Modbus a la vez


def leer_plc():
    """Devuelve (nivel, bomba, modo) o None si el PLC no responde."""
    with plc_lock:
        try:
            if not plc.connected:
                plc.connect()
            r = plc.read_holding_registers(REG_NIVEL, count=3)
            if r.isError():
                raise ConnectionError
        except Exception:
            plc.close()
            return None
    nivel_crudo, bomba, modo = r.registers
    return nivel_crudo / 10, bomba, modo


def escribir_plc(registro, valor):
    with plc_lock:
        try:
            if not plc.connected:
                plc.connect()
            r = plc.write_register(registro, valor)
            if r.isError():
                raise ConnectionError
        except Exception:
            plc.close()
            raise HTTPException(status_code=503, detail="El PLC no responde")


def calcular_alarmas(nivel):
    alarmas = []
    if nivel < ALARMA_NIVEL_BAJO:
        alarmas.append(f"Nivel BAJO: {nivel:.1f} % (mínimo {ALARMA_NIVEL_BAJO:.0f} %)")
    if nivel > ALARMA_NIVEL_ALTO:
        alarmas.append(f"Nivel ALTO: {nivel:.1f} % (máximo {ALARMA_NIVEL_ALTO:.0f} %)")
    return alarmas


# ---------- Autenticación y permisos ----------
def usuario_actual(sesion: str | None = Cookie(default=None)):
    """Dependencia: cualquier usuario logueado."""
    datos = seguridad.sesiones.get(sesion) if sesion else None
    if datos is None:
        raise HTTPException(status_code=401, detail="Tenés que iniciar sesión")
    return datos


def solo_operador(usuario=Depends(usuario_actual)):
    """Dependencia: solo el rol operador puede mandar órdenes."""
    if usuario["rol"] != "operador":
        raise HTTPException(status_code=403, detail="Tu rol solo permite mirar")
    return usuario


@app.get("/")
def pantalla(sesion: str | None = Cookie(default=None)):
    if not sesion or sesion not in seguridad.sesiones:
        return RedirectResponse("/login")
    return FileResponse("static/index.html")


@app.get("/login")
def pantalla_login():
    return FileResponse("static/login.html")


@app.post("/api/login")
def login(usuario: str = Form(), contrasena: str = Form()):
    rol = seguridad.verificar(usuario, contrasena)
    if rol is None:
        # Mismo mensaje si falla el usuario o la contraseña: no damos pistas
        return RedirectResponse("/login?error=1", status_code=303)
    seguridad.auditar(usuario, "inicio de sesión")
    respuesta = RedirectResponse("/", status_code=303)
    # httponly: JavaScript no puede leer la cookie. samesite: otra web no la puede usar.
    respuesta.set_cookie("sesion", seguridad.abrir_sesion(usuario, rol),
                         httponly=True, samesite="strict")
    return respuesta


@app.post("/api/logout")
def logout(sesion: str | None = Cookie(default=None)):
    if sesion:
        seguridad.cerrar_sesion(sesion)
    respuesta = RedirectResponse("/login", status_code=303)
    respuesta.delete_cookie("sesion")
    return respuesta


@app.get("/api/yo")
def yo(usuario=Depends(usuario_actual)):
    return usuario


# ---------- Datos del proceso ----------
@app.get("/api/estado")
def estado(usuario=Depends(usuario_actual)):
    datos = leer_plc()
    if datos is None:
        return {"comunicacion": False, "alarmas": ["Sin comunicación con el PLC"]}
    nivel, bomba, modo = datos
    return {
        "comunicacion": True,
        "nivel": nivel,
        "bomba": bool(bomba),
        "automatico": bool(modo),
        "alarmas": calcular_alarmas(nivel),
    }


@app.get("/api/historial")
def historial(minutos: int = 5, usuario=Depends(usuario_actual)):
    """Mediciones de los últimos N minutos, para el gráfico."""
    try:
        con = sqlite3.connect(BASE)
        filas = con.execute(
            """
            SELECT fecha_hora, nivel FROM mediciones
            WHERE fecha_hora >= strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime', ?)
            ORDER BY id
            """,
            (f"-{minutos} minutes",),
        ).fetchall()
        con.close()
    except sqlite3.OperationalError:
        filas = []  # todavía no hay base: el recolector no corrió
    return [{"hora": f[0][11:19], "nivel": f[1]} for f in filas]


class OrdenBomba(BaseModel):
    prendida: bool


class OrdenModo(BaseModel):
    automatico: bool


# ---------- Órdenes (solo operador, y quedan auditadas) ----------
@app.post("/api/bomba")
def mandar_bomba(orden: OrdenBomba, usuario=Depends(solo_operador)):
    # Para mandar la bomba a mano, el PLC tiene que estar en modo manual
    escribir_plc(REG_MODO, 0)
    escribir_plc(REG_BOMBA, int(orden.prendida))
    seguridad.auditar(usuario["usuario"], "prendió la bomba" if orden.prendida else "apagó la bomba")
    return {"ok": True}


@app.post("/api/modo")
def mandar_modo(orden: OrdenModo, usuario=Depends(solo_operador)):
    escribir_plc(REG_MODO, int(orden.automatico))
    seguridad.auditar(usuario["usuario"], "pasó a modo " + ("automático" if orden.automatico else "manual"))
    return {"ok": True}


@app.get("/api/auditoria")
def ver_auditoria(usuario=Depends(usuario_actual)):
    """Últimas 10 acciones, para mostrar en el panel."""
    with seguridad.conectar() as con:
        filas = con.execute(
            "SELECT fecha_hora, usuario, accion FROM auditoria ORDER BY id DESC LIMIT 10"
        ).fetchall()
    return [{"hora": f[0][11:19], "usuario": f[1], "accion": f[2]} for f in filas]
