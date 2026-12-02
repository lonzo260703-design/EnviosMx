from getpass import getpass

from app import app, db
from sqlalchemy import text
from werkzeug.security import generate_password_hash


usuarios_prueba = [
    {
        "nombre": "Cliente de Prueba Jason",
        "correo": "jasonprueba1enviomx@gmail.com",
        "telefono": "6751011010",
        "rol": "cliente"
    },
    {
        "nombre": "Vendedor de Prueba Jason",
        "correo": "jasonpruebavendedor1enviomx@gmail.com",
        "telefono": "6181010101",
        "rol": "vendedor_especialista"
    }
]


contrasena = getpass(
    "Contraseña para los usuarios de prueba (mínimo 12 caracteres): "
)

if len(contrasena) < 12:
    raise SystemExit("La contraseña debe tener al menos 12 caracteres.")


with app.app_context():

    for usuario in usuarios_prueba:

        # Buscar el rol correspondiente.
        consulta_rol = db.session.execute(
            text("""
                SELECT id_rol
                FROM roles
                WHERE nombre_rol = :rol
            """),
            {"rol": usuario["rol"]}
        ).first()

        if consulta_rol is None:
            print(
                f"No existe el rol: {usuario['rol']}"
            )
            continue

        # Comprobar si el correo ya está registrado.
        usuario_existente = db.session.execute(
            text("""
                SELECT id_usuario
                FROM usuarios
                WHERE correo = :correo
            """),
            {"correo": usuario["correo"]}
        ).first()

        if usuario_existente:
            print(
                f"El usuario ya existe: {usuario['correo']}"
            )
            continue

        # Generar hash seguro de la contraseña.
        password_hash = generate_password_hash(
            contrasena
        )

        # Insertar el usuario.
        db.session.execute(
            text("""
                INSERT INTO usuarios (
                    id_rol,
                    nombre_completo,
                    correo,
                    telefono,
                    password_hash,
                    estado_cuenta
                )
                VALUES (
                    :id_rol,
                    :nombre,
                    :correo,
                    :telefono,
                    :password_hash,
                    'activa'
                )
            """),
            {
                "id_rol": consulta_rol.id_rol,
                "nombre": usuario["nombre"],
                "correo": usuario["correo"],
                "telefono": usuario["telefono"],
                "password_hash": password_hash
            }
        )

        db.session.commit()

        print(
            f"Usuario creado correctamente: {usuario['correo']}"
        )

    print("\nProceso terminado.")