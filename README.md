# Mini SCADA: planta de agua

![Panel HMI](captura_hmi.png)

Proyecto para aprender cómo funciona un sistema SCADA de punta a punta, sin hardware: todo corre en la PC.

## Qué hay hasta ahora

- **`simulador_tanque.py`**: simula un PLC que controla un tanque de agua. Cada segundo lee el estado, decide si prender o apagar la bomba y actualiza el nivel. Expone sus datos por **Modbus TCP** (puerto 5020).
- **`leer_tanque.py`**: cliente Modbus que lee los registros del PLC cada segundo, como lo haría un SCADA.
- **`recolector.py`**: el *historian*. Lee el PLC por Modbus cada segundo y guarda cada medición en SQLite (`historial.db`). Si el PLC se cae, sigue intentando y se reconecta solo.
- **`hmi.py` + `static/index.html`**: panel HMI web (FastAPI). Muestra el tanque en vivo, alarmas de nivel y de comunicación, la tendencia de los últimos 5 minutos, y permite cambiar de modo y prender o apagar la bomba. Funciona sin internet (Chart.js guardado localmente).
- **`seguridad.py` + `crear_usuario.py`**: login con roles. El **operador** puede mandar órdenes; el **visitante** solo mirar. Contraseñas guardadas con hash PBKDF2 y sal (nunca en texto plano), cookie de sesión `HttpOnly` y `SameSite`, permisos validados en el servidor (no solo ocultando botones), y **registro de auditoría** de quién hizo cada acción.
- **`ver_historial.py`**: consultas SQL de reporte (promedios, mínimos y máximos, % de tiempo con la bomba prendida, lecturas en zona peligrosa).

## Mapa de registros Modbus (holding registers)

| Registro | Dato  | Valores                          |
|----------|-------|----------------------------------|
| 0        | Nivel | décimas de % (523 = 52,3 %)      |
| 1        | Bomba | 1 = prendida, 0 = apagada        |
| 2        | Modo  | 1 = automático, 0 = manual       |

En modo automático la bomba se prende debajo del 20 % y se apaga arriba del 90 %.

## Cómo correrlo

```bash
python -m venv venv
venv/Scripts/python -m pip install -r requirements.txt   # en Windows (Git Bash)
venv/Scripts/python simulador_tanque.py                  # terminal 1
venv/Scripts/python recolector.py                        # terminal 2: guarda en historial.db
venv/Scripts/python crear_usuario.py mayra operador      # una sola vez, crea un usuario
venv/Scripts/python crear_usuario.py invitado visitante  # una sola vez, usuario de solo lectura
venv/Scripts/python -m uvicorn hmi:app                   # terminal 3: panel en http://127.0.0.1:8000
venv/Scripts/python ver_historial.py                     # consultas SQL sobre el historial
```

## Próximos pasos

- [x] PLC simulado con Modbus
- [x] Recolector que guarda el historial en SQLite (`recolector.py`) y consultas de ejemplo (`ver_historial.py`)
- [x] Panel HMI web con alarmas y control de la bomba
- [x] Login con roles (operador / visitante) y auditoría de acciones
