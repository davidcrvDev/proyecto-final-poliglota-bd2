#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 2 - AGENTE 4: migracion columnar a Apache Cassandra.

En Cassandra no se modela por entidades, se modela por CONSULTAS. No hay JOIN
ni llaves foraneas: los datos se desnormalizan a proposito y se repiten en
tantas tablas como consultas distintas haya que responder.

El agente debe entregar, ademas del CQL, la justificacion de que eligio como
PARTITION KEY y como CLUSTERING KEY, porque eso es justo lo que la rubrica
califica ("diseno CQL valido en Cassandra (claves de particion)").
"""

import json
from typing import Any, Dict, List

from agentes.dialogo import generar_json
from db.conexiones import CASSANDRA_KEYSPACE, conectar_cassandra


def _prompt(esquema: Dict[str, Any], datos: Dict[str, List[Dict[str, Any]]]) -> str:
    return f"""Eres un arquitecto experto en Apache Cassandra (CQL 3).
A partir del esquema relacional y sus datos REALES, disena un modelo desnormalizado
ORIENTADO A CONSULTAS dentro del keyspace '{CASSANDRA_KEYSPACE}'.

REGLAS ESTRICTAS DE CQL:
1. NO uses JOIN ni FOREIGN KEY: Cassandra no los soporta.
2. Tipos validos unicamente: text, int, bigint, float, double, decimal, boolean, timestamp, uuid, date.
3. Toda tabla debe declarar PRIMARY KEY con su partition key y, si aplica, sus clustering columns.
4. Desnormaliza: repite los datos del "padre" dentro de la tabla hija en vez de referenciarlos.
5. Cada sentencia debe usar el prefijo '{CASSANDRA_KEYSPACE}.nombre_tabla'. NO incluyas CREATE KEYSPACE ni USE.
6. Primero todas las CREATE TABLE IF NOT EXISTS, despues todas las INSERT con los datos reales.
7. Las fechas en formato ISO entre comillas simples. No uses funciones que no existan en CQL.

Devuelve UNICAMENTE un JSON valido con esta estructura EXACTA:
{{
  "justificacion": "parrafo breve explicando la estrategia query-driven",
  "tablas": [
    {{"nombre": "...", "partition_key": ["..."], "clustering_key": ["..."], "consulta_que_responde": "...", "motivo": "una frase"}}
  ],
  "sentencias": ["CREATE TABLE IF NOT EXISTS ...", "INSERT INTO ...", "..."]
}}

Esquema y relaciones verificadas:
{json.dumps({k: v for k, v in esquema.items() if k != 'orden_insercion'}, indent=2, ensure_ascii=False, default=str)}

Registros reales:
{json.dumps(datos, indent=2, ensure_ascii=False, default=str)}
"""


def migrar(
    esquema: Dict[str, Any],
    datos: Dict[str, List[Dict[str, Any]]],
    emitir=None,
) -> Dict[str, Any]:
    """Crea el keyspace, las tablas CQL y carga los registros."""
    def _log(mensaje: str, nivel: str = "info") -> None:
        if emitir:
            emitir(mensaje, nivel)

    diseno = generar_json(
        _prompt(esquema, datos), emitir=emitir, claves_requeridas=["sentencias"]
    )

    sentencias: List[str] = diseno.get("sentencias", []) or []
    justificacion = diseno.get("justificacion", "")
    tablas_disenadas = diseno.get("tablas", []) or []

    cluster, session = conectar_cassandra()
    creadas = insertadas = fallidas = 0
    errores: List[str] = []

    try:
        session.execute(f"""
            CREATE KEYSPACE IF NOT EXISTS {CASSANDRA_KEYSPACE}
            WITH replication = {{'class': 'SimpleStrategy', 'replication_factor': 1}};
        """)

        # Sandbox repetible: se borran las tablas de una corrida anterior.
        previas = session.execute(
            "SELECT table_name FROM system_schema.tables WHERE keyspace_name = %s;",
            (CASSANDRA_KEYSPACE,),
        )
        for fila in previas:
            session.execute(f"DROP TABLE IF EXISTS {CASSANDRA_KEYSPACE}.{fila.table_name};")

        for stmt in sentencias:
            stmt = stmt.strip().rstrip(";")
            if not stmt:
                continue
            try:
                session.execute(stmt)
            except Exception as e:
                fallidas += 1
                errores.append(f"{stmt[:70]}... -> {str(e)[:160]}")
                continue
            if stmt.upper().startswith("CREATE TABLE"):
                creadas += 1
            elif stmt.upper().startswith("INSERT"):
                insertadas += 1

        # Conteo real, consultando a Cassandra.
        resumen: List[Dict[str, Any]] = []
        filas = session.execute(
            "SELECT table_name FROM system_schema.tables WHERE keyspace_name = %s;",
            (CASSANDRA_KEYSPACE,),
        )
        for nombre in sorted(f.table_name for f in filas):
            total = session.execute(
                f"SELECT COUNT(*) FROM {CASSANDRA_KEYSPACE}.{nombre};"
            ).one()[0]
            resumen.append({"tabla": nombre, "filas": int(total)})
            _log(f"  Cassandra · tabla '{nombre}': {total} filas", "ok")
    finally:
        cluster.shutdown()

    if fallidas:
        _log(f"  Cassandra: {fallidas} sentencias rechazadas por el motor.", "warn")

    for t in tablas_disenadas:
        _log(
            f"  Clave de '{t.get('nombre')}': particion={t.get('partition_key')} "
            f"clustering={t.get('clustering_key')}",
            "info",
        )

    return {
        "motor": "Cassandra",
        "keyspace": CASSANDRA_KEYSPACE,
        "tablas": resumen,
        "tablas_creadas": creadas,
        "inserts_ejecutados": insertadas,
        "sentencias_rechazadas": fallidas,
        "errores": errores[:5],
        "justificacion": justificacion,
        "diseno": tablas_disenadas,
        "total_filas": sum(r["filas"] for r in resumen),
    }
