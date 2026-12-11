"""
Panel HMI (la pantalla del operador).

Es un servidor web hecho con FastAPI que:
- lee el estado del PLC en vivo por Modbus,
- lee el historial de la base SQLite que llena el recolector,
- calcula las alarmas,
- y deja al operador prender o apagar la bomba y cambiar de modo.

La pantalla en sí está en static/index.html.
"""
import sqlite3
import threading

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pymodbus.client import ModbusTcpClient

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


@app.get("/")
def pantalla():
    return FileResponse("static/index.html")


@app.get("/api/estado")
def estado():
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
def historial(minutos: int = 5):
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


@app.post("/api/bomba")
def mandar_bomba(orden: OrdenBomba):
    # Para mandar la bomba a mano, el PLC tiene que estar en modo manual
    escribir_plc(REG_MODO, 0)
    escribir_plc(REG_BOMBA, int(orden.prendida))
    return {"ok": True}


@app.post("/api/modo")
def mandar_modo(orden: OrdenModo):
    escribir_plc(REG_MODO, int(orden.automatico))
    return {"ok": True}
