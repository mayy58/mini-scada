"""
Consultas SQL sobre el historial: lo que usaría un reporte de producción.
Se puede correr mientras el recolector sigue guardando.
"""
import sqlite3

conexion = sqlite3.connect("historial.db")

existe = conexion.execute(
    "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'mediciones'"
).fetchone()
if existe is None:
    print("Todavía no hay historial. Corré primero el recolector.")
    raise SystemExit

print("=== Últimas 5 mediciones ===")
for fila in conexion.execute(
    "SELECT fecha_hora, nivel, bomba FROM mediciones ORDER BY id DESC LIMIT 5"
):
    print(fila)

print("\n=== Resumen general ===")
total, promedio, minimo, maximo = conexion.execute(
    "SELECT COUNT(*), AVG(nivel), MIN(nivel), MAX(nivel) FROM mediciones"
).fetchone()
if total == 0:
    print("Todavía no hay mediciones. Corré primero el recolector.")
else:
    print(f"Mediciones: {total}")
    print(f"Nivel promedio: {promedio:.1f} %  (mín {minimo:.1f} %, máx {maximo:.1f} %)")

    (pct_bomba,) = conexion.execute(
        "SELECT 100.0 * SUM(bomba) / COUNT(*) FROM mediciones"
    ).fetchone()
    print(f"La bomba estuvo prendida el {pct_bomba:.0f} % del tiempo")

    print("\n=== Promedio por minuto ===")
    for minuto, prom in conexion.execute(
        """
        SELECT substr(fecha_hora, 1, 16) AS minuto, ROUND(AVG(nivel), 1)
        FROM mediciones
        GROUP BY minuto
        ORDER BY minuto DESC
        LIMIT 5
        """
    ):
        print(minuto, prom, "%")

    (alertas,) = conexion.execute(
        "SELECT COUNT(*) FROM mediciones WHERE nivel < 15 OR nivel > 95"
    ).fetchone()
    print(f"\nLecturas en zona peligrosa (<15 % o >95 %): {alertas}")

conexion.close()
