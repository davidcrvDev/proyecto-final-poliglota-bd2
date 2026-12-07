-- ============================================================================
-- CASO 1 · MySQL VALIDO · 4 tablas relacionadas
--
-- Que demuestra:
--   * Deteccion de dialecto por patrones ponderados: backticks, AUTO_INCREMENT,
--     ENGINE=, DEFAULT CHARSET, UNSIGNED, DATETIME, IFNULL, LIMIT offset,count.
--   * Un modelo con relaciones 1:N (cliente -> pedidos) y una relacion N:M
--     resuelta con TABLA PUENTE (pedido_producto), que es justo lo que el
--     agente de Neo4j debe convertir en una relacion y no en un nodo.
--   * Para MongoDB: detalle_pedido es candidato natural a ir EMBEBIDO dentro
--     del documento del pedido.
-- ============================================================================

CREATE TABLE `clientes` (
  `id`         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `nombre`     VARCHAR(120) NOT NULL,
  `correo`     VARCHAR(180) NOT NULL,
  `ciudad`     VARCHAR(80)  NOT NULL,
  `telefono`   VARCHAR(20),
  `activo`     TINYINT(1)   NOT NULL DEFAULT 1,
  `creado_en`  DATETIME     NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_clientes_correo` (`correo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `productos` (
  `id`              INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  `sku`             VARCHAR(40)   NOT NULL,
  `nombre`          VARCHAR(150)  NOT NULL,
  `categoria`       VARCHAR(60)   NOT NULL,
  `precio_unitario` DECIMAL(12,2) NOT NULL,
  `stock`           INT           NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_productos_sku` (`sku`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `pedidos` (
  `id`            INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  `cliente_id`    INT UNSIGNED  NOT NULL,
  `fecha`         DATETIME      NOT NULL,
  `estado`        VARCHAR(20)   NOT NULL DEFAULT 'PENDIENTE',
  `total`         DECIMAL(12,2) NOT NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_pedidos_cliente`
    FOREIGN KEY (`cliente_id`) REFERENCES `clientes` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Tabla puente N:M entre pedidos y productos.
CREATE TABLE `pedido_producto` (
  `id`           INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  `pedido_id`    INT UNSIGNED  NOT NULL,
  `producto_id`  INT UNSIGNED  NOT NULL,
  `cantidad`     INT           NOT NULL,
  `precio_linea` DECIMAL(12,2) NOT NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_detalle_pedido`
    FOREIGN KEY (`pedido_id`) REFERENCES `pedidos` (`id`),
  CONSTRAINT `fk_detalle_producto`
    FOREIGN KEY (`producto_id`) REFERENCES `productos` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
