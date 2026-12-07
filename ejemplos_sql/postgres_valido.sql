-- ============================================================================
-- CASO 2 · PostgreSQL VALIDO · 4 tablas relacionadas
--
-- Que demuestra:
--   * Deteccion por patrones ponderados exclusivos de PostgreSQL: BIGSERIAL,
--     JSONB, TIMESTAMPTZ, operador de cast ::tipo.
--   * Relaciones 1:N (sede -> empleados, sede -> equipos) y una FK adicional
--     entre empleados y equipos para que el grafo de Neo4j tenga profundidad.
-- ============================================================================

CREATE TABLE sedes (
  id          BIGSERIAL PRIMARY KEY,
  codigo      VARCHAR(20)  NOT NULL UNIQUE,
  nombre      VARCHAR(120) NOT NULL,
  ciudad      VARCHAR(80)  NOT NULL,
  creada_en   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE empleados (
  id          BIGSERIAL PRIMARY KEY,
  sede_id     BIGINT       NOT NULL REFERENCES sedes (id),
  documento   VARCHAR(30)  NOT NULL UNIQUE,
  nombre      VARCHAR(150) NOT NULL,
  cargo       VARCHAR(80)  NOT NULL,
  salario     NUMERIC(12,2) NOT NULL,
  datos       JSONB        NOT NULL DEFAULT '{}',
  ingreso     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE equipos (
  id            BIGSERIAL PRIMARY KEY,
  sede_id       BIGINT       NOT NULL REFERENCES sedes (id),
  serial_activo VARCHAR(60)  NOT NULL UNIQUE,
  tipo          VARCHAR(50)  NOT NULL,
  marca         VARCHAR(60)  NOT NULL,
  valor         NUMERIC(12,2) NOT NULL
);

CREATE TABLE asignaciones (
  id           BIGSERIAL PRIMARY KEY,
  empleado_id  BIGINT      NOT NULL REFERENCES empleados (id),
  equipo_id    BIGINT      NOT NULL REFERENCES equipos (id),
  desde        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  observacion  VARCHAR(200)
);
