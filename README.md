# EnvíoMX

Sistema web para cotizar y gestionar envíos de paquetería, hecho con Flask y MySQL.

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

Python · Flask · Flask-SQLAlchemy · MySQL (PyMySQL) · openpyxl · Google Gemini API · HTML/CSS/JS (Jinja2)

## Instalación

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

3. Crea la base de datos en MySQL e importa la estructura:
   ```bash
   mysql -u root -p -e "CREATE DATABASE enviomx"
   mysql -u root -p enviomx < database.sql
   ```

4. Copia `.env.example` como `.env` y llena tus datos (clave secreta, conexión a MySQL, correo y `GEMINI_API_KEY` para el asistente).

5. Crea un administrador:
   ```bash
   python crear_administrador.py
   ```

6. Ejecuta la aplicación:
   ```bash
   python app.py
   ```
   Abre http://127.0.0.1:5000

## Scripts auxiliares

| Archivo | Uso |
|---|---|
| `crear_administrador.py` | Crea una cuenta de administrador |
| `crear_usuarios_prueba.py` | Crea un cliente y un vendedor de prueba |
| `probar_correo.py` | Prueba la conexión SMTP directamente |
| `probar_correo_flask.py` | Prueba el envío de correo desde Flask |

## Estructura

```
EnviosMx/
├── app.py               # Aplicación Flask (rutas y lógica)
├── asistente.py         # Asistente virtual con Gemini
├── database.sql         # Estructura y datos iniciales de MySQL
├── templates/           # Vistas HTML
├── static/              # Estilos (css/) y scripts (js/)
├── requirements.txt
└── .env.example         # Variables de entorno de ejemplo
```
