import os
import html
import json
import smtplib
import urllib.error
import urllib.request
import hashlib
import hmac
from email.message import EmailMessage
from uuid import uuid4
from dotenv import load_dotenv
from flask import Flask, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from functools import wraps
from flask import session, redirect, url_for, flash
from werkzeug.security import check_password_hash
from werkzeug.security import generate_password_hash
from io import BytesIO
from datetime import datetime
from flask import send_file, jsonify
import time
import asistente
import base_datos
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

load_dotenv()

app = Flask(__name__)
# Render usa un proxy: así los enlaces de los correos salen con https.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

if not app.config["SECRET_KEY"]:
    raise RuntimeError(
        "Falta SECRET_KEY en el archivo .env. Copia .env.example y complétalo."
    )
app.config["SQLALCHEMY_DATABASE_URI"] = base_datos.normalizar_url(
    os.getenv("DATABASE_URL")
)
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    # Revisa la conexión antes de usarla (Render cierra las inactivas).
    "pool_pre_ping": True,
    # Fechas con la hora del centro de México.
    "connect_args": {"options": "-c timezone=America/Mexico_City"}
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Configuración SMTP: los datos sensibles se obtienen desde .env.
app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER", "smtp.gmail.com")
app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", "587"))
app.config["MAIL_USE_TLS"] = os.getenv(
    "MAIL_USE_TLS", "True"
).strip().lower() in ("true", "1", "yes", "si", "sí")
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_DEFAULT_SENDER"] = os.getenv(
    "MAIL_DEFAULT_SENDER",
    app.config["MAIL_USERNAME"]
)

# Brevo: envío de correo por HTTPS (necesario en Render gratuito).
app.config["BREVO_API_KEY"] = os.getenv("BREVO_API_KEY")

db = SQLAlchemy(app)

# Crea las tablas y datos iniciales si todavía no existen.
with app.app_context():
    base_datos.inicializar(db)


def crear_token_cuenta(id_usuario, proposito, password_hash=None):
    """Crea un enlace firmado para activar o recuperar una cuenta."""
    serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"])
    datos = {"id_usuario": id_usuario, "proposito": proposito}

    # El identificador invalida los enlaces de recuperación anteriores
    # cuando la contraseña cambia, sin exponer el hash en el enlace.
    if proposito == "recuperacion" and password_hash:
        clave = app.config["SECRET_KEY"].encode("utf-8")
        huella = hmac.new(
            clave, password_hash.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        datos["huella"] = huella

    return serializer.dumps(datos, salt=f"enviomx-{proposito}")


def validar_token_cuenta(token, proposito):
    """Valida firma y vigencia de un token (una hora)."""
    serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"])
    return serializer.loads(
        token,
        salt=f"enviomx-{proposito}",
        max_age=3600
    )


def enviar_correo_brevo(destinatario, asunto, cuerpo):
    """
    Envía el correo con la API HTTPS de Brevo.
    Se usa en Render, donde el plan gratuito bloquea los puertos SMTP.
    """
    remitente = app.config.get("MAIL_DEFAULT_SENDER")

    if not remitente:
        app.logger.error(
            "Falta MAIL_DEFAULT_SENDER (correo remitente verificado en Brevo)."
        )
        return False

    datos = {
        "sender": {"name": "EnvíoMX", "email": remitente},
        "to": [{"email": destinatario}],
        "subject": asunto,
        "textContent": cuerpo,
        "htmlContent": (
            "<div style=\"font-family:Arial,sans-serif;font-size:15px\">"
            + html.escape(cuerpo).replace("\n", "<br>")
            + "</div>"
        )
    }

    solicitud = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(datos).encode("utf-8"),
        headers={
            "api-key": app.config["BREVO_API_KEY"],
            "Content-Type": "application/json",
            "Accept": "application/json"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(solicitud, timeout=20):
            pass

        app.logger.info("Correo enviado con Brevo a %s.", destinatario)
        return True

    except urllib.error.HTTPError as error:
        app.logger.error(
            "Brevo rechazó el correo a %s: %s %s",
            destinatario,
            error.code,
            error.read().decode("utf-8", errors="ignore")[:300]
        )
        return False

    except Exception:
        app.logger.exception(
            "No fue posible conectar con Brevo para enviar a %s.", destinatario
        )
        return False


def enviar_correo(destinatario, asunto, cuerpo):
    """
    Envía un correo de texto.
    Usa Brevo si existe BREVO_API_KEY; si no, usa SMTP (por ejemplo Gmail).
    Devuelve True si el envío fue correcto y False si ocurrió un error.
    """
    if not destinatario or not asunto or cuerpo is None:
        app.logger.error("No se puede enviar el correo: faltan datos del mensaje.")
        return False

    if app.config.get("BREVO_API_KEY"):
        return enviar_correo_brevo(destinatario, asunto, cuerpo)

    servidor = app.config.get("MAIL_SERVER")
    puerto = app.config.get("MAIL_PORT")
    usuario = app.config.get("MAIL_USERNAME")
    contrasena = app.config.get("MAIL_PASSWORD")
    remitente = app.config.get("MAIL_DEFAULT_SENDER")

    if not all((servidor, puerto, usuario, contrasena, remitente)):
        app.logger.error(
            "Configuración SMTP incompleta. Revisa las variables MAIL_ del .env."
        )
        return False

    if not destinatario or not asunto or cuerpo is None:
        app.logger.error("No se puede enviar el correo: faltan datos del mensaje.")
        return False

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = remitente
    mensaje["To"] = destinatario
    mensaje.set_content(cuerpo)

    try:
        with smtplib.SMTP(servidor, puerto, timeout=20) as smtp:
            smtp.ehlo()

            if app.config.get("MAIL_USE_TLS"):
                smtp.starttls()
                smtp.ehlo()

            smtp.login(usuario, contrasena)
            smtp.send_message(mensaje)

        app.logger.info("Correo enviado correctamente a %s.", destinatario)
        return True

    except Exception:
        app.logger.exception(
            "No fue posible enviar el correo a %s.", destinatario
        )
        return False
def requiere_sesion(*roles_permitidos):
    def decorador(funcion):
        @wraps(funcion)
        def envoltura(*args, **kwargs):
            if not session.get("id_usuario"):
                flash("Inicia sesión para continuar.", "advertencia")
                return redirect(url_for("login"))

            if (
                roles_permitidos
                and session.get("rol") not in roles_permitidos
            ):
                return "No tienes permisos para acceder a esta sección.", 403

            return funcion(*args, **kwargs)

        return envoltura

    return decorador

@app.route("/")
def inicio():
    consulta = text("""
        SELECT id_servicio, nombre, descripcion,
               tiempo_estimado_dias, precio_base
        FROM servicios
        WHERE activo = TRUE
        ORDER BY id_servicio
    """)

    servicios = db.session.execute(
        consulta
    ).mappings().all()

    return render_template(
        "index.html",
        servicios=servicios
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        correo = request.form.get("correo", "").strip().lower()
        contrasena = request.form.get("contrasena", "")

        consulta = text("""
            SELECT
                u.id_usuario,
                u.nombre_completo,
                u.correo,
                u.password_hash,
                u.estado_cuenta,
                r.nombre_rol
            FROM usuarios AS u
            JOIN roles AS r ON u.id_rol = r.id_rol
            WHERE u.correo = :correo
            LIMIT 1
        """)

        usuario = db.session.execute(
            consulta,
            {"correo": correo}
        ).mappings().first()

        if (
            not usuario
            or not usuario["password_hash"]
            or not check_password_hash(
                usuario["password_hash"],
                contrasena
            )
        ):
            flash("Correo o contraseña incorrectos.", "error")

        elif usuario["estado_cuenta"] != "activa":
            flash("La cuenta no está activa.", "error")

        else:
            session.clear()
            session["id_usuario"] = usuario["id_usuario"]
            session["nombre_completo"] = usuario["nombre_completo"]
            session["rol"] = usuario["nombre_rol"]

            roles_internos = (
                "analista",
                "gerente",
                "administrador"
            )

            if usuario["nombre_rol"] in roles_internos:
                return redirect(
                    url_for("historial_cotizaciones")
                )

            if usuario["nombre_rol"] == "vendedor_especialista":
                return redirect(url_for("mis_asignaciones"))

            if usuario["nombre_rol"] == "cliente":
                return redirect(url_for("mis_cotizaciones"))

            return redirect(url_for("inicio"))

    return render_template("login.html")

@app.route("/activar-cuenta/<token>", methods=["GET", "POST"])
def activar_cuenta(token):
    try:
        datos = validar_token_cuenta(token, "activacion")
    except SignatureExpired:
        flash("El enlace de activación venció. Solicita uno nuevo al equipo de EnvíoMX.", "error")
        return redirect(url_for("login"))
    except BadSignature:
        flash("El enlace de activación no es válido.", "error")
        return redirect(url_for("login"))

    if datos.get("proposito") != "activacion":
        flash("El enlace de activación no es válido.", "error")
        return redirect(url_for("login"))

    usuario = db.session.execute(
        text("""
            SELECT id_usuario, nombre_completo, estado_cuenta, password_hash
            FROM usuarios
            WHERE id_usuario = :id_usuario
              AND id_rol = (
                  SELECT id_rol FROM roles WHERE nombre_rol = 'cliente'
              )
            LIMIT 1
        """),
        {"id_usuario": datos.get("id_usuario")}
    ).mappings().first()

    if (
        not usuario
        or usuario["estado_cuenta"] != "pendiente"
        or usuario["password_hash"]
    ):
        flash("La cuenta ya fue activada o el enlace dejó de ser válido.", "advertencia")
        return redirect(url_for("login"))

    if request.method == "POST":
        nueva = request.form.get("contrasena", "")
        confirmacion = request.form.get("confirmacion", "")

        if len(nueva) < 12:
            flash("La contraseña debe tener al menos 12 caracteres.", "error")
        elif nueva != confirmacion:
            flash("Las contraseñas no coinciden.", "error")
        else:
            db.session.execute(
                text("""
                    UPDATE usuarios
                    SET password_hash = :password_hash,
                        estado_cuenta = 'activa'
                    WHERE id_usuario = :id_usuario
                      AND estado_cuenta = 'pendiente'
                      AND password_hash IS NULL
                """),
                {
                    "password_hash": generate_password_hash(nueva),
                    "id_usuario": usuario["id_usuario"]
                }
            )
            db.session.commit()
            flash("Tu cuenta fue activada. Ya puedes iniciar sesión.", "correcto")
            return redirect(url_for("login"))

    return render_template("activar_cuenta.html", nombre=usuario["nombre_completo"])


@app.route("/recuperar-contrasena", methods=["GET", "POST"])
def recuperar_contrasena():
    if request.method == "POST":
        correo = request.form.get("correo", "").strip().lower()
        usuario = db.session.execute(
            text("""
                SELECT id_usuario, nombre_completo, correo, password_hash
                FROM usuarios
                WHERE correo = :correo
                  AND estado_cuenta = 'activa'
                LIMIT 1
            """),
            {"correo": correo}
        ).mappings().first()

        # Se muestra el mismo mensaje exista o no la cuenta, para no revelar
        # qué direcciones están registradas en EnvíoMX.
        if usuario and usuario["password_hash"]:
            token = crear_token_cuenta(
                usuario["id_usuario"],
                "recuperacion",
                usuario["password_hash"]
            )
            enlace = url_for(
                "restablecer_contrasena",
                token=token,
                _external=True
            )
            cuerpo = (
                f"Hola {usuario['nombre_completo']},\n\n"
                "Recibimos una solicitud para cambiar la contraseña de tu cuenta EnvíoMX.\n\n"
                "Para establecer una contraseña nueva, abre este enlace:\n"
                f"{enlace}\n\n"
                "El enlace vence en una hora y queda invalidado cuando cambies tu contraseña.\n"
                "Si no solicitaste este cambio, ignora este correo.\n\n"
                "Equipo EnvíoMX."
            )
            if not enviar_correo(
                usuario["correo"],
                "Recuperación de contraseña - EnvíoMX",
                cuerpo
            ):
                app.logger.warning(
                    "No se pudo enviar correo de recuperación a %s.", correo
                )

        flash(
            "Si el correo corresponde a una cuenta activa, recibirás instrucciones para recuperar tu contraseña.",
            "correcto"
        )
        return redirect(url_for("recuperar_contrasena"))

    return render_template("recuperar_contrasena.html")


@app.route("/restablecer-contrasena/<token>", methods=["GET", "POST"])
def restablecer_contrasena(token):
    try:
        datos = validar_token_cuenta(token, "recuperacion")
    except SignatureExpired:
        flash("El enlace de recuperación venció. Solicita uno nuevo.", "error")
        return redirect(url_for("recuperar_contrasena"))
    except BadSignature:
        flash("El enlace de recuperación no es válido.", "error")
        return redirect(url_for("recuperar_contrasena"))

    if datos.get("proposito") != "recuperacion":
        flash("El enlace de recuperación no es válido.", "error")
        return redirect(url_for("recuperar_contrasena"))

    usuario = db.session.execute(
        text("""
            SELECT id_usuario, password_hash, estado_cuenta
            FROM usuarios
            WHERE id_usuario = :id_usuario
            LIMIT 1
        """),
        {"id_usuario": datos.get("id_usuario")}
    ).mappings().first()

    if not usuario or usuario["estado_cuenta"] != "activa" or not usuario["password_hash"]:
        flash("La cuenta o el enlace de recuperación ya no son válidos.", "error")
        return redirect(url_for("recuperar_contrasena"))

    clave = app.config["SECRET_KEY"].encode("utf-8")
    huella_actual = hmac.new(
        clave, usuario["password_hash"].encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(datos.get("huella", ""), huella_actual):
        flash("Este enlace ya fue utilizado o la contraseña cambió. Solicita uno nuevo.", "error")
        return redirect(url_for("recuperar_contrasena"))

    if request.method == "POST":
        nueva = request.form.get("contrasena", "")
        confirmacion = request.form.get("confirmacion", "")

        if len(nueva) < 12:
            flash("La contraseña debe tener al menos 12 caracteres.", "error")
        elif nueva != confirmacion:
            flash("Las contraseñas no coinciden.", "error")
        elif check_password_hash(usuario["password_hash"], nueva):
            flash("La nueva contraseña debe ser diferente de la anterior.", "error")
        else:
            db.session.execute(
                text("""
                    UPDATE usuarios
                    SET password_hash = :password_hash
                    WHERE id_usuario = :id_usuario
                """),
                {
                    "password_hash": generate_password_hash(nueva),
                    "id_usuario": usuario["id_usuario"]
                }
            )
            db.session.commit()
            flash("Tu contraseña fue actualizada. Ya puedes iniciar sesión.", "correcto")
            return redirect(url_for("login"))

    return render_template("restablecer_contrasena.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Has cerrado sesión.", "correcto")
    return redirect(url_for("login"))

@app.route("/prueba-db")
def prueba_db():
    # Ruta de diagnóstico: solo disponible en modo desarrollo.
    if not app.debug:
        return "No encontrado.", 404

    try:
        resultado = db.session.execute(
            text("SELECT current_database()")
        ).scalar_one()

        return (
            "Conexion exitosa con PostgreSQL. "
            f"Base de datos activa: {resultado}"
        )

    except Exception:
        db.session.rollback()
        app.logger.exception("Error al conectar con PostgreSQL")

        return (
            "No se pudo conectar con PostgreSQL. "
            "Revisa la terminal de Flask."
        ), 500


@app.route("/cotizar", methods=["GET", "POST"])
def cotizar():
    consulta_servicios = text("""
        SELECT id_servicio, nombre, descripcion,
               tiempo_estimado_dias, precio_base
        FROM servicios
        WHERE activo = TRUE
        ORDER BY id_servicio
    """)

    servicios = db.session.execute(
        consulta_servicios
    ).mappings().all()

    error = None
    resultado = None

    servicio_seleccionado = request.args.get(
        "servicio", type=int
    )

    if request.method == "POST":
        servicio_seleccionado = request.form.get(
            "id_servicio", type=int
        )

        nombre = request.form.get(
            "nombre_completo", ""
        ).strip()

        correo = request.form.get(
            "correo", ""
        ).strip().lower()

        telefono = request.form.get(
            "telefono", ""
        ).strip()

        origen_direccion = request.form.get(
            "origen_direccion", ""
        ).strip()

        origen_ciudad = request.form.get(
            "origen_ciudad", ""
        ).strip()

        origen_estado = request.form.get(
            "origen_estado", ""
        ).strip()

        origen_cp = request.form.get(
            "origen_cp", ""
        ).strip()

        destino_direccion = request.form.get(
            "destino_direccion", ""
        ).strip()

        destino_ciudad = request.form.get(
            "destino_ciudad", ""
        ).strip()

        destino_estado = request.form.get(
            "destino_estado", ""
        ).strip()

        destino_cp = request.form.get(
            "destino_cp", ""
        ).strip()

        peso_kg = request.form.get(
            "peso_kg", type=float
        )

        largo_cm = request.form.get(
            "largo_cm", type=float
        )

        ancho_cm = request.form.get(
            "ancho_cm", type=float
        )

        alto_cm = request.form.get(
            "alto_cm", type=float
        )

        datos_obligatorios = [
            nombre, correo, telefono,
            origen_direccion, origen_ciudad,
            origen_estado, origen_cp,
            destino_direccion, destino_ciudad,
            destino_estado, destino_cp
        ]

        dimensiones = [largo_cm, ancho_cm, alto_cm]

        if not all(datos_obligatorios):
            error = "Completa todos los campos obligatorios."

        elif "@" not in correo or "." not in correo.split("@")[-1]:
            error = "Escribe un correo electrónico válido."

        elif peso_kg is None or peso_kg <= 0:
            error = "El peso debe ser mayor que cero."

        elif any(
            valor is not None and valor <= 0
            for valor in dimensiones
        ):
            error = "Las dimensiones deben ser mayores que cero."

        else:
            servicio = db.session.execute(
                text("""
                    SELECT id_servicio, nombre, precio_base
                    FROM servicios
                    WHERE id_servicio = :id_servicio
                      AND activo = TRUE
                """),
                {"id_servicio": servicio_seleccionado}
            ).mappings().first()

            if not servicio:
                error = "Selecciona un servicio disponible."

            else:
                rol_cliente = db.session.execute(
                    text("""
                        SELECT id_rol
                        FROM roles
                        WHERE nombre_rol = 'cliente'
                    """)
                ).mappings().first()

                if not rol_cliente:
                    error = (
                        "No se encontró el rol cliente. "
                        "Verifica los datos iniciales de la base de datos."
                    )

                else:
                    try:
                        usuario = db.session.execute(
                            text("""
                                SELECT
                                    id_usuario,
                                    id_rol,
                                    password_hash,
                                    estado_cuenta
                                FROM usuarios
                                WHERE correo = :correo
                            """),
                            {"correo": correo}
                        ).mappings().first()

                        if (
                            usuario
                            and usuario["id_rol"] != rol_cliente["id_rol"]
                        ):
                            error = (
                                "Ese correo ya pertenece a una cuenta "
                                "del personal. Utiliza otro correo."
                            )

                        else:
                            if usuario:
                                id_usuario = usuario["id_usuario"]
                                necesita_activacion = (
                                    usuario["estado_cuenta"] == "pendiente"
                                    and not usuario["password_hash"]
                                )
                                nombre_cliente_correo = nombre

                            else:
                                necesita_activacion = True
                                nombre_cliente_correo = nombre
                                nuevo_usuario = db.session.execute(
                                    text("""
                                        INSERT INTO usuarios (
                                            id_rol,
                                            nombre_completo,
                                            correo,
                                            telefono,
                                            estado_cuenta
                                        )
                                        VALUES (
                                            :id_rol,
                                            :nombre,
                                            :correo,
                                            :telefono,
                                            'pendiente'
                                        )
                                        RETURNING id_usuario
                                    """),
                                    {
                                        "id_rol": rol_cliente["id_rol"],
                                        "nombre": nombre,
                                        "correo": correo,
                                        "telefono": telefono
                                    }
                                )

                                id_usuario = nuevo_usuario.scalar_one()

                            cliente = db.session.execute(
                                text("""
                                    SELECT id_cliente
                                    FROM clientes
                                    WHERE id_usuario = :id_usuario
                                """),
                                {"id_usuario": id_usuario}
                            ).mappings().first()

                            if cliente:
                                id_cliente = cliente["id_cliente"]

                            else:
                                nuevo_cliente = db.session.execute(
                                    text("""
                                        INSERT INTO clientes (
                                            id_usuario,
                                            direccion,
                                            ciudad,
                                            estado,
                                            codigo_postal
                                        )
                                        VALUES (
                                            :id_usuario,
                                            :direccion,
                                            :ciudad,
                                            :estado,
                                            :codigo_postal
                                        )
                                        RETURNING id_cliente
                                    """),
                                    {
                                        "id_usuario": id_usuario,
                                        "direccion": origen_direccion,
                                        "ciudad": origen_ciudad,
                                        "estado": origen_estado,
                                        "codigo_postal": origen_cp
                                    }
                                )

                                id_cliente = nuevo_cliente.scalar_one()

                            folio = (
                                "COT-" + uuid4().hex[:10].upper()
                            )

                            db.session.execute(
                                text("""
                                    INSERT INTO cotizaciones (
                                        folio,
                                        id_cliente,
                                        id_servicio,
                                        origen_direccion,
                                        origen_ciudad,
                                        origen_estado,
                                        origen_cp,
                                        destino_direccion,
                                        destino_ciudad,
                                        destino_estado,
                                        destino_cp,
                                        peso_kg,
                                        largo_cm,
                                        ancho_cm,
                                        alto_cm,
                                        importe_estimado
                                    )
                                    VALUES (
                                        :folio,
                                        :id_cliente,
                                        :id_servicio,
                                        :origen_direccion,
                                        :origen_ciudad,
                                        :origen_estado,
                                        :origen_cp,
                                        :destino_direccion,
                                        :destino_ciudad,
                                        :destino_estado,
                                        :destino_cp,
                                        :peso_kg,
                                        :largo_cm,
                                        :ancho_cm,
                                        :alto_cm,
                                        :importe_estimado
                                    )
                                """),
                                {
                                    "folio": folio,
                                    "id_cliente": id_cliente,
                                    "id_servicio": servicio["id_servicio"],
                                    "origen_direccion": origen_direccion,
                                    "origen_ciudad": origen_ciudad,
                                    "origen_estado": origen_estado,
                                    "origen_cp": origen_cp,
                                    "destino_direccion": destino_direccion,
                                    "destino_ciudad": destino_ciudad,
                                    "destino_estado": destino_estado,
                                    "destino_cp": destino_cp,
                                    "peso_kg": peso_kg,
                                    "largo_cm": largo_cm,
                                    "ancho_cm": ancho_cm,
                                    "alto_cm": alto_cm,
                                    "importe_estimado": servicio["precio_base"]
                                }
                            )

                            db.session.commit()

                            # Notificar al cliente que su solicitud fue registrada.
                            cuerpo_correo = (
                                f"Hola {nombre},\n\n"
                                "Tu solicitud de cotización fue registrada correctamente "
                                "en EnvíoMX.\n\n"
                                f"Folio: {folio}\n"
                                f"Servicio solicitado: {servicio['nombre']}\n"
                                f"Importe estimado inicial: ${servicio['precio_base']}\n\n"
                                "Nuestro equipo revisará tu solicitud. Cuando un vendedor "
                                "prepare y envíe la cotización, recibirás otro correo "
                                "para avisarte que ya puedes consultarla en tu cuenta.\n\n"
                                "Gracias por utilizar EnvíoMX."
                            )

                            if not enviar_correo(
                                correo,
                                f"Solicitud de cotización recibida - {folio}",
                                cuerpo_correo
                            ):
                                app.logger.warning(
                                    "La cotización %s se guardó, pero no se pudo enviar "
                                    "el correo de confirmación.",
                                    folio
                                )

                            # Las cuentas nuevas o pendientes sin contraseña reciben
                            # un enlace para activar su acceso y definir su contraseña.
                            if necesita_activacion:
                                token_activacion = crear_token_cuenta(
                                    id_usuario, "activacion"
                                )
                                enlace_activacion = url_for(
                                    "activar_cuenta",
                                    token=token_activacion,
                                    _external=True
                                )
                                cuerpo_activacion = (
                                    f"Hola {nombre_cliente_correo},\n\n"
                                    "Tu cuenta de cliente en EnvíoMX está lista para activarse.\n\n"
                                    "Para activar tu cuenta y establecer tu contraseña, abre este enlace:\n"
                                    f"{enlace_activacion}\n\n"
                                    "Por seguridad, el enlace vence en una hora. "
                                    "Si no solicitaste esta cuenta, puedes ignorar este correo.\n\n"
                                    "Equipo EnvíoMX."
                                )
                                if not enviar_correo(
                                    correo,
                                    "Activa tu cuenta de EnvíoMX",
                                    cuerpo_activacion
                                ):
                                    app.logger.warning(
                                        "No se pudo enviar el enlace de activación a %s.",
                                        correo
                                    )

                            resultado = {
                                "folio": folio,
                                "nombre_servicio": servicio["nombre"],
                                "importe_estimado": servicio["precio_base"]
                            }

                    except Exception:
                        db.session.rollback()
                        app.logger.exception(
                            "Error al registrar la cotización"
                        )

                        error = (
                            "No se pudo guardar la solicitud. "
                            "Revisa la terminal de Flask."
                        )

    return render_template(
        "cotizar.html",
        servicios=servicios,
        error=error,
        resultado=resultado,
        datos=request.form,
        servicio_seleccionado=servicio_seleccionado
    )

@app.route("/cotizaciones")
@requiere_sesion(
    "analista",
    "gerente",
    "administrador"
)
def historial_cotizaciones():
    consulta = text("""
        SELECT
            c.id_cotizacion,
            c.folio,
            u.nombre_completo,
            u.correo,
            s.nombre AS servicio,
            c.importe_estimado,
            c.estado,
            c.fecha_creacion
        FROM cotizaciones AS c
        JOIN clientes AS cl
            ON c.id_cliente = cl.id_cliente
        JOIN usuarios AS u
            ON cl.id_usuario = u.id_usuario
        JOIN servicios AS s
            ON c.id_servicio = s.id_servicio
        ORDER BY c.fecha_creacion DESC
    """)

    cotizaciones = db.session.execute(
        consulta
    ).mappings().all()

    return render_template(
        "historial.html",
        cotizaciones=cotizaciones
    )


@app.route("/cotizaciones/<int:id_cotizacion>")
@requiere_sesion()
def detalle_cotizacion(id_cotizacion):
    consulta = text("""
        SELECT
            c.id_cotizacion,
            c.folio,
            c.origen_direccion,
            c.origen_ciudad,
            c.origen_estado,
            c.origen_cp,
            c.destino_direccion,
            c.destino_ciudad,
            c.destino_estado,
            c.destino_cp,
            c.peso_kg,
            c.largo_cm,
            c.ancho_cm,
            c.alto_cm,
            c.importe_estimado,
            c.estado,
            c.notas,
            c.fecha_creacion,
            c.id_cliente,
            c.id_vendedor,
            cl.id_usuario,
            u.nombre_completo,
            u.correo,
            u.telefono,
            s.nombre AS servicio,
            s.tiempo_estimado_dias
        FROM cotizaciones AS c
        JOIN clientes AS cl
            ON c.id_cliente = cl.id_cliente
        JOIN usuarios AS u
            ON cl.id_usuario = u.id_usuario
        JOIN servicios AS s
            ON c.id_servicio = s.id_servicio
        WHERE c.id_cotizacion = :id
    """)

    cotizacion = db.session.execute(
        consulta,
        {"id": id_cotizacion}
    ).mappings().first()

    if cotizacion is None:
        return "Cotización no encontrada.", 404

    rol = session.get("rol")

    roles_internos = (
    "analista",
    "gerente",
    "administrador"
)
    if rol == "cliente":
        if cotizacion["id_usuario"] != session["id_usuario"]:
            return "No tienes permiso para consultar esta cotización.", 403

    elif rol == "vendedor_especialista":
        if cotizacion["id_vendedor"] != session["id_usuario"]:
            return "Esta cotización no está asignada a tu cuenta.", 403

    elif rol not in roles_internos:
        return "No tienes permiso para consultar esta cotización.", 403
    
    return render_template(
        "detalle_cotizacion.html",
        cotizacion=cotizacion
    )
    
    
@app.route("/cambiar-contrasena", methods=["GET", "POST"])
@requiere_sesion()
def cambiar_contrasena():
    if request.method == "POST":
        actual = request.form.get("contrasena_actual", "")
        nueva = request.form.get("contrasena_nueva", "")
        confirmacion = request.form.get("confirmacion", "")

        consulta = text("""
            SELECT password_hash
            FROM usuarios
            WHERE id_usuario = :id
        """)

        usuario = db.session.execute(
            consulta,
            {"id": session["id_usuario"]}
        ).mappings().first()

        if not usuario or not usuario["password_hash"]:
            flash("No se pudo verificar la cuenta.", "error")

        elif not check_password_hash(
            usuario["password_hash"], actual
        ):
            flash("La contraseña actual es incorrecta.", "error")

        elif len(nueva) < 12:
            flash(
                "La nueva contraseña debe tener al menos 12 caracteres.",
                "error"
            )

        elif nueva != confirmacion:
            flash("Las contraseñas nuevas no coinciden.", "error")

        elif nueva == actual:
            flash(
                "La nueva contraseña debe ser diferente.",
                "error"
            )

        else:
            nuevo_hash = generate_password_hash(nueva)

            db.session.execute(
                text("""
                    UPDATE usuarios
                    SET password_hash = :password_hash
                    WHERE id_usuario = :id
                """),
                {
                    "password_hash": nuevo_hash,
                    "id": session["id_usuario"]
                }
            )

            db.session.commit()
            flash("Contraseña actualizada correctamente.", "correcto")
            return redirect(url_for("cambiar_contrasena"))

    return render_template("cambiar_contrasena.html")


@app.route("/usuarios")
@requiere_sesion("administrador")
def administrar_usuarios():
    consulta = text("""
        SELECT
            u.id_usuario,
            u.nombre_completo,
            u.correo,
            u.telefono,
            u.estado_cuenta,
            r.nombre_rol
        FROM usuarios AS u
        JOIN roles AS r ON u.id_rol = r.id_rol
        ORDER BY u.fecha_creacion DESC
    """)

    usuarios = db.session.execute(
        consulta
    ).mappings().all()

    return render_template(
        "usuarios.html",
        usuarios=usuarios
    )


@app.route("/usuarios/<int:id_usuario>/estado", methods=["POST"])
@requiere_sesion("administrador")
def cambiar_estado_usuario(id_usuario):
    nuevo_estado = request.form.get("estado", "")

    if nuevo_estado not in ("activa", "bloqueada"):
        return "Estado no permitido.", 400

    if id_usuario == session.get("id_usuario"):
        flash(
            "No puedes cambiar el estado de tu propia cuenta.",
            "error"
        )
        return redirect(url_for("administrar_usuarios"))

    consulta = text("""
        SELECT id_usuario, estado_cuenta
        FROM usuarios
        WHERE id_usuario = :id
    """)

    usuario = db.session.execute(
        consulta,
        {"id": id_usuario}
    ).mappings().first()

    if usuario is None:
        return "Usuario no encontrado.", 404

    db.session.execute(
        text("""
            UPDATE usuarios
            SET estado_cuenta = :estado
            WHERE id_usuario = :id
        """),
        {
            "estado": nuevo_estado,
            "id": id_usuario
        }
    )

    db.session.commit()

    flash("Estado de la cuenta actualizado.", "correcto")
    return redirect(url_for("administrar_usuarios"))


@app.route("/mis-cotizaciones")
@requiere_sesion("cliente")
def mis_cotizaciones():
    consulta = text("""
        SELECT
            c.id_cotizacion,
            c.folio,
            s.nombre AS servicio,
            c.importe_estimado,
            c.estado,
            c.fecha_creacion
        FROM cotizaciones AS c
        JOIN clientes AS cl
            ON c.id_cliente = cl.id_cliente
        JOIN servicios AS s
            ON c.id_servicio = s.id_servicio
        WHERE cl.id_usuario = :id_usuario
        ORDER BY c.fecha_creacion DESC
    """)

    cotizaciones = db.session.execute(
        consulta,
        {"id_usuario": session["id_usuario"]}
    ).mappings().all()

    return render_template(
        "mis_cotizaciones.html",
        cotizaciones=cotizaciones
    )
    
@app.route(
    "/mis-cotizaciones/<int:id_cotizacion>/decision",
    methods=["POST"]
)
@requiere_sesion("cliente")
def decidir_cotizacion(id_cotizacion):

    decision = request.form.get("decision", "").strip()

    # Solo se permiten estas dos decisiones.
    if decision not in ("aceptada", "rechazada"):
        flash("La decisión seleccionada no es válida.", "error")
        return redirect(url_for("mis_cotizaciones"))

    id_usuario = session["id_usuario"]

    # Comprobar que la cotización pertenece al cliente
    # y que ya fue enviada por el vendedor.
    consulta = text("""
        SELECT c.id_cotizacion
        FROM cotizaciones AS c
        JOIN clientes AS cl
            ON c.id_cliente = cl.id_cliente
        WHERE c.id_cotizacion = :id_cotizacion
          AND cl.id_usuario = :id_usuario
          AND c.estado = 'enviada'
    """)

    cotizacion = db.session.execute(
        consulta,
        {
            "id_cotizacion": id_cotizacion,
            "id_usuario": id_usuario
        }
    ).first()

    if cotizacion is None:
        flash(
            "La cotización no existe, no pertenece a tu cuenta "
            "o todavía no está disponible para decidir.",
            "error"
        )

        return redirect(url_for("mis_cotizaciones"))
    
    # Registrar la decisión del cliente.
    db.session.execute(
    text("""
        INSERT INTO historial_estados_cotizacion (
            id_cotizacion,
            id_usuario,
            estado_anterior,
            estado_nuevo
        )
        VALUES (
            :id_cotizacion,
            :id_usuario,
            'enviada',
            :estado_nuevo
        )
    """),
    {
        "id_cotizacion": id_cotizacion,
        "id_usuario": id_usuario,
        "estado_nuevo": decision
    }
)

    # Actualizar únicamente la cotización validada.
    actualizacion = text("""
        UPDATE cotizaciones AS c
        SET estado = :decision
        FROM clientes AS cl
        WHERE c.id_cliente = cl.id_cliente
          AND c.id_cotizacion = :id_cotizacion
          AND cl.id_usuario = :id_usuario
          AND c.estado = 'enviada'
    """)

    db.session.execute(
        actualizacion,
        {
            "decision": decision,
            "id_cotizacion": id_cotizacion,
            "id_usuario": id_usuario
        }
    )

    db.session.commit()

    if decision == "aceptada":
        flash(
            "Has aceptado la cotización correctamente.",
            "correcto"
        )
    else:
        flash(
            "Has rechazado la cotización.",
            "correcto"
        )

    return redirect(url_for("mis_cotizaciones"))


@app.route("/asignaciones")
@requiere_sesion("administrador")
def administrar_asignaciones():
    consulta_cotizaciones = text("""
        SELECT
            c.id_cotizacion,
            c.folio,
            u.nombre_completo AS cliente,
            s.nombre AS servicio,
            c.estado,
            c.id_vendedor,
            v.nombre_completo AS vendedor
        FROM cotizaciones AS c
        JOIN clientes AS cl
            ON c.id_cliente = cl.id_cliente
        JOIN usuarios AS u
            ON cl.id_usuario = u.id_usuario
        JOIN servicios AS s
            ON c.id_servicio = s.id_servicio
        LEFT JOIN usuarios AS v
            ON c.id_vendedor = v.id_usuario
        ORDER BY c.fecha_creacion DESC
    """)

    cotizaciones = db.session.execute(
        consulta_cotizaciones
    ).mappings().all()

    consulta_vendedores = text("""
        SELECT u.id_usuario, u.nombre_completo
        FROM usuarios AS u
        JOIN roles AS r ON u.id_rol = r.id_rol
        WHERE r.nombre_rol = 'vendedor_especialista'
          AND u.estado_cuenta = 'activa'
        ORDER BY u.nombre_completo
    """)

    vendedores = db.session.execute(
        consulta_vendedores
    ).mappings().all()

    return render_template(
        "asignaciones.html",
        cotizaciones=cotizaciones,
        vendedores=vendedores
    )


@app.route(
    "/cotizaciones/<int:id_cotizacion>/asignar",
    methods=["POST"]
)
@requiere_sesion("administrador")
def asignar_vendedor(id_cotizacion):
    vendedor_form = request.form.get("id_vendedor", "").strip()

    if not vendedor_form.isdigit():
        return "Selecciona un vendedor válido.", 400

    id_vendedor = int(vendedor_form)

    consulta = text("""
        SELECT u.id_usuario
        FROM usuarios AS u
        JOIN roles AS r ON u.id_rol = r.id_rol
        WHERE u.id_usuario = :id
          AND r.nombre_rol = 'vendedor_especialista'
          AND u.estado_cuenta = 'activa'
    """)

    vendedor = db.session.execute(
        consulta,
        {"id": id_vendedor}
    ).first()

    if vendedor is None:
        return "El vendedor no existe o no está activo.", 400

    cotizacion = db.session.execute(
        text("""
            SELECT id_cotizacion
            FROM cotizaciones
            WHERE id_cotizacion = :id
        """),
        {"id": id_cotizacion}
    ).first()

    if cotizacion is None:
        return "Cotización no encontrada.", 404

    db.session.execute(
        text("""
            UPDATE cotizaciones
            SET id_vendedor = :vendedor
            WHERE id_cotizacion = :cotizacion
        """),
        {
            "vendedor": id_vendedor,
            "cotizacion": id_cotizacion
        }
    )

    db.session.commit()

    flash("Vendedor asignado correctamente.", "correcto")
    return redirect(url_for("administrar_asignaciones"))


@app.route("/mis-asignaciones")
@requiere_sesion("vendedor_especialista")
def mis_asignaciones():
    consulta = text("""
        SELECT
            c.id_cotizacion,
            c.folio,
            u.nombre_completo AS cliente,
            s.nombre AS servicio,
            c.estado,
            c.fecha_creacion
        FROM cotizaciones AS c
        JOIN clientes AS cl
            ON c.id_cliente = cl.id_cliente
        JOIN usuarios AS u
            ON cl.id_usuario = u.id_usuario
        JOIN servicios AS s
            ON c.id_servicio = s.id_servicio
        WHERE c.id_vendedor = :id_vendedor
        ORDER BY c.fecha_creacion DESC
    """)

    cotizaciones = db.session.execute(
        consulta,
        {"id_vendedor": session["id_usuario"]}
    ).mappings().all()

    return render_template(
        "mis_asignaciones.html",
        cotizaciones=cotizaciones
    )

@app.route(
    "/cotizaciones/<int:id_cotizacion>/enviar",
    methods=["POST"]
)
@requiere_sesion("vendedor_especialista")
def enviar_cotizacion(id_cotizacion):

    id_vendedor = session["id_usuario"]

    # Verificar que la cotización exista,
    # esté asignada al vendedor y siga solicitada.
    consulta = text("""
        SELECT
            c.id_cotizacion,
            c.folio,
            u.nombre_completo AS nombre_cliente,
            u.correo,
            s.nombre AS servicio
        FROM cotizaciones AS c
        JOIN clientes AS cl
            ON c.id_cliente = cl.id_cliente
        JOIN usuarios AS u
            ON cl.id_usuario = u.id_usuario
        JOIN servicios AS s
            ON c.id_servicio = s.id_servicio
        WHERE c.id_cotizacion = :id_cotizacion
          AND c.id_vendedor = :id_vendedor
          AND c.estado = 'solicitada'
    """)

    cotizacion = db.session.execute(
        consulta,
        {
            "id_cotizacion": id_cotizacion,
            "id_vendedor": id_vendedor
        }
    ).mappings().first()

    if cotizacion is None:
        flash(
            "La cotización no existe, no está asignada a tu cuenta "
            "o ya fue procesada.",
            "error"
        )

        return redirect(url_for("mis_asignaciones"))
    # Registrar el cambio de estado.
    db.session.execute(
    text("""
        INSERT INTO historial_estados_cotizacion (
            id_cotizacion,
            id_usuario,
            estado_anterior,
            estado_nuevo
        )
        VALUES (
            :id_cotizacion,
            :id_usuario,
            'solicitada',
            'enviada'
        )
    """),
    {
        "id_cotizacion": id_cotizacion,
        "id_usuario": id_vendedor
    }
)
    # Cambiar el estado a enviada.
    actualizacion = text("""
        UPDATE cotizaciones
        SET estado = 'enviada'
        WHERE id_cotizacion = :id_cotizacion
          AND id_vendedor = :id_vendedor
          AND estado = 'solicitada'
    """)

    db.session.execute(
        actualizacion,
        {
            "id_cotizacion": id_cotizacion,
            "id_vendedor": id_vendedor
        }
    )

    db.session.commit()

    # Avisar al cliente que la cotización ya está disponible en su cuenta.
    cuerpo_correo = (
        f"Hola {cotizacion['nombre_cliente']},\n\n"
        "Tenemos buenas noticias: un vendedor de EnvíoMX ha preparado "
        "y enviado tu cotización.\n\n"
        f"Folio: {cotizacion['folio']}\n"
        f"Servicio: {cotizacion['servicio']}\n\n"
        "Inicia sesión en EnvíoMX y entra en la sección 'Mis cotizaciones' "
        "para consultar el estado y los detalles de tu cotización.\n\n"
        "Gracias por utilizar EnvíoMX."
    )

    if not enviar_correo(
        cotizacion["correo"],
        f"Tu cotización está disponible - {cotizacion['folio']}",
        cuerpo_correo
    ):
        app.logger.warning(
            "La cotización %s se marcó como enviada, pero no se pudo "
            "notificar al cliente por correo.",
            cotizacion["folio"]
        )

    flash(
        "La cotización se marcó como enviada correctamente.",
        "correcto"
    )

    return redirect(url_for("mis_asignaciones"))



@app.route("/cotizaciones/<int:id_cotizacion>/historial")
@requiere_sesion(
    "analista",
    "gerente",
    "administrador"
)
def historial_cotizacion(id_cotizacion):

    consulta = text("""
        SELECT
            h.estado_anterior,
            h.estado_nuevo,
            h.fecha_cambio,
            u.nombre_completo AS usuario
        FROM historial_estados_cotizacion AS h
        JOIN usuarios AS u
            ON h.id_usuario = u.id_usuario
        WHERE h.id_cotizacion = :id_cotizacion
        ORDER BY h.fecha_cambio ASC
    """)

    historial = db.session.execute(
        consulta,
        {"id_cotizacion": id_cotizacion}
    ).mappings().all()

    return render_template(
        "historial_cotizacion.html",
        historial=historial,
        id_cotizacion=id_cotizacion
    )

@app.route("/panel-administrativo")
@requiere_sesion("administrador")
def panel_administrativo():

    # Total de cotizaciones.
    total_cotizaciones = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM cotizaciones
        """)
    ).scalar()

    # Cotizaciones agrupadas por estado.
    consulta_estados = text("""
        SELECT estado, COUNT(*) AS cantidad
        FROM cotizaciones
        GROUP BY estado
    """)

    resultados_estados = db.session.execute(
        consulta_estados
    ).mappings().all()

    # Inicializar todos los estados en cero.
    cotizaciones_por_estado = {
        "solicitada": 0,
        "enviada": 0,
        "aceptada": 0,
        "rechazada": 0,
        "vencida": 0
    }

    # Agregar los resultados obtenidos de la base de datos.
    for resultado in resultados_estados:
        cotizaciones_por_estado[resultado["estado"]] = (
            resultado["cantidad"]
        )

    # Cotizaciones sin vendedor asignado.
    pendientes_asignacion = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM cotizaciones
            WHERE id_vendedor IS NULL
              AND estado = 'solicitada' 
        """)
    ).scalar()

    # Total de clientes registrados.
    total_clientes = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM usuarios AS u
            JOIN roles AS r
                ON u.id_rol = r.id_rol
            WHERE r.nombre_rol = 'cliente'
        """)
    ).scalar()

    # Vendedores especialistas activos.
    vendedores_activos = db.session.execute(
        text("""
            SELECT COUNT(*)
            FROM usuarios AS u
            JOIN roles AS r
                ON u.id_rol = r.id_rol
            WHERE r.nombre_rol = 'vendedor_especialista'
              AND u.estado_cuenta = 'activa'
        """)
    ).scalar()

    # Obtener las últimas cinco cotizaciones.
    consulta_recientes = text("""
        SELECT
            c.id_cotizacion,
            c.folio,
            u.nombre_completo AS cliente,
            s.nombre AS servicio,
            c.estado,
            c.fecha_creacion,
            c.id_vendedor
        FROM cotizaciones AS c
        JOIN clientes AS cl
            ON c.id_cliente = cl.id_cliente
        JOIN usuarios AS u
            ON cl.id_usuario = u.id_usuario
        JOIN servicios AS s
            ON c.id_servicio = s.id_servicio
        ORDER BY c.fecha_creacion DESC
        LIMIT 5
    """)

    # Filtros del panel administrativo.
    fecha_inicio = request.args.get("fecha_inicio", "").strip()
    fecha_fin = request.args.get("fecha_fin", "").strip()
    estado_filtro = request.args.get("estado", "").strip()

    # Validar el estado seleccionado.
    estados_validos = [
        "solicitada",
        "enviada",
        "aceptada",
        "rechazada",
        "vencida"
    ]

    if estado_filtro not in estados_validos:
        estado_filtro = ""

    # Construir la consulta de cotizaciones recientes.
    consulta_recientes = """
        SELECT
            c.id_cotizacion,
            c.folio,
            u.nombre_completo AS cliente,
            s.nombre AS servicio,
            c.estado,
            c.fecha_creacion,
            c.id_vendedor
        FROM cotizaciones c
        INNER JOIN clientes cl
            ON c.id_cliente = cl.id_cliente
        INNER JOIN usuarios u
            ON cl.id_usuario = u.id_usuario
        INNER JOIN servicios s
            ON c.id_servicio = s.id_servicio
        WHERE 1 = 1
    """

    parametros_recientes = {}

    if fecha_inicio:
        consulta_recientes += """
            AND CAST(c.fecha_creacion AS DATE) >= CAST(:fecha_inicio AS DATE)
        """
        parametros_recientes["fecha_inicio"] = fecha_inicio

    if fecha_fin:
        consulta_recientes += """
            AND CAST(c.fecha_creacion AS DATE) <= CAST(:fecha_fin AS DATE)
        """
        parametros_recientes["fecha_fin"] = fecha_fin

    if estado_filtro:
        consulta_recientes += """
            AND c.estado = :estado
        """
        parametros_recientes["estado"] = estado_filtro

    consulta_recientes += """
        ORDER BY c.fecha_creacion DESC
        LIMIT 20
    """

    cotizaciones_recientes = db.session.execute(
        text(consulta_recientes),
        parametros_recientes
    ).mappings().all()
    
    # Cotizaciones registradas durante los últimos seis meses.
    consulta_mensual = text("""
        SELECT
            TO_CHAR(fecha_creacion, 'YYYY-MM') AS mes,
            COUNT(*) AS cantidad
        FROM cotizaciones
        WHERE fecha_creacion >= DATE_TRUNC('month', CURRENT_DATE)
                                - INTERVAL '5 months'
        GROUP BY TO_CHAR(fecha_creacion, 'YYYY-MM')
        ORDER BY mes ASC
    """)

    resultados_mensuales = db.session.execute(
        consulta_mensual
    ).mappings().all()

    meses = [
        resultado["mes"]
        for resultado in resultados_mensuales
    ]

    cantidades_mensuales = [
        resultado["cantidad"]
        for resultado in resultados_mensuales
    ]    

    return render_template(
        "panel_administrativo.html",
        total_cotizaciones=total_cotizaciones,
        cotizaciones_por_estado=cotizaciones_por_estado,
        pendientes_asignacion=pendientes_asignacion,
        total_clientes=total_clientes,
        vendedores_activos=vendedores_activos,
        cotizaciones_recientes=cotizaciones_recientes,
        meses=meses,
        cantidades_mensuales=cantidades_mensuales,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        estado_filtro=estado_filtro
    )

@app.route("/panel-administrativo/exportar-excel")
@requiere_sesion("administrador")
def exportar_cotizaciones_excel():

    # Obtener filtros enviados desde el panel.
    fecha_inicio = request.args.get("fecha_inicio", "").strip()
    fecha_fin = request.args.get("fecha_fin", "").strip()
    estado_filtro = request.args.get("estado", "").strip()

    estados_validos = [
        "solicitada",
        "enviada",
        "aceptada",
        "rechazada",
        "vencida"
    ]

    # Validar fechas.
    try:
        if fecha_inicio:
            datetime.strptime(fecha_inicio, "%Y-%m-%d")

        if fecha_fin:
            datetime.strptime(fecha_fin, "%Y-%m-%d")

    except ValueError:
        return "Formato de fecha inválido.", 400

    # Validar que la fecha inicial no sea posterior a la final.
    if fecha_inicio and fecha_fin and fecha_inicio > fecha_fin:
        return "La fecha inicial no puede ser posterior a la fecha final.", 400

    if estado_filtro not in estados_validos:
        estado_filtro = ""

    # Consulta de cotizaciones.
    consulta = """
        SELECT
            c.folio,
            cliente.nombre_completo AS cliente,
            s.nombre AS servicio,
            c.origen_ciudad,
            c.origen_estado,
            c.destino_ciudad,
            c.destino_estado,
            c.peso_kg,
            c.importe_estimado,
            c.estado,
            c.fecha_creacion,
            vendedor.nombre_completo AS vendedor
        FROM cotizaciones c
        INNER JOIN clientes cl
            ON c.id_cliente = cl.id_cliente
        INNER JOIN usuarios cliente
            ON cl.id_usuario = cliente.id_usuario
        INNER JOIN servicios s
            ON c.id_servicio = s.id_servicio
        LEFT JOIN usuarios vendedor
            ON c.id_vendedor = vendedor.id_usuario
        WHERE 1 = 1
    """

    parametros = {}

    if fecha_inicio:
        consulta += """
            AND CAST(c.fecha_creacion AS DATE) >= CAST(:fecha_inicio AS DATE)
        """
        parametros["fecha_inicio"] = fecha_inicio

    if fecha_fin:
        consulta += """
            AND CAST(c.fecha_creacion AS DATE) <= CAST(:fecha_fin AS DATE)
        """
        parametros["fecha_fin"] = fecha_fin

    if estado_filtro:
        consulta += """
            AND c.estado = :estado
        """
        parametros["estado"] = estado_filtro

    consulta += """
        ORDER BY c.fecha_creacion DESC
    """

    resultados = db.session.execute(
        text(consulta),
        parametros
    ).mappings().all()

    # Crear libro de Excel.
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Cotizaciones"

    # Encabezados.
    encabezados = [
        "Folio",
        "Cliente",
        "Servicio",
        "Ciudad origen",
        "Estado origen",
        "Ciudad destino",
        "Estado destino",
        "Peso (kg)",
        "Importe estimado",
        "Estado",
        "Fecha de creación",
        "Vendedor asignado"
    ]

    hoja.append(encabezados)

    # Estilo de encabezados.
    for celda in hoja[1]:
        celda.font = Font(
            bold=True,
            color="FFFFFF"
        )

        celda.fill = PatternFill(
            fill_type="solid",
            fgColor="21618C"
        )

        celda.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )

    # Agregar información.
    for cotizacion in resultados:

        hoja.append([
            cotizacion["folio"],
            cotizacion["cliente"],
            cotizacion["servicio"],
            cotizacion["origen_ciudad"],
            cotizacion["origen_estado"],
            cotizacion["destino_ciudad"],
            cotizacion["destino_estado"],
            float(cotizacion["peso_kg"]),
            float(cotizacion["importe_estimado"]),
            cotizacion["estado"],
            cotizacion["fecha_creacion"].strftime("%Y-%m-%d %H:%M:%S")
                if cotizacion["fecha_creacion"] else "",
            cotizacion["vendedor"] or "Sin asignar"
        ])

    # Formato de columnas numéricas.
    for fila in range(2, hoja.max_row + 1):
        hoja.cell(row=fila, column=8).number_format = '0.00'
        hoja.cell(row=fila, column=9).number_format = '$#,##0.00'

    # Ajustar ancho de columnas.
    for columna in hoja.columns:
        letra = columna[0].column_letter

        ancho_maximo = max(
            len(str(celda.value or ""))
            for celda in columna
        )

        hoja.column_dimensions[letra].width = min(
            ancho_maximo + 3,
            35
        )

    # Mejorar navegación en Excel.
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions

    # Crear archivo en memoria.
    archivo = BytesIO()
    libro.save(archivo)
    archivo.seek(0)

    # Nombre del archivo.
    nombre_archivo = (
        f"reporte_cotizaciones_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    )

    return send_file(
        archivo,
        as_attachment=True,
        download_name=nombre_archivo,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@app.route("/panel-administrativo/desempeno-vendedores")
@requiere_sesion("administrador")
def reporte_desempeno_vendedores():

    consulta = text("""
        SELECT
            u.id_usuario,
            u.nombre_completo,
            u.correo,

            COUNT(c.id_cotizacion) AS total_asignadas,

            COALESCE(
                SUM(
                    CASE
                        WHEN c.estado = 'solicitada' THEN 1
                        ELSE 0
                    END
                ), 0
            ) AS solicitadas,

            COALESCE(
                SUM(
                    CASE
                        WHEN c.estado = 'enviada' THEN 1
                        ELSE 0
                    END
                ), 0
            ) AS enviadas,

            COALESCE(
                SUM(
                    CASE
                        WHEN c.estado = 'aceptada' THEN 1
                        ELSE 0
                    END
                ), 0
            ) AS aceptadas,

            COALESCE(
                SUM(
                    CASE
                        WHEN c.estado = 'rechazada' THEN 1
                        ELSE 0
                    END
                ), 0
            ) AS rechazadas,

            COALESCE(
                SUM(
                    CASE
                        WHEN c.estado = 'vencida' THEN 1
                        ELSE 0
                    END
                ), 0
            ) AS vencidas,

            COALESCE(
                ROUND(
                    100.0 * SUM(
                        CASE
                            WHEN c.estado = 'aceptada' THEN 1
                            ELSE 0
                        END
                    ) /
                    NULLIF(
                        SUM(
                            CASE
                                WHEN c.estado IN ('aceptada', 'rechazada')
                                THEN 1
                                ELSE 0
                            END
                        ), 0
                    ),
                    2
                ),
                0
            ) AS tasa_aceptacion

        FROM usuarios u

        INNER JOIN roles r
            ON u.id_rol = r.id_rol

        LEFT JOIN cotizaciones c
            ON u.id_usuario = c.id_vendedor

        WHERE
            r.nombre_rol = 'vendedor_especialista'
            AND u.estado_cuenta = 'activa'

        GROUP BY
            u.id_usuario,
            u.nombre_completo,
            u.correo

        ORDER BY
            tasa_aceptacion DESC,
            total_asignadas DESC
    """)

    vendedores = db.session.execute(
        consulta
    ).mappings().all()

    return render_template(
        "desempeno_vendedores.html",
        vendedores=vendedores
    )

# ---------------------------------------------------------------
# Asistente virtual (chat con Gemini)
# ---------------------------------------------------------------

LIMITE_MENSAJES_CHAT = 20
VENTANA_CHAT_SEGUNDOS = 600


@app.route("/asistente", methods=["POST"])
def asistente_chat():
    datos = request.get_json(silent=True) or {}
    pregunta = str(datos.get("mensaje", "")).strip()

    if not pregunta:
        return jsonify(error="Escribe una pregunta."), 400

    if len(pregunta) > asistente.MAX_CARACTERES_MENSAJE:
        return jsonify(
            error="Tu pregunta es muy larga. Resúmela un poco."
        ), 400

    # Límite sencillo por sesión para no agotar la cuota de Gemini.
    ahora = time.time()
    registros = [
        marca for marca in session.get("chat_registros", [])
        if ahora - marca < VENTANA_CHAT_SEGUNDOS
    ]

    if len(registros) >= LIMITE_MENSAJES_CHAT:
        return jsonify(
            error="Llegaste al límite de preguntas. Intenta en unos minutos."
        ), 429

    registros.append(ahora)
    session["chat_registros"] = registros

    servicios = db.session.execute(
        text("""
            SELECT nombre, descripcion,
                   tiempo_estimado_dias, precio_base
            FROM servicios
            WHERE activo = TRUE
            ORDER BY id_servicio
        """)
    ).mappings().all()

    try:
        respuesta = asistente.responder(
            pregunta,
            datos.get("historial", []),
            servicios
        )

    except asistente.ErrorAsistente as error:
        app.logger.error("Asistente: %s", error)
        return jsonify(
            error="El asistente no está disponible por ahora. Intenta más tarde."
        ), 503

    return jsonify(respuesta=respuesta)


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "False") == "True")