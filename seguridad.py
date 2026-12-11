"""
Seguridad del HMI: usuarios, contraseñas y roles.

- Las contraseñas NUNCA se guardan en texto plano: se guarda un "hash"
  (PBKDF2 con sal aleatoria). Si roban la base, no pueden leer las contraseñas.
- Roles:
    operador  -> puede ver y mandar órdenes (bomba, modo)
    visitante -> solo puede mirar
- Cada orden queda registrada en la tabla "auditoria": quién, qué y cuándo.
"""
import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime

BASE = "historial.db"
ROLES = ("operador", "visitante")
ITERACIONES = 200_000  # cuantas más, más lento es probar contraseñas por fuerza bruta


def conectar():
    con = sqlite3.connect(BASE)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS usuarios (
            usuario TEXT PRIMARY KEY,
            hash    TEXT NOT NULL,
            sal     TEXT NOT NULL,
            rol     TEXT NOT NULL CHECK (rol IN ('operador', 'visitante'))
        )
        """
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS auditoria (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_hora TEXT NOT NULL,
            usuario    TEXT NOT NULL,
            accion     TEXT NOT NULL
        )
        """
    )
    return con


def _hashear(contrasena, sal):
    return hashlib.pbkdf2_hmac("sha256", contrasena.encode(), bytes.fromhex(sal), ITERACIONES).hex()


def crear_usuario(usuario, contrasena, rol):
    if rol not in ROLES:
        raise ValueError(f"El rol tiene que ser uno de {ROLES}")
    sal = secrets.token_hex(16)
    with conectar() as con:
        con.execute(
            "INSERT OR REPLACE INTO usuarios (usuario, hash, sal, rol) VALUES (?, ?, ?, ?)",
            (usuario, _hashear(contrasena, sal), sal, rol),
        )


def verificar(usuario, contrasena):
    """Devuelve el rol si usuario y contraseña son correctos, o None."""
    with conectar() as con:
        fila = con.execute(
            "SELECT hash, sal, rol FROM usuarios WHERE usuario = ?", (usuario,)
        ).fetchone()
    if fila is None:
        return None
    hash_guardado, sal, rol = fila
    # compare_digest compara en tiempo constante (evita ataques por tiempo de respuesta)
    if hmac.compare_digest(_hashear(contrasena, sal), hash_guardado):
        return rol
    return None


def auditar(usuario, accion):
    with conectar() as con:
        con.execute(
            "INSERT INTO auditoria (fecha_hora, usuario, accion) VALUES (?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), usuario, accion),
        )


# ---------- Sesiones ----------
# Al iniciar sesión se genera un token aleatorio que el navegador guarda en una cookie.
# Se guardan en memoria: si se reinicia el HMI, hay que volver a entrar.
sesiones = {}  # token -> {"usuario": ..., "rol": ...}


def abrir_sesion(usuario, rol):
    token = secrets.token_urlsafe(32)
    sesiones[token] = {"usuario": usuario, "rol": rol}
    return token


def cerrar_sesion(token):
    sesiones.pop(token, None)
