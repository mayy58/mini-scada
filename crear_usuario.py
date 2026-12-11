"""
Crea (o actualiza) un usuario del HMI.

Uso:
    venv/Scripts/python crear_usuario.py <usuario> <rol>
    rol: operador | visitante

La contraseña se pide por teclado y no se muestra en pantalla.
"""
import getpass
import sys

from seguridad import ROLES, crear_usuario

if len(sys.argv) != 3 or sys.argv[2] not in ROLES:
    print("Uso: python crear_usuario.py <usuario> <operador|visitante>")
    sys.exit(1)

usuario, rol = sys.argv[1], sys.argv[2]
contrasena = getpass.getpass("Contraseña: ")
if len(contrasena) < 8:
    print("La contraseña tiene que tener al menos 8 caracteres.")
    sys.exit(1)
if contrasena != getpass.getpass("Repetila: "):
    print("Las contraseñas no coinciden.")
    sys.exit(1)

crear_usuario(usuario, contrasena, rol)
print(f"Usuario '{usuario}' creado con rol {rol}.")
