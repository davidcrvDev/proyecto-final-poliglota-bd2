#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Generador del informe técnico de evidencias.

Consulta los cinco motores y vuelca en `docs/informe_tecnico.md` lo que cada uno
responde DE VERDAD tras una corrida del pipeline. No es una plantilla: cada cifra
de ese documento sale de una consulta, igual que la verificación final del
pipeline.

Las capturas de pantalla hay que tomarlas a mano (la guía las exige); este script
deja preparado todo lo demás, incluyendo los comandos exactos para reproducir
cada evidencia.

Uso:
    python evidencias.py
"""

import sys
from datetime import datetime
from pathlib import Path

from db.conexiones import (
    CASSANDRA_KEYSPACE, MONGO_DB_NAME, NEO4J_BROWSER,
    conectar_cassandra, conectar_mongo, conectar_neo4j, conectar_sql,
)
from db.sqltools import citar

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "docs" / "informe_tecnico.md"


def _tabla_md(cabeceras, filas) -> str:
    if not filas:
        return "_Sin datos._\n"
    cab = "| " + " | ".join(cabeceras) + " |"
    sep = "|" + "|".join("---" for _ in cabeceras) + "|"
    cuerpo = "\n".join("| " + " | ".join(str(c) for c in f) + " |" for f in filas)
    return f"{cab}\n{sep}\n{cuerpo}\n"


def evidencia_sql(dialecto: str):
    try:
        conn = conectar_sql(dialecto)
    except Exception as e:
        return None, f"No se pudo conectar: {e}"

    filas = []
    try:
        cur = conn.cursor()
        if dialecto == "postgres":
            cur.execute("""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                ORDER BY table_name;
            """)
        else:
            cur.execute("""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'
                ORDER BY table_name;
            """)
        tablas = [t[0] for t in cur.fetchall()]
        for tabla in tablas:
            cur.execute(f"SELECT COUNT(*) FROM {citar(tabla, dialecto)};")
            filas.append((tabla, cur.fetchone()[0]))
        cur.close()
    except Exception as e:
        return None, str(e)
    finally:
        conn.close()
    return filas, None


def evidencia_mongo():
    try:
        cliente = conectar_mongo()
    except Exception as e:
        return None, str(e)
    try:
        db = cliente[MONGO_DB_NAME]
        filas = [(n, db[n].count_documents({})) for n in sorted(db.list_collection_names())]
        return filas, None
    except Exception as e:
        return None, str(e)
    finally:
        cliente.close()


def evidencia_cassandra():
    try:
        cluster, session = conectar_cassandra()
    except Exception as e:
        return None, str(e)
    try:
        nombres = sorted(
            f.table_name for f in session.execute(
                "SELECT table_name FROM system_schema.tables WHERE keyspace_name = %s;",
                (CASSANDRA_KEYSPACE,),
            )
        )
        filas = []
        for n in nombres:
            total = session.execute(f"SELECT COUNT(*) FROM {CASSANDRA_KEYSPACE}.{n};").one()[0]
            claves = session.execute(
                "SELECT column_name, kind FROM system_schema.columns "
                "WHERE keyspace_name = %s AND table_name = %s;",
                (CASSANDRA_KEYSPACE, n),
            )
            part = [c.column_name for c in claves if c.kind == "partition_key"]
            claves = session.execute(
                "SELECT column_name, kind FROM system_schema.columns "
                "WHERE keyspace_name = %s AND table_name = %s;",
                (CASSANDRA_KEYSPACE, n),
            )
            clus = [c.column_name for c in claves if c.kind == "clustering"]
            filas.append((n, total, ", ".join(part) or "—", ", ".join(clus) or "—"))
        return filas, None
    except Exception as e:
        return None, str(e)
    finally:
        cluster.shutdown()


def evidencia_neo4j():
    try:
        driver = conectar_neo4j()
    except Exception as e:
        return None, None, str(e)
    try:
        with driver.session() as ses:
            nodos = [
                (":" + ":".join(r["labels"]), r["total"])
                for r in ses.run(
                    "MATCH (n) RETURN labels(n) AS labels, count(*) AS total "
                    "ORDER BY total DESC;"
                )
            ]
            rels = [
                (r["tipo"], r["total"])
                for r in ses.run(
                    "MATCH ()-[r]->() RETURN type(r) AS tipo, count(*) AS total "
                    "ORDER BY total DESC;"
                )
            ]
        return nodos, rels, None
    except Exception as e:
        return None, None, str(e)
    finally:
        driver.close()


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    ahora = datetime.now().strftime("%Y-%m-%d %H:%M")
    p = []
    p.append("# Informe técnico de evidencias\n")
    p.append("**Proyecto Final — Persistencia Políglota con Agentes de IA**  ")
    p.append("Bases de Datos II · Politécnico Colombiano Jaime Isaza Cadavid  ")
    p.append("Docente: Manolo Pájaro Borrás\n")
    p.append(f"_Documento generado automáticamente el {ahora} consultando los cinco "
             f"motores con `python evidencias.py`._\n")
    p.append("> Cada cifra de este informe sale de una consulta real al motor, no de lo que "
             "el agente dijo que hizo. Es el mismo principio que aplica la verificación final "
             "del pipeline.\n")
    p.append("---\n")

    # --- SQL ---
    p.append("## 1. Motores SQL de origen\n")
    for nombre, dialecto, puerto, comando in (
        ("PostgreSQL", "postgres", 5433,
         'docker exec -it bd2_postgres psql -U admin -d sandbox -c "\\dt"'),
        ("MySQL", "mysql", 3307,
         'docker exec -it bd2_mysql mysql -uroot -psecret sandbox -e "SHOW TABLES;"'),
    ):
        filas, error = evidencia_sql(dialecto)
        p.append(f"### {nombre} — `localhost:{puerto}`, base `sandbox`\n")
        if error:
            p.append(f"_{error}_\n")
        else:
            p.append(_tabla_md(["Tabla", "Filas"], filas))
            p.append(f"Reproducir:\n\n```bash\n{comando}\n```\n")
        p.append("")

    # --- MongoDB ---
    p.append("## 2. MongoDB — modelo documental\n")
    filas, error = evidencia_mongo()
    if error:
        p.append(f"_{error}_\n")
    else:
        p.append(f"Base `{MONGO_DB_NAME}`:\n")
        p.append(_tabla_md(["Colección", "Documentos"], filas))
        p.append("Reproducir:\n\n```bash\n"
                 f"docker exec -it bd2_mongo mongosh {MONGO_DB_NAME} "
                 "--eval \"db.getCollectionNames()\"\n```\n")
        p.append("Verificación visual: **MongoDB Compass** → `mongodb://localhost:27017`\n")

    # --- Cassandra ---
    p.append("## 3. Apache Cassandra — modelo columnar\n")
    filas, error = evidencia_cassandra()
    if error:
        p.append(f"_{error}_\n")
    else:
        p.append(f"Keyspace `{CASSANDRA_KEYSPACE}`:\n")
        p.append(_tabla_md(["Tabla CQL", "Filas", "Partition key", "Clustering key"], filas))
        p.append("Las claves que aparecen arriba se leen de `system_schema.columns`, es decir "
                 "son las que Cassandra realmente creó.\n")
        p.append("Reproducir:\n\n```bash\n"
                 f"docker exec -it bd2_cassandra cqlsh -e "
                 f'"DESCRIBE KEYSPACE {CASSANDRA_KEYSPACE};"\n```\n')

    # --- Neo4j ---
    p.append("## 4. Neo4j — modelo de grafos\n")
    nodos, rels, error = evidencia_neo4j()
    if error:
        p.append(f"_{error}_\n")
    else:
        p.append("**Nodos por etiqueta:**\n")
        p.append(_tabla_md(["Etiqueta", "Nodos"], nodos))
        p.append("**Relaciones por tipo:**\n")
        p.append(_tabla_md(["Tipo de relación", "Cantidad"], rels))
        p.append(f"Verificación visual: **Neo4j Browser** → {NEO4J_BROWSER} "
                 "(`neo4j` / `proyectobd2`)\n")
        p.append("```cypher\nMATCH (n)-[r]->(m) RETURN n, r, m\n```\n")

    # --- Capturas ---
    p.append("---\n")
    p.append("## 5. Capturas de pantalla\n")

    capturas = [
        ("11_compose_ps.png", "Los seis servicios del `docker-compose` en estado `healthy`."),
        ("01_interfaz_ejecutando.png",
         "La interfaz con el script cargado y el flujo corriendo. La consola de eventos avanza "
         "en vivo sin bloquear la página, porque el pipeline se ejecuta en un hilo aparte."),
        ("02_deteccion.png",
         "Pestaña *Detección*: el puntaje con el que se decidió el motor y cada patrón con su "
         "peso. Nótese que el script no parsea en ningún dialecto —está roto— y aun así se "
         "clasifica bien, solo con los patrones léxicos."),
        ("03_sql_corregido.png",
         "Pestaña *SQL*: el script original frente al que devolvió el agente tras pasar los dos "
         "verificadores, con su enlace de descarga."),
        ("04_esquema.png",
         "Pestaña *Esquema*: tablas, llaves primarias y foráneas, tipos y columnas "
         "autogeneradas, todo leído de `information_schema`."),
        ("05_conteo_exacto.png",
         "Pestaña *Poblado*: se pidieron 5 registros por tabla y hay 5 en cada una. Cada cifra "
         "sale de un `SELECT COUNT(*)` contra el motor, no de lo que dijo el agente."),
        ("06_nosql.png",
         "Pestaña *Modelado NoSQL*: la justificación que entregó cada agente, las claves de "
         "partición de Cassandra y el resumen del grafo de Neo4j."),
        ("07_postgresql.png",
         "PostgreSQL: las tablas que creó el script corregido y sus filas reales."),
        ("08_mongodb.png",
         "MongoDB: colecciones y un documento completo. Se ve la decisión de modelado — las "
         "mascotas quedaron embebidas dentro del dueño, y el historial de citas dentro de cada "
         "mascota."),
        ("09_cassandra.png",
         "Cassandra: tablas CQL orientadas a consultas y datos desnormalizados. El nombre del "
         "dueño se repite junto a cada mascota, a propósito, porque en Cassandra no hay JOIN."),
        ("10_neo4j_grafo.png",
         "Neo4j Browser: el grafo completo, con los nodos por etiqueta y las relaciones "
         "dirigidas que salieron de las llaves foráneas."),
    ]

    existentes = [(a, d) for a, d in capturas if (SALIDA.parent / "capturas" / a).exists()]
    faltantes = [a for a, _ in capturas if not (SALIDA.parent / "capturas" / a).exists()]

    p.append(f"Las {len(existentes)} capturas se generan automáticamente con "
             f"`python capturas.py` (las de navegador) y `.\\capturas_terminal.ps1` "
             f"(las de consola).\n")
    if faltantes:
        p.append(f"> Faltan por generar: {', '.join(faltantes)}\n")

    for i, (archivo, descripcion) in enumerate(existentes, 1):
        p.append(f"### 5.{i} · {archivo}\n")
        p.append(f"{descripcion}\n")
        p.append(f"![{archivo}](capturas/{archivo})\n")

    p.append("---\n")
    p.append("## 6. Pruebas automatizadas\n")
    p.append("```bash\npython -m unittest discover -s pruebas -t . -v\n```\n")
    p.append("- **`test_deterministas.py`** — capa que debe funcionar siempre, sin red ni API "
             "key: desnudado del SQL, detección ponderada, división de sentencias, orden "
             "topológico, validación del rango 1–50 y conformidad de los scripts de ejemplo.\n")
    p.append("- **`test_integracion.py`** — contra los motores reales: repetibilidad del "
             "segundo verificador, que la prueba no deja rastro, que sigue cazando el error "
             "semántico, y lectura del catálogo (PK, FK, columnas autogeneradas y únicas).\n")

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text("\n".join(p), encoding="utf-8")
    print(f"Informe generado: {SALIDA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
