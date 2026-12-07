# Informe técnico de evidencias

**Proyecto Final — Persistencia Políglota con Agentes de IA**  
Bases de Datos II · Politécnico Colombiano Jaime Isaza Cadavid  
Docente: Manolo Pájaro Borrás

_Documento generado automáticamente el 2026-12-07 14:44 consultando los cinco motores con `python evidencias.py`._

> Cada cifra de este informe sale de una consulta real al motor, no de lo que el agente dijo que hizo. Es el mismo principio que aplica la verificación final del pipeline.

---

## 1. Motores SQL de origen

### PostgreSQL — `localhost:5433`, base `sandbox`

_Sin datos._

Reproducir:

```bash
docker exec -it bd2_postgres psql -U admin -d sandbox -c "\dt"
```


### MySQL — `localhost:3307`, base `sandbox`

| Tabla | Filas |
|---|---|
| clientes | 5 |
| pedido_producto | 5 |
| pedidos | 5 |
| productos | 5 |

Reproducir:

```bash
docker exec -it bd2_mysql mysql -uroot -psecret sandbox -e "SHOW TABLES;"
```


## 2. MongoDB — modelo documental

Base `migracion_sandbox`:

| Colección | Documentos |
|---|---|
| clientes | 5 |
| pedidos | 5 |
| productos | 5 |

Reproducir:

```bash
docker exec -it bd2_mongo mongosh migracion_sandbox --eval "db.getCollectionNames()"
```

Verificación visual: **MongoDB Compass** → `mongodb://localhost:27017`

## 3. Apache Cassandra — modelo columnar

Keyspace `migracion_sandbox`:

| Tabla CQL | Filas | Partition key | Clustering key |
|---|---|---|---|
| clientes_por_id | 5 | cliente_id | — |
| detalles_pedido | 5 | pedido_id | producto_id |
| pedidos_por_cliente | 5 | cliente_id | fecha, pedido_id |
| productos_por_categoria | 5 | categoria | producto_id |

Las claves que aparecen arriba se leen de `system_schema.columns`, es decir son las que Cassandra realmente creó.

Reproducir:

```bash
docker exec -it bd2_cassandra cqlsh -e "DESCRIBE KEYSPACE migracion_sandbox;"
```

## 4. Neo4j — modelo de grafos

**Nodos por etiqueta:**

| Etiqueta | Nodos |
|---|---|
| :Cliente | 5 |
| :Pedido | 5 |
| :Producto | 5 |

**Relaciones por tipo:**

| Tipo de relación | Cantidad |
|---|---|
| REALIZADO_POR | 5 |
| CONTIENE | 5 |

Verificación visual: **Neo4j Browser** → http://localhost:7474 (`neo4j` / `proyectobd2`)

```cypher
MATCH (n)-[r]->(m) RETURN n, r, m
```

---

## 5. Capturas de pantalla

La guía exige capturas de la interfaz en ejecución y de la verificación en cada motor. Guárdelas en `docs/capturas/` y enlácelas aquí:

| # | Qué capturar | Archivo |
|---|---|---|
| 1 | Interfaz con el script cargado y el flujo corriendo (consola de eventos) | `capturas/01_interfaz_ejecutando.png` |
| 2 | Pestaña *Detección*: patrones ponderados y puntaje | `capturas/02_deteccion.png` |
| 3 | Pestaña *SQL*: original frente a corregido | `capturas/03_sql_corregido.png` |
| 4 | Pestaña *Esquema*: tablas, PK y FK leídas del motor | `capturas/04_esquema.png` |
| 5 | Pestaña *Poblado*: conteo exacto por tabla | `capturas/05_conteo_exacto.png` |
| 6 | Pestaña *Modelado NoSQL*: justificaciones de los tres agentes | `capturas/06_nosql.png` |
| 7 | DBeaver con las tablas y filas de `sandbox` | `capturas/07_dbeaver.png` |
| 8 | MongoDB Compass con las colecciones y sus documentos | `capturas/08_compass.png` |
| 9 | `cqlsh` mostrando las tablas del keyspace | `capturas/09_cqlsh.png` |
| 10 | Neo4j Browser con el grafo dibujado | `capturas/10_neo4j_grafo.png` |
| 11 | `docker compose ps` con los seis servicios en `healthy` | `capturas/11_compose_ps.png` |

---

## 6. Pruebas automatizadas

```bash
python -m unittest discover -s pruebas -t . -v
```

- **`test_deterministas.py`** — capa que debe funcionar siempre, sin red ni API key: desnudado del SQL, detección ponderada, división de sentencias, orden topológico, validación del rango 1–50 y conformidad de los scripts de ejemplo.

- **`test_integracion.py`** — contra los motores reales: repetibilidad del segundo verificador, que la prueba no deja rastro, que sigue cazando el error semántico, y lectura del catálogo (PK, FK, columnas autogeneradas y únicas).
