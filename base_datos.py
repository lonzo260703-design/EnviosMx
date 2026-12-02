"""
Configuración e inicialización de la base de datos PostgreSQL.

- normalizar_url: adapta la URL que da Render al driver psycopg.
- inicializar: crea las tablas y datos iniciales si no existen, y
  crea el primer administrador desde variables de entorno.
"""

import os

from sqlalchemy import text
from werkzeug.security import generate_password_hash

RUTA_ESQUEMA = os.path.join(os.path.dirname(__file__), "schema.sql")


def normalizar_url(url):
    """Render entrega postgres://...; SQLAlchemy necesita postgresql+psycopg://..."""

    if not url:
        raise RuntimeError(
            "Falta DATABASE_URL en el archivo .env o en las variables de Render."
        )

    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]

    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]

    return url


def leer_sentencias():
    """Divide schema.sql en sentencias individuales."""

    with open(RUTA_ESQUEMA, encoding="utf-8") as archivo:
        lineas = [
            linea for linea in archivo
            if not linea.strip().startswith("--")
        ]

    return [
        sentencia.strip()
        for sentencia in "".join(lineas).split(";")
        if sentencia.strip()
    ]


def crear_administrador_inicial(conexion):
    """Crea un administrador con ADMIN_CORREO y ADMIN_PASSWORD si aún no hay ninguno."""

    correo = os.getenv("ADMIN_CORREO", "").strip().lower()
    contrasena = os.getenv("ADMIN_PASSWORD", "")

    if not correo or not contrasena:
        return

    if len(contrasena) < 12:
        print("ADMIN_PASSWORD debe tener al menos 12 caracteres; no se creó el administrador.")
        return

    existe = conexion.execute(text("""
        SELECT 1
        FROM usuarios AS u
        JOIN roles AS r ON u.id_rol = r.id_rol
        WHERE r.nombre_rol = 'administrador'
        LIMIT 1
    """)).first()

    if existe:
        return

    conexion.execute(
        text("""
            INSERT INTO usuarios (
                id_rol, nombre_completo, correo,
                password_hash, estado_cuenta
            )
            SELECT id_rol, :nombre, :correo, :password_hash, 'activa'
            FROM roles
            WHERE nombre_rol = 'administrador'
            ON CONFLICT (correo) DO NOTHING
        """),
        {
            "nombre": os.getenv("ADMIN_NOMBRE", "Administrador"),
            "correo": correo,
            "password_hash": generate_password_hash(contrasena)
        }
    )

    print(f"Administrador inicial creado: {correo}")


def inicializar(db):
    """Crea tablas, datos iniciales y el administrador inicial (es seguro correrlo siempre)."""

    with db.engine.begin() as conexion:
        # Evita que dos procesos inicialicen la base al mismo tiempo.
        conexion.execute(text("SELECT pg_advisory_xact_lock(726354)"))

        for sentencia in leer_sentencias():
            conexion.execute(text(sentencia))

        crear_administrador_inicial(conexion)
