-- Esquema de la base de datos de EnvíoMX para PostgreSQL.
-- Se ejecuta automáticamente al iniciar la app (base_datos.py),
-- y también se puede correr a mano: psql "$DATABASE_URL" -f schema.sql

CREATE TABLE IF NOT EXISTS roles (
    id_rol       SERIAL PRIMARY KEY,
    nombre_rol   VARCHAR(40)  NOT NULL UNIQUE,
    descripcion  VARCHAR(200)
);

CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario       SERIAL PRIMARY KEY,
    id_rol           INTEGER      NOT NULL REFERENCES roles (id_rol),
    nombre_completo  VARCHAR(120) NOT NULL,
    correo           VARCHAR(150) NOT NULL UNIQUE,
    telefono         VARCHAR(20),
    password_hash    VARCHAR(255),
    estado_cuenta    VARCHAR(20)  NOT NULL DEFAULT 'pendiente'
        CHECK (estado_cuenta IN ('pendiente', 'activa', 'bloqueada')),
    fecha_creacion   TIMESTAMP    DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS servicios (
    id_servicio           SERIAL PRIMARY KEY,
    nombre                VARCHAR(80)   NOT NULL UNIQUE,
    descripcion           VARCHAR(300),
    tiempo_estimado_dias  SMALLINT      CHECK (tiempo_estimado_dias >= 0),
    precio_base           NUMERIC(10,2) NOT NULL,
    activo                BOOLEAN       NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS clientes (
    id_cliente      SERIAL PRIMARY KEY,
    id_usuario      INTEGER NOT NULL UNIQUE REFERENCES usuarios (id_usuario),
    direccion       VARCHAR(200),
    ciudad          VARCHAR(100),
    estado          VARCHAR(100),
    codigo_postal   VARCHAR(10),
    fecha_registro  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cotizaciones (
    id_cotizacion      SERIAL PRIMARY KEY,
    folio              VARCHAR(30)   NOT NULL UNIQUE,
    id_cliente         INTEGER       NOT NULL REFERENCES clientes (id_cliente),
    id_servicio        INTEGER       NOT NULL REFERENCES servicios (id_servicio),
    origen_direccion   VARCHAR(200)  NOT NULL,
    origen_ciudad      VARCHAR(100)  NOT NULL,
    origen_estado      VARCHAR(100)  NOT NULL,
    origen_cp          VARCHAR(10)   NOT NULL,
    destino_direccion  VARCHAR(200)  NOT NULL,
    destino_ciudad     VARCHAR(100)  NOT NULL,
    destino_estado     VARCHAR(100)  NOT NULL,
    destino_cp         VARCHAR(10)   NOT NULL,
    peso_kg            NUMERIC(8,2)  NOT NULL,
    largo_cm           NUMERIC(8,2),
    ancho_cm           NUMERIC(8,2),
    alto_cm            NUMERIC(8,2),
    importe_estimado   NUMERIC(10,2) NOT NULL DEFAULT 0.00,
    estado             VARCHAR(20)   NOT NULL DEFAULT 'solicitada'
        CHECK (estado IN ('solicitada', 'enviada', 'aceptada', 'rechazada', 'vencida')),
    notas              VARCHAR(500),
    fecha_creacion     TIMESTAMP     DEFAULT CURRENT_TIMESTAMP,
    id_vendedor        INTEGER REFERENCES usuarios (id_usuario) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_cotizaciones_cliente  ON cotizaciones (id_cliente);
CREATE INDEX IF NOT EXISTS idx_cotizaciones_servicio ON cotizaciones (id_servicio);
CREATE INDEX IF NOT EXISTS idx_cotizaciones_vendedor ON cotizaciones (id_vendedor);

CREATE TABLE IF NOT EXISTS historial_estados_cotizacion (
    id_historial     SERIAL PRIMARY KEY,
    id_cotizacion    INTEGER     NOT NULL REFERENCES cotizaciones (id_cotizacion) ON DELETE CASCADE,
    id_usuario       INTEGER     NOT NULL REFERENCES usuarios (id_usuario) ON DELETE RESTRICT,
    estado_anterior  VARCHAR(20) NOT NULL
        CHECK (estado_anterior IN ('solicitada', 'enviada', 'aceptada', 'rechazada', 'vencida')),
    estado_nuevo     VARCHAR(20) NOT NULL
        CHECK (estado_nuevo IN ('solicitada', 'enviada', 'aceptada', 'rechazada', 'vencida')),
    fecha_cambio     TIMESTAMP   DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_historial_cotizacion ON historial_estados_cotizacion (id_cotizacion);

-- Datos iniciales
INSERT INTO roles (nombre_rol, descripcion) VALUES
    ('cliente', 'Consulta y contrata servicios de envío'),
    ('vendedor_especialista', 'Gestiona y documenta los servicios'),
    ('analista', 'Consulta estadísticas e historial'),
    ('gerente', 'Supervisa las operaciones'),
    ('administrador', 'Administra usuarios y configuración')
ON CONFLICT (nombre_rol) DO NOTHING;

INSERT INTO servicios (nombre, descripcion, tiempo_estimado_dias, precio_base, activo) VALUES
    ('Envío estándar', 'Servicio nacional de envío regular', 5, 175.00, TRUE),
    ('Envío exprés', 'Servicio nacional de envío prioritario', 2, 250.00, TRUE),
    ('Envíos empresariales', 'Modalidad de referencia para clientes empresariales', 4, 400.00, TRUE)
ON CONFLICT (nombre) DO NOTHING;
