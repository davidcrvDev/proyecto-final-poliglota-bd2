#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 3 - Conexiones a los cinco motores.

Toda la configuracion sale de variables de entorno (archivo .env). Esto cumple
dos cosas a la vez:

  1. El requisito de seguridad de la guia: nada de credenciales en el codigo.
  2. Que el mismo codigo funcione DENTRO del contenedor y FUERA de el.

     - Fuera (desarrollo):  los motores se alcanzan en 127.0.0.1 por los puertos
                            publicados al host (5433, 3307, 27017, 9042, 7687).
     - Dentro del compose:  se alcanzan por el NOMBRE DEL SERVICIO y su puerto
                            interno (postgres_validador:5432, mysql_validador:3306...).

     docker-compose.yml inyecta los valores de la segunda columna. Los valores
     por defecto de este archivo son los de la primera.
"""

import os
from typing import Any, Dict, List

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from db.sqltools import dividir_sentencias, ejecutar_drenando

Dialecto = str  # "postgres" | "mysql"


def _env(clave: str, por_defecto: str) -> str:
    valor = os.getenv(clave)
    return valor if valor not in (None, "") else por_defecto


# ---------------------------------------------------------------------------
# Configuracion de los motores
# ---------------------------------------------------------------------------
CONFIG_SQL: Dict[str, Dict[str, Any]] = {
    "postgres": {
        "host": _env("PG_HOST", "127.0.0.1"),
        "port": int(_env("PG_PORT", "5433")),
        "user": _env("PG_USER", "admin"),
        "password": _env("PG_PASSWORD", "secret"),
        "dbname": _env("PG_DB", "sandbox"),
    },
    "mysql": {
        "host": _env("MYSQL_HOST", "127.0.0.1"),
        "port": int(_env("MYSQL_PORT", "3307")),
        "user": _env("MYSQL_USER", "root"),
        "password": _env("MYSQL_PASSWORD", "secret"),
        "database": _env("MYSQL_DB", "sandbox"),
    },
}

MONGO_URI = _env("MONGO_URI", "mongodb://127.0.0.1:27017/")
MONGO_DB_NAME = _env("MONGO_DB", "migracion_sandbox")

CASSANDRA_HOSTS: List[str] = [h.strip() for h in _env("CASSANDRA_HOSTS", "127.0.0.1").split(",")]
CASSANDRA_PORT = int(_env("CASSANDRA_PORT", "9042"))
CASSANDRA_KEYSPACE = _env("CASSANDRA_KEYSPACE", "migracion_sandbox")

NEO4J_URI = _env("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = _env("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = _env("NEO4J_PASSWORD", "proyectobd2")
NEO4J_BROWSER = _env("NEO4J_BROWSER", "http://localhost:7474")

BD_TEMPORAL_MYSQL = "validacion_tmp"


# ---------------------------------------------------------------------------
# Conexiones
# ---------------------------------------------------------------------------
def conectar_sql(dialecto: Dialecto):
    """Abre una conexion al motor SQL indicado."""
    if dialecto == "postgres":
        import psycopg2

        return psycopg2.connect(**CONFIG_SQL["postgres"])

    import mysql.connector

    return mysql.connector.connect(**CONFIG_SQL["mysql"])


def conectar_mongo():
    from pymongo import MongoClient

    return MongoClient(MONGO_URI, serverSelectionTimeoutMS=15000)


def conectar_cassandra():
    """Devuelve (cluster, session). El llamador debe cerrar el cluster."""
    from cassandra.cluster import Cluster

    cluster = Cluster(CASSANDRA_HOSTS, port=CASSANDRA_PORT)
    return cluster, cluster.connect()


def conectar_neo4j():
    from neo4j import GraphDatabase

    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


# ---------------------------------------------------------------------------
# Operaciones de esquema sobre el sandbox
# ---------------------------------------------------------------------------
def limpiar_esquema(dialecto: Dialecto) -> None:
    """
    Deja la base de datos sandbox vacia para que el pipeline sea repetible.

    Solo se aplica sobre la base 'sandbox' de los contenedores desechables que
    crea docker-compose.yml. Sin esto, la segunda ejecucion falla con
    'relation already exists'.
    """
    conn = conectar_sql(dialecto)
    try:
        if dialecto == "postgres":
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS public CASCADE;")
                cur.execute("CREATE SCHEMA public;")
        else:
            cur = conn.cursor()
            ejecutar_drenando(cur, "SET FOREIGN_KEY_CHECKS = 0;")
            cur.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = %s;",
                (CONFIG_SQL["mysql"]["database"],),
            )
            for (tabla,) in cur.fetchall():
                ejecutar_drenando(cur, f"DROP TABLE IF EXISTS `{tabla}`;")
            ejecutar_drenando(cur, "SET FOREIGN_KEY_CHECKS = 1;")
            conn.commit()
            cur.close()
    finally:
        conn.close()


def ejecutar_esquema_sql(sql: str, dialecto: Dialecto) -> None:
    """Despliega el DDL ya corregido en el motor real."""
    conn = conectar_sql(dialecto)
    try:
        if dialecto == "postgres":
            conn.autocommit = True
            with conn.cursor() as cur:
                for sentencia in dividir_sentencias(sql):
                    cur.execute(sentencia)
        else:
            cur = conn.cursor()
            for sentencia in dividir_sentencias(sql):
                ejecutar_drenando(cur, sentencia)
            conn.commit()
            cur.close()
    finally:
        conn.close()


def estado_motores() -> Dict[str, Dict[str, Any]]:
    """
    Comprueba si los cinco motores responden. Lo usa la interfaz para mostrar
    el semaforo de infraestructura antes de dejar lanzar el flujo.
    """
    estado: Dict[str, Dict[str, Any]] = {}

    for nombre, dialecto in (("PostgreSQL", "postgres"), ("MySQL", "mysql")):
        try:
            conn = conectar_sql(dialecto)
            conn.close()
            estado[nombre] = {"ok": True, "detalle": "conectado"}
        except Exception as e:
            estado[nombre] = {"ok": False, "detalle": str(e)[:160]}

    try:
        cliente = conectar_mongo()
        cliente.admin.command("ping")
        cliente.close()
        estado["MongoDB"] = {"ok": True, "detalle": "conectado"}
    except Exception as e:
        estado["MongoDB"] = {"ok": False, "detalle": str(e)[:160]}

    try:
        cluster, session = conectar_cassandra()
        session.execute("SELECT release_version FROM system.local;")
        cluster.shutdown()
        estado["Cassandra"] = {"ok": True, "detalle": "conectado"}
    except Exception as e:
        estado["Cassandra"] = {"ok": False, "detalle": str(e)[:160]}

    try:
        driver = conectar_neo4j()
        driver.verify_connectivity()
        driver.close()
        estado["Neo4j"] = {"ok": True, "detalle": "conectado"}
    except Exception as e:
        estado["Neo4j"] = {"ok": False, "detalle": str(e)[:160]}

    return estado
