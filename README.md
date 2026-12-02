# EnvíoMX

Sistema web para cotizar y gestionar envíos de paquetería, hecho con Flask y PostgreSQL. Listo para desplegar en Render.

## Funciones

- Cotización de envíos para clientes, con creación y activación de cuenta por correo.
- Inicio de sesión, cambio y recuperación de contraseña.
- Asignación de cotizaciones a vendedores especialistas.
- Envío de cotizaciones al cliente, que puede aceptarlas o rechazarlas.
- Historial de estados de cada cotización.
- Panel administrativo con exportación a Excel y reporte de desempeño de vendedores.
- Administración de usuarios.
- Asistente virtual con IA (Google Gemini) para dudas de materiales, empaque y medidas.

## Roles

| Rol | Puede |
|---|---|
| Cliente | Cotizar y ver sus cotizaciones |
| Vendedor especialista | Atender las cotizaciones que tiene asignadas |
| Analista / Gerente | Consultar el historial de cotizaciones |
| Administrador | Asignar cotizaciones, administrar usuarios, panel, reportes y exportación a Excel |

## Tecnologías

Python · Flask · Flask-SQLAlchemy · PostgreSQL (psycopg) · Gunicorn · openpyxl · Google Gemini API · HTML/CSS/JS (Jinja2)

## Despliegue en Render

El archivo `render.yaml` crea la app web y la base de datos PostgreSQL (plan gratuito).

1. En Render: **New → Blueprint** y selecciona este repositorio.
2. Render pedirá estas variables:
   - `ADMIN_CORREO` y `ADMIN_PASSWORD` (mínimo 12 caracteres): primer administrador.
   - `GEMINI_API_KEY`: key del asistente virtual.
   - `BREVO_API_KEY` y `MAIL_DEFAULT_SENDER`: correo para activar cuentas y recuperar contraseñas (ver abajo).
3. Da clic en **Apply**. Al arrancar, la app crea sola las tablas, los datos iniciales y el administrador.

### Correo con Brevo

El plan gratuito de Render bloquea los puertos SMTP, así que en Render los correos salen por la API de Brevo (gratis, 300 al día):

1. Crea una cuenta en brevo.com y verifica el correo remitente en **Senders, Domains & Dedicated IPs → Senders**.
2. Crea una API key en **SMTP & API → API Keys**.
3. En Render, en **Environment**, agrega `BREVO_API_KEY` y `MAIL_DEFAULT_SENDER` (el remitente verificado).

> En el plan gratuito, la app se duerme tras 15 minutos sin uso (tarda ~1 minuto en despertar) y la base de datos vence a los 30 días.

## Instalación local

1. Clona el repositorio:
   ```bash
   git clone https://github.com/lonzo260703-design/EnviosMx.git
   cd EnviosMx
   ```

2. Crea un entorno virtual e instala las dependencias:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # Linux / macOS
   pip install -r requirements.txt
   ```

3. Crea una base de datos vacía en PostgreSQL llamada `enviomx` (con pgAdmin o `createdb enviomx`).

4. Copia `.env.example` como `.env` y llena tus datos.

5. Ejecuta la aplicación:
   ```bash
   python app.py
   ```
   Las tablas y el administrador (`ADMIN_CORREO` / `ADMIN_PASSWORD`) se crean al iniciar.
   Abre http://127.0.0.1:5000

## Scripts auxiliares

| Archivo | Uso |
|---|---|
| `crear_administrador.py` | Crea otra cuenta de administrador |
| `crear_usuarios_prueba.py` | Crea un cliente y un vendedor de prueba |
| `probar_correo.py` | Prueba la conexión SMTP directamente |
| `probar_correo_flask.py` | Prueba el envío de correo desde Flask |

## Estructura

```
EnviosMx/
├── app.py               # Aplicación Flask (rutas y lógica)
├── asistente.py         # Asistente virtual con Gemini
├── base_datos.py        # Conexión e inicialización de PostgreSQL
├── schema.sql           # Tablas y datos iniciales
├── render.yaml          # Configuración de despliegue en Render
├── templates/           # Vistas HTML
├── static/              # Estilos (css/) y scripts (js/)
├── requirements.txt
└── .env.example         # Variables de entorno de ejemplo
```
