-- ============================================================================
-- CASO 3 · MySQL CON ERRORES DE SINTAXIS · 3 tablas relacionadas
--
-- Que demuestra:
--   * El dialecto se sigue detectando aunque el script NO PARSEE en ningun
--     motor: el desempate por parseo queda neutralizado y deciden solo los
--     patrones lexicos ponderados.
--   * Se dispara el VERIFICADOR 1 (sqlglot) y con el, el agente corrector.
--
-- Errores intencionales sembrados:
--   1. Falta la coma despues de `nit` VARCHAR(30) NOT NULL
--   2. Falta cerrar el parentesis de DECIMAL(12, 2
--   3. "WHRE" esta mal escrito: deberia ser WHERE
--
-- Las relaciones PK/FK estan completas para que, una vez corregido, el script
-- sirva de entrada al resto del pipeline.
-- ============================================================================

CREATE TABLE `proveedores` (
  `id`      INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `nombre`  VARCHAR(120) NOT NULL,
  `nit`     VARCHAR(30)  NOT NULL
  `ciudad`  VARCHAR(80)  NOT NULL,
  `correo`  VARCHAR(180) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_proveedores_nit` (`nit`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `insumos` (
  `id`            INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  `proveedor_id`  INT UNSIGNED  NOT NULL,
  `codigo`        VARCHAR(40)   NOT NULL,
  `descripcion`   VARCHAR(150)  NOT NULL,
  `costo`         DECIMAL(12, 2 NOT NULL,
  `unidad`        VARCHAR(20)   NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_insumos_codigo` (`codigo`),
  CONSTRAINT `fk_insumos_proveedor`
    FOREIGN KEY (`proveedor_id`) REFERENCES `proveedores` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `compras` (
  `id`          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  `insumo_id`   INT UNSIGNED  NOT NULL,
  `cantidad`    INT           NOT NULL,
  `valor_total` DECIMAL(12,2) NOT NULL,
  `comprada_en` DATETIME      NOT NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_compras_insumo`
    FOREIGN KEY (`insumo_id`) REFERENCES `insumos` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

SELECT `descripcion`, IFNULL(SUM(`costo`), 0) AS costo_total
FROM `insumos`
WHRE `costo` > 1000
ORDER BY costo_total DESC
LIMIT 0, 10;
