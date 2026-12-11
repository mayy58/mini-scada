# Mini SCADA: planta de agua

Proyecto para aprender cómo funciona un sistema SCADA de punta a punta, sin hardware: todo corre en la PC.

## Qué hay hasta ahora

- **`simulador_tanque.py`**: simula un PLC que controla un tanque de agua. Cada segundo lee el estado, decide si prender o apagar la bomba y actualiza el nivel. Expone sus datos por **Modbus TCP** (puerto 5020).
- **`leer_tanque.py`**: cliente Modbus que lee los registros del PLC cada segundo, como lo haría un SCADA.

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
venv/Scripts/python leer_tanque.py                       # terminal 2
```

## Próximos pasos

- [x] PLC simulado con Modbus
- [ ] Backend que guarda el historial en SQL
- [ ] Panel HMI web con alarmas y control de la bomba
- [ ] Login con roles (operador / visitante)
