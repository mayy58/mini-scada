"""
Simulador de un tanque de agua que se comporta como un PLC.

- Expone sus datos por Modbus TCP en el puerto 5020.
- Cada segundo actualiza el nivel del tanque (la "lógica del PLC").

Mapa de registros (holding registers):
    0 -> nivel del tanque, en décimas de % (ej: 523 = 52.3 %)
    1 -> bomba: 1 = prendida, 0 = apagada
    2 -> modo: 1 = automático, 0 = manual
"""
import asyncio
import random

from pymodbus.datastore import (
    ModbusDeviceContext,
    ModbusSequentialDataBlock,
    ModbusServerContext,
)
from pymodbus.server import StartAsyncTcpServer

# Direcciones de los registros (el "mapa" que también usará el cliente)
REG_NIVEL = 0
REG_BOMBA = 1
REG_MODO = 2

# Parámetros del proceso
NIVEL_MIN = 20.0       # % -> debajo de esto se prende la bomba (modo auto)
NIVEL_MAX = 90.0       # % -> arriba de esto se apaga la bomba (modo auto)
CAUDAL_BOMBA = 3.0     # % que sube por segundo con la bomba prendida
CONSUMO = 1.5          # % que baja por segundo en promedio (la planta usa agua)

HOLDING = 3  # código de función Modbus para holding registers


async def logica_plc(dispositivo):
    """El 'programa' del PLC: lee el estado, decide y actúa. Corre en bucle."""
    nivel = 50.0  # arrancamos con el tanque por la mitad
    dispositivo.setValues(HOLDING, REG_NIVEL, [int(nivel * 10), 0, 1])

    while True:
        bomba, modo = dispositivo.getValues(HOLDING, REG_BOMBA, count=2)

        # 1) Lógica de control (solo en modo automático)
        if modo == 1:
            if nivel < NIVEL_MIN:
                bomba = 1
            elif nivel > NIVEL_MAX:
                bomba = 0

        # 2) Física simulada: entra agua si la bomba está prendida, sale por consumo
        nivel += CAUDAL_BOMBA * bomba
        nivel -= CONSUMO * random.uniform(0.5, 1.5)
        nivel = max(0.0, min(100.0, nivel))

        # 3) Escribimos los resultados en los registros
        dispositivo.setValues(HOLDING, REG_NIVEL, [int(nivel * 10), bomba])

        estado = "PRENDIDA" if bomba else "apagada"
        print(f"Nivel: {nivel:5.1f} %  |  Bomba: {estado}  |  Modo: {'auto' if modo else 'manual'}")
        await asyncio.sleep(1)


async def main():
    # La "memoria" del PLC: 10 holding registers que arrancan en 0
    bloque = ModbusSequentialDataBlock(0, [0] * 10)
    dispositivo = ModbusDeviceContext(hr=bloque)
    contexto = ModbusServerContext(devices=dispositivo, single=True)

    asyncio.create_task(logica_plc(dispositivo))
    print("PLC simulado escuchando en el puerto 5020 (Ctrl+C para cortar)")
    await StartAsyncTcpServer(context=contexto, address=("127.0.0.1", 5020))


if __name__ == "__main__":
    asyncio.run(main())
