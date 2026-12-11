"""
Recolector (el "historian" del SCADA).

Cada segundo lee el PLC por Modbus y guarda la medición en una base SQLite.
Si el PLC no responde, avisa y sigue intentando: en una planta real
el recolector nunca se tiene que caer.
"""
import sqlite3
import time
from datetime import datetime

from pymodbus.client import ModbusTcpClient

BASE = "historial.db"
INTERVALO = 1  # segundos entre lecturas


def crear_tabla(conexion):
    conexion.execute(
        """
        CREATE TABLE IF NOT EXISTS mediciones (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_hora TEXT    NOT NULL,
            nivel      REAL    NOT NULL,  -- en %
            bomba      INTEGER NOT NULL,  -- 1 = prendida
            modo       INTEGER NOT NULL   -- 1 = automático
        )
        """
    )
    conexion.commit()


def main():
    conexion = sqlite3.connect(BASE)
    crear_tabla(conexion)

    cliente = ModbusTcpClient("127.0.0.1", port=5020)
    print(f"Guardando mediciones en {BASE} (Ctrl+C para cortar)")

    try:
        while True:
            if not cliente.connected:
                cliente.connect()  # si el PLC no está, falla y lo reintentamos

            try:
                respuesta = cliente.read_holding_registers(0, count=3)
            except Exception:
                respuesta = None

            if respuesta is None or respuesta.isError():
                print("⚠ No se pudo leer el PLC. ¿Está corriendo el simulador?")
                # Cerramos la conexión rota: en la próxima vuelta se abre una nueva
                cliente.close()
            else:
                nivel_crudo, bomba, modo = respuesta.registers
                nivel = nivel_crudo / 10  # 523 -> 52.3 %
                ahora = datetime.now().isoformat(timespec="seconds")

                # Los "?" evitan inyección SQL: nunca armes el SQL pegando strings
                conexion.execute(
                    "INSERT INTO mediciones (fecha_hora, nivel, bomba, modo) VALUES (?, ?, ?, ?)",
                    (ahora, nivel, bomba, modo),
                )
                conexion.commit()
                print(f"{ahora}  nivel {nivel:5.1f} %  bomba {bomba}  modo {modo}  -> guardado")

            time.sleep(INTERVALO)
    except KeyboardInterrupt:
        pass
    finally:
        cliente.close()
        conexion.close()


if __name__ == "__main__":
    main()
