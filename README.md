# Mini SCADA: planta de agua

Sistema SCADA completo a escala, hecho en Python: un **PLC simulado** que controla un tanque de agua, comunicación por **Modbus TCP**, un **historian** que guarda las mediciones en **SQL**, y un **panel HMI web** con alarmas, tendencias, control de la bomba y **login con roles y auditoría**.

Todo corre en una PC, sin hardware.

![Panel HMI como operador](captura_hmi.png)

## Arquitectura

```mermaid
flowchart LR
    PLC["PLC simulado<br/>simulador_tanque.py"]
    REC["Historian<br/>recolector.py"]
    DB[("SQLite<br/>historial.db")]
    HMI["Servidor HMI<br/>hmi.py (FastAPI)"]
    NAV["Navegador<br/>operador / visitante"]

    REC -- "Modbus TCP: lee cada 1 s" --> PLC
    REC -- "INSERT" --> DB
    HMI -- "Modbus TCP: lee estado y escribe órdenes" --> PLC
    HMI -- "SELECT historial, usuarios, auditoría" --> DB
    NAV -- "HTTP + cookie de sesión" --> HMI
```

Es la misma estructura que un SCADA industrial: los PLC controlan el proceso, el SCADA los consulta por un protocolo industrial, guarda la historia y se la muestra al operador.

## Qué hace cada parte

| Archivo | Rol en un SCADA | Qué hace |
|---|---|---|
| `simulador_tanque.py` | PLC | Cada segundo lee el estado, decide y actúa: en modo automático prende la bomba debajo del 20 % y la apaga arriba del 90 %. Simula el llenado y el consumo. Expone todo por Modbus TCP (puerto 5020). |
| `recolector.py` | Historian | Lee el PLC por Modbus cada segundo y guarda cada medición en SQLite. Si el PLC se cae, avisa y se reconecta solo. |
| `hmi.py` + `static/` | HMI | Servidor web con FastAPI: nivel en vivo, tendencia de 5 minutos, alarmas, cambio de modo y control de la bomba. Funciona sin internet. |
| `seguridad.py` + `crear_usuario.py` | Seguridad | Usuarios con roles, contraseñas con hash y registro de auditoría. |
| `ver_historial.py` | Reportes | Consultas SQL: promedios, mínimos y máximos, % de tiempo con la bomba prendida, promedio por minuto. |
| `leer_tanque.py` | Prueba | Cliente Modbus mínimo para ver los registros del PLC. |

## Mapa de registros Modbus (holding registers)

| Registro | Dato  | Valores                          |
|----------|-------|----------------------------------|
| 0        | Nivel | décimas de % (523 = 52,3 %)      |
| 1        | Bomba | 1 = prendida, 0 = apagada        |
| 2        | Modo  | 1 = automático, 0 = manual       |

## Alarmas

Las alarmas están **separadas de los límites de control**: el control actúa al 20 % y al 90 %, y la alarma salta al 15 % y al 95 %. Así la alarma indica que el control falló, no repite lo que el PLC ya hace. También hay alarma de **pérdida de comunicación** con el PLC; en ese caso el panel bloquea los comandos para que nadie opere con datos viejos.

## Seguridad

- **Roles:** el *operador* puede mandar órdenes; el *visitante* solo mirar. Los permisos se validan en el servidor, no solo ocultando botones.
- **Contraseñas:** se guardan con hash PBKDF2-SHA256 y sal aleatoria, nunca en texto plano. La comparación es en tiempo constante.
- **Sesión:** token aleatorio en una cookie `HttpOnly` y `SameSite=Strict`.
- **Auditoría:** cada inicio de sesión y cada orden queda registrada con usuario y hora, y se ve en el panel.
- **SQL:** todas las consultas son parametrizadas, para evitar inyección SQL.

![Panel como visitante: solo lectura](captura_visitante.png)

## Cómo correrlo (Windows, Git Bash)

```bash
python -m venv venv
venv/Scripts/python -m pip install -r requirements.txt

venv/Scripts/python crear_usuario.py mayra operador       # una sola vez
venv/Scripts/python crear_usuario.py invitado visitante   # una sola vez

venv/Scripts/python simulador_tanque.py   # terminal 1: el PLC
venv/Scripts/python recolector.py         # terminal 2: el historian
venv/Scripts/python -m uvicorn hmi:app    # terminal 3: el panel en http://127.0.0.1:8000
```

## Tecnologías

Python · pymodbus (Modbus TCP) · SQLite · FastAPI · HTML, CSS y JavaScript · Chart.js

## Qué aprendí

- Cómo funciona un PLC (ciclo leer, decidir, actuar) y la diferencia entre modo automático y manual.
- Modbus TCP: modelo cliente/servidor, registros y mapa de registros.
- Qué es un historian y por qué un sistema de monitoreo tiene que tolerar fallas de comunicación. Lo probé cortando el PLC y encontré y corregí un caso en que el recolector no se reconectaba.
- Diseño de HMI: uso del color solo para alarmas, estado de comunicación siempre visible.
- Seguridad aplicada a sistemas industriales: roles, hash de contraseñas, auditoría.

## Próximas ideas

- Reconocimiento de alarmas por parte del operador (como en un SCADA real).
- Exponer los datos por **OPC UA** además de Modbus.
- Programar la misma lógica del tanque en **ladder** con CODESYS.
- Armar la misma pantalla en **Ignition** para comparar con una herramienta SCADA comercial.
