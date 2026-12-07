-- ============================================================================
-- CASO 4 · PostgreSQL CON ERRORES DE SINTAXIS **Y SEMANTICOS** · 3 tablas
--
-- Este es el caso mas interesante de los cuatro, porque obliga a los DOS
-- verificadores a entrar en accion:
--
--   VERIFICADOR 1 (sqlglot)      detecta los errores de SINTAXIS.
--   VERIFICADOR 2 (motor real)   detecta el error SEMANTICO, que sqlglot
--                                parsea sin quejarse porque esta bien escrito.
--
-- Errores de SINTAXIS sembrados:
--   1. Falta la coma despues de nombre VARCHAR(150) NOT NULL
--   2. Falta cerrar el parentesis de NUMERIC(12, 2
--
-- Error SEMANTICO sembrado:
--   3. historial_citas.mascota_id referencia la tabla "mascotas_registradas",
--      que NO EXISTE en el script. Esta perfectamente escrito, asi que sqlglot
--      lo acepta; solo PostgreSQL puede rechazarlo al intentar crearlo de
--      verdad. Ese error viaja de vuelta al agente para que lo corrija.
-- ============================================================================

CREATE TABLE duenos (
  id         BIGSERIAL PRIMARY KEY,
  documento  VARCHAR(30)  NOT NULL UNIQUE,
  nombre     VARCHAR(150) NOT NULL
  telefono   VARCHAR(20)  NOT NULL,
  ciudad     VARCHAR(80)  NOT NULL,
  datos      JSONB        NOT NULL DEFAULT '{}',
  creado_en  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE mascotas (
  id         BIGSERIAL PRIMARY KEY,
  dueno_id   BIGINT       NOT NULL REFERENCES duenos (id),
  nombre     VARCHAR(100) NOT NULL,
  especie    VARCHAR(50)  NOT NULL,
  raza       VARCHAR(80),
  peso_kg    NUMERIC(12, 2 NOT NULL,
  nacimiento DATE
);

CREATE TABLE historial_citas (
  id          BIGSERIAL PRIMARY KEY,
  mascota_id  BIGINT       NOT NULL REFERENCES mascotas_registradas (id),
  motivo      VARCHAR(200) NOT NULL,
  diagnostico VARCHAR(300),
  costo       NUMERIC(12,2) NOT NULL,
  atendida_en TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
