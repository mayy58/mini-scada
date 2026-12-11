"""
Cliente Modbus: se conecta al PLC simulado y lee sus registros cada segundo.
Es lo que hace un SCADA, en versión mínima.
"""
import time

from pymodbus.client import ModbusTcpClient

cliente = ModbusTcpClient("127.0.0.1", port=5020)
cliente.connect()

try:
    while True:
        respuesta = cliente.read_holding_registers(0, count=3)
        if respuesta.isError():
            print("Error leyendo el PLC:", respuesta)
        else:
            nivel, bomba, modo = respuesta.registers
            print(f"Leído por Modbus -> nivel {nivel / 10:.1f} %, bomba {bomba}, modo {modo}")
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    cliente.close()
