# Informe técnico de evidencias

**Proyecto Final — Persistencia Políglota con Agentes de IA**  
Bases de Datos II · Politécnico Colombiano Jaime Isaza Cadavid  
Docente: Manolo Pájaro Borrás

_Documento generado automáticamente el 2026-12-08 23:02 consultando los cinco motores con `python evidencias.py`._

> Cada cifra de este informe sale de una consulta real al motor, no de lo que el agente dijo que hizo. Es el mismo principio que aplica la verificación final del pipeline.

---

## 1. Motores SQL de origen

### PostgreSQL — `localhost:5433`, base `sandbox`

| Tabla | Filas |
|---|---|
| duenos | 5 |
| historial_citas | 5 |
| mascotas | 5 |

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
| duenos | 5 |

Reproducir:

```bash
docker exec -it bd2_mongo mongosh migracion_sandbox --eval "db.getCollectionNames()"
```

Verificación visual: **MongoDB Compass** → `mongodb://localhost:27017`

## 3. Apache Cassandra — modelo columnar

Keyspace `migracion_sandbox`:

| Tabla CQL | Filas | Partition key | Clustering key |
|---|---|---|---|
| citas_por_mascota | 5 | mascota_id | atendida_en, id |
| mascotas_por_dueno | 5 | dueno_id | id |

Las claves que aparecen arriba se leen de `system_schema.columns`, es decir son las que Cassandra realmente creó.

Reproducir:

```bash
docker exec -it bd2_cassandra cqlsh -e "DESCRIBE KEYSPACE migracion_sandbox;"
```

## 4. Neo4j — modelo de grafos

**Nodos por etiqueta:**

| Etiqueta | Nodos |
|---|---|
| :Dueno | 5 |
| :Mascota | 5 |
| :Cita | 5 |

**Relaciones por tipo:**

| Tipo de relación | Cantidad |
|---|---|
| PERTENECE_A | 5 |
| REGISTRADA_EN | 5 |

Verificación visual: **Neo4j Browser** → http://localhost:7474 (`neo4j` / `proyectobd2`)

```cypher
MATCH (n)-[r]->(m) RETURN n, r, m
```

---

## 5. Capturas de pantalla

Las 11 capturas se generan automáticamente con `python capturas.py` (las de navegador) y `.\capturas_terminal.ps1` (las de consola).

### 5.1 · 11_compose_ps.png

Los seis servicios del `docker-compose` en estado `healthy`.

![11_compose_ps.png](capturas/11_compose_ps.png)

### 5.2 · 01_interfaz_ejecutando.png

La interfaz con el script cargado y el flujo corriendo. La consola de eventos avanza en vivo sin bloquear la página, porque el pipeline se ejecuta en un hilo aparte.

![01_interfaz_ejecutando.png](capturas/01_interfaz_ejecutando.png)

### 5.3 · 02_deteccion.png

Pestaña *Detección*: el puntaje con el que se decidió el motor y cada patrón con su peso. Nótese que el script no parsea en ningún dialecto —está roto— y aun así se clasifica bien, solo con los patrones léxicos.

![02_deteccion.png](capturas/02_deteccion.png)

### 5.4 · 03_sql_corregido.png

Pestaña *SQL*: el script original frente al que devolvió el agente tras pasar los dos verificadores, con su enlace de descarga.

![03_sql_corregido.png](capturas/03_sql_corregido.png)

### 5.5 · 04_esquema.png

Pestaña *Esquema*: tablas, llaves primarias y foráneas, tipos y columnas autogeneradas, todo leído de `information_schema`.

![04_esquema.png](capturas/04_esquema.png)

### 5.6 · 05_conteo_exacto.png

Pestaña *Poblado*: se pidieron 5 registros por tabla y hay 5 en cada una. Cada cifra sale de un `SELECT COUNT(*)` contra el motor, no de lo que dijo el agente.

![05_conteo_exacto.png](capturas/05_conteo_exacto.png)

### 5.7 · 06_nosql.png

Pestaña *Modelado NoSQL*: la justificación que entregó cada agente, las claves de partición de Cassandra y el resumen del grafo de Neo4j.

![06_nosql.png](capturas/06_nosql.png)

### 5.8 · 07_postgresql.png

PostgreSQL: las tablas que creó el script corregido y sus filas reales.

![07_postgresql.png](capturas/07_postgresql.png)

### 5.9 · 08_mongodb.png

MongoDB: colecciones y un documento completo. Se ve la decisión de modelado — las mascotas quedaron embebidas dentro del dueño, y el historial de citas dentro de cada mascota.

![08_mongodb.png](capturas/08_mongodb.png)

### 5.10 · 09_cassandra.png

Cassandra: tablas CQL orientadas a consultas y datos desnormalizados. El nombre del dueño se repite junto a cada mascota, a propósito, porque en Cassandra no hay JOIN.

![09_cassandra.png](capturas/09_cassandra.png)

### 5.11 · 10_neo4j_grafo.png

Neo4j Browser: el grafo completo, con los nodos por etiqueta y las relaciones dirigidas que salieron de las llaves foráneas.

![10_neo4j_grafo.png](capturas/10_neo4j_grafo.png)

---

## 6. Pruebas automatizadas

```bash
python -m unittest discover -s pruebas -t . -v
```

- **`test_deterministas.py`** — capa que debe funcionar siempre, sin red ni API key: desnudado del SQL, detección ponderada, división de sentencias, orden topológico, validación del rango 1–50 y conformidad de los scripts de ejemplo.

- **`test_integracion.py`** — contra los motores reales: repetibilidad del segundo verificador, que la prueba no deja rastro, que sigue cazando el error semántico, y lectura del catálogo (PK, FK, columnas autogeneradas y únicas).
