"""
Asistente virtual de EnvíoMX con Google Gemini.

Responde dudas sobre envíos: materiales permitidos y prohibidos,
cómo empaquetar, cómo medir y pesar, y los servicios disponibles.
La conexión se hace con la API REST de Gemini, sin librerías extra.
"""

import json
import os
import time
import urllib.error
import urllib.request

URL_GEMINI = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{modelo}:generateContent"
)

MAX_MENSAJES_HISTORIAL = 10
MAX_CARACTERES_MENSAJE = 500


class ErrorAsistente(Exception):
    """Error controlado que se puede mostrar al usuario."""


def construir_instrucciones(servicios):
    """Arma las instrucciones del sistema con los servicios reales de la base."""

    if servicios:
        lista_servicios = "\n".join(
            f"- {s['nombre']}: {s['descripcion']}. "
            f"Tiempo estimado: {s['tiempo_estimado_dias']} días. "
            f"Precio base: ${s['precio_base']} MXN."
            for s in servicios
        )
    else:
        lista_servicios = "- (No hay servicios registrados en este momento.)"

    return f"""
Eres el asistente virtual de EnvíoMX, una empresa mexicana de paquetería nacional.
Tu trabajo es orientar a los clientes sobre sus envíos.

TEMAS QUE ATIENDES:
1. Materiales y artículos que se pueden o no se pueden enviar.
2. Cómo empaquetar correctamente cada tipo de artículo.
3. Cómo medir y pesar un paquete (largo, ancho y alto en centímetros; peso en kilogramos).
4. Los servicios de EnvíoMX y cuál conviene según la urgencia.
5. Cómo usar la página para cotizar un envío.

SERVICIOS DE ENVÍOMX (datos actuales del sistema):
{lista_servicios}

ARTÍCULOS PROHIBIDOS (no se envían):
- Explosivos, fuegos artificiales, municiones y armas.
- Líquidos o gases inflamables (gasolina, thinner, aerosoles, encendedores con gas).
- Sustancias tóxicas, corrosivas o radiactivas.
- Drogas y sustancias ilegales.
- Dinero en efectivo, billetes de lotería y títulos al portador.
- Animales vivos y restos humanos o animales.
- Material pornográfico y cualquier artículo ilegal en México.

ARTÍCULOS RESTRINGIDOS (requieren cuidado especial o validación con un vendedor):
- Baterías de litio, medicamentos, perfumes, alimentos perecederos,
  líquidos no inflamables, obras de arte, joyería y artículos de alto valor.

REGLAS DE EMPAQUE QUE PUEDES RECOMENDAR:
- Caja de cartón rígida y en buen estado, del tamaño adecuado.
- Relleno (burbuja, papel o espuma) para que nada se mueva.
- Artículos frágiles envueltos individualmente y con 5 cm de relleno por lado.
- Líquidos en recipientes bien cerrados, sellados y dentro de bolsa plástica.
- Cerrar con cinta de empaque en forma de "H" y quitar etiquetas viejas.

MEDIDAS:
- Se mide el paquete ya empacado: largo, ancho y alto en centímetros.
- Como referencia general en paquetería, el peso volumétrico se calcula como
  (largo x ancho x alto) / 5000. Aclara que el importe final lo confirma un vendedor.

CÓMO RESPONDER:
- Responde siempre en español, con tono amable y profesional.
- Sé breve: máximo 5 o 6 líneas, usa listas cortas cuando ayuden.
- No inventes precios, promociones, sucursales ni políticas que no estén aquí.
- Si te preguntan algo fuera de estos temas, indica con amabilidad que solo
  puedes ayudar con dudas de envíos de EnvíoMX.
- Si la persona quiere enviar algo, invítala a usar la sección "Cotizar envío".
- Si no estás seguro de si un artículo se puede enviar, recomienda confirmarlo
  con un vendedor al hacer la cotización.
""".strip()


def limpiar_historial(historial):
    """Valida y recorta el historial que manda el navegador."""

    mensajes = []

    if not isinstance(historial, list):
        return mensajes

    for mensaje in historial[-MAX_MENSAJES_HISTORIAL:]:
        if not isinstance(mensaje, dict):
            continue

        rol = mensaje.get("rol")
        texto = str(mensaje.get("texto", "")).strip()

        if rol not in ("usuario", "asistente") or not texto:
            continue

        mensajes.append({
            "role": "user" if rol == "usuario" else "model",
            "parts": [{"text": texto[:2000]}]
        })

    return mensajes


# Errores temporales de Gemini en los que conviene intentar con otro modelo.
CODIGOS_REINTENTABLES = {404, 429, 500, 502, 503, 504}
TIEMPO_MAXIMO_TOTAL = 45


def obtener_modelos():
    """Modelo principal seguido de los modelos de respaldo, sin repetir."""

    principal = os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip()
    respaldo = os.getenv(
        "GEMINI_MODELOS_RESPALDO",
        "gemini-flash-lite-latest,gemini-2.5-flash"
    )

    modelos = []
    for modelo in [principal] + respaldo.split(","):
        modelo = modelo.strip()
        if modelo and modelo not in modelos:
            modelos.append(modelo)

    return modelos


def llamar_gemini(modelo, cuerpo, api_key, tiempo_limite):
    """Hace una solicitud a un modelo. Regresa (datos, None) o (None, error)."""

    solicitud = urllib.request.Request(
        URL_GEMINI.format(modelo=modelo),
        data=json.dumps(cuerpo).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(solicitud, timeout=tiempo_limite) as respuesta:
            return json.loads(respuesta.read().decode("utf-8")), None

    except urllib.error.HTTPError as error:
        detalle = error.read().decode("utf-8", errors="ignore")
        mensaje = f"{modelo}: error {error.code}: {' '.join(detalle.split())[:200]}"

        if error.code in CODIGOS_REINTENTABLES:
            return None, mensaje

        raise ErrorAsistente(f"Gemini respondió con {mensaje}") from error

    except (urllib.error.URLError, TimeoutError, OSError) as error:
        motivo = getattr(error, "reason", error)
        return None, f"{modelo}: sin conexión ({type(motivo).__name__}: {motivo})"


def responder(pregunta, historial, servicios):
    """
    Envía la conversación a Gemini y regresa el texto de la respuesta.
    Si el modelo principal está saturado, intenta con los de respaldo.
    """

    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key:
        raise ErrorAsistente(
            "El asistente no está configurado. Falta GEMINI_API_KEY en el .env."
        )

    contenidos = limpiar_historial(historial)
    contenidos.append({
        "role": "user",
        "parts": [{"text": pregunta}]
    })

    cuerpo = {
        "system_instruction": {
            "parts": [{"text": construir_instrucciones(servicios)}]
        },
        "contents": contenidos,
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 800
        }
    }

    inicio = time.monotonic()
    fallos = []
    datos = None

    for numero, modelo in enumerate(obtener_modelos()):
        restante = TIEMPO_MAXIMO_TOTAL - (time.monotonic() - inicio)

        if restante < 5:
            break

        if numero > 0:
            time.sleep(1)

        datos, fallo = llamar_gemini(modelo, cuerpo, api_key, min(20, restante))

        if datos is not None:
            break

        fallos.append(fallo)

    if datos is None:
        raise ErrorAsistente(
            "Ningún modelo de Gemini respondió. " + " | ".join(fallos)
        )

    candidatos = datos.get("candidates") or []

    if not candidatos:
        raise ErrorAsistente(
            "No pude responder esa pregunta. Intenta escribirla de otra forma."
        )

    partes = candidatos[0].get("content", {}).get("parts", [])
    texto = "".join(
        parte.get("text", "")
        for parte in partes
        if not parte.get("thought")
    ).strip()

    if not texto:
        raise ErrorAsistente(
            "No pude responder esa pregunta. Intenta escribirla de otra forma."
        )

    return texto
