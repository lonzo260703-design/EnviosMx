from app import app, enviar_correo


with app.app_context():
    destinatario = app.config.get("MAIL_USERNAME")

    if not destinatario:
        print("Falta MAIL_USERNAME en el archivo .env.")
    else:
        enviado = enviar_correo(
            destinatario,
            "Prueba SMTP desde Flask - EnvíoMX",
            (
                "Hola.\n\n"
                "Este correo confirma que Flask puede enviar mensajes "
                "mediante la conexión SMTP de Gmail.\n\n"
                "Integración SMTP de EnvíoMX."
            )
        )

        if enviado:
            print("Prueba correcta: Flask envió el correo.")
            print("Revisa la bandeja de entrada de:", destinatario)
        else:
            print("No se pudo enviar el correo.")
            print("Revisa los mensajes de error en la terminal.")
