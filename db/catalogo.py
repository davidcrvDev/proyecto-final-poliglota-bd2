#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 3 - Lectura del catalogo del motor (information_schema).

El principio de todo el proyecto: el esquema NO se adivina leyendo el texto del
script. Se le pregunta al motor. Lo que entra aqui es una conexion; lo que sale
son hechos verificados.
"""

from typing import Any, Dict, List

from db.conexiones import CONFIG_SQL, conectar_sql
from db.sqltools import citar, serializar_valor

Dialecto = str


# ---------------------------------------------------------------------------
# Consultas al catalogo
# ---------------------------------------------------------------------------
SQL_PG_COLUMNAS = """
    SELECT table_name, column_name, data_type, is_nullable,
           is_identity, column_default, character_maximum_length
    FROM information_schema.columns
    WHERE table_schema = 'public'
    ORDER BY table_name, ordinal_position;
"""

SQL_PG_PK = """
    SELECT tc.table_name, kcu.column_name
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu
      ON kcu.constraint_name = tc.constraint_name
     AND kcu.constraint_schema = tc.constraint_schema
    WHERE tc.constraint_type = 'PRIMARY KEY'
      AND tc.table_schema = 'public'
    ORDER BY tc.table_name, kcu.ordinal_position;
"""

SQL_PG_UNICOS = """
    SELECT tc.table_name, kcu.column_name
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu
      ON kcu.constraint_name = tc.constraint_name
     AND kcu.constraint_schema = tc.constraint_schema
    WHERE tc.constraint_type = 'UNIQUE'
      AND tc.table_schema = 'public'
    ORDER BY tc.table_name, kcu.ordinal_position;
"""

# Se pasa por referential_constraints y se empareja por ordinal_position para
# que las FK compuestas no produzcan un producto cartesiano, que es el error
# clasico al unir key_column_usage con constraint_column_usage a secas.
SQL_PG_FK = """
    SELECT
        tc.table_name   AS tabla_hija,
        kcu.column_name AS columna_fk,
        ccu.table_name  AS tabla_padre,
        ccu.column_name AS columna_pk
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu
      ON kcu.constraint_name = tc.constraint_name
     AND kcu.constraint_schema = tc.constraint_schema
    JOIN information_schema.referential_constraints rc
      ON rc.constraint_name = tc.constraint_name
     AND rc.constraint_schema = tc.constraint_schema
    JOIN information_schema.key_column_usage ccu
      ON ccu.constraint_name = rc.unique_constraint_name
     AND ccu.constraint_schema = rc.unique_constraint_schema
     AND ccu.ordinal_position = kcu.ordinal_position
    WHERE tc.constraint_type = 'FOREIGN KEY'
      AND tc.table_schema = 'public'
    ORDER BY tc.table_name, kcu.ordinal_position;
"""

SQL_MY_COLUMNAS = """
    SELECT table_name, column_name, data_type, is_nullable, extra,
           character_maximum_length
    FROM information_schema.columns
    WHERE table_schema = %s
    ORDER BY table_name, ordinal_position;
"""

SQL_MY_PK = """
    SELECT table_name, column_name
    FROM information_schema.key_column_usage
    WHERE table_schema = %s AND constraint_name = 'PRIMARY'
    ORDER BY table_name, ordinal_position;
"""

SQL_MY_UNICOS = """
    SELECT table_name, column_name
    FROM information_schema.statistics
    WHERE table_schema = %s AND non_unique = 0 AND index_name <> 'PRIMARY'
    ORDER BY table_name, seq_in_index;
"""

SQL_MY_FK = """
    SELECT table_name AS tabla_hija,
           column_name AS columna_fk,
           referenced_table_name AS tabla_padre,
           referenced_column_name AS columna_pk
    FROM information_schema.key_column_usage
    WHERE table_schema = %s AND referenced_table_name IS NOT NULL
    ORDER BY table_name, ordinal_position;
"""


def inspeccionar_esquema(dialecto: Dialecto) -> Dict[str, Any]:
    """
    Lee del catalogo del motor: tablas, columnas, tipos, nullabilidad, columnas
    autogeneradas, llaves primarias, restricciones UNIQUE y llaves foraneas.

    Devuelve un diccionario que viaja intacto hasta los agentes NoSQL y hasta
    el visor de auditoria de la interfaz.
    """
    conn = conectar_sql(dialecto)
    esquema: Dict[str, Any] = {
        "tablas": {},        # nombre -> [ {columna, tipo, nullable, autogenerada} ]
        "pk": {},            # tabla -> [columnas]
        "unicos": {},        # tabla -> [columnas]
        "relaciones": [],    # [ {tabla_hija, columna_fk, tabla_padre, columna_pk} ]
    }

    try:
        cur = conn.cursor()

        if dialecto == "postgres":
            cur.execute(SQL_PG_COLUMNAS)
            for tabla, col, tipo, nullable, identidad, por_defecto, largo in cur.fetchall():
                autogenerada = identidad == "YES" or (por_defecto or "").startswith("nextval")
                esquema["tablas"].setdefault(tabla, []).append({
                    "columna": col,
                    "tipo": f"{tipo}({largo})" if largo else tipo,
                    "nullable": nullable,
                    "autogenerada": autogenerada,
                })

            cur.execute(SQL_PG_PK)
            for tabla, col in cur.fetchall():
                esquema["pk"].setdefault(tabla, []).append(col)

            cur.execute(SQL_PG_UNICOS)
            for tabla, col in cur.fetchall():
                esquema["unicos"].setdefault(tabla, []).append(col)

            cur.execute(SQL_PG_FK)
        else:
            db = CONFIG_SQL["mysql"]["database"]

            cur.execute(SQL_MY_COLUMNAS, (db,))
            for tabla, col, tipo, nullable, extra, largo in cur.fetchall():
                autogenerada = "auto_increment" in (extra or "").lower()
                esquema["tablas"].setdefault(tabla, []).append({
                    "columna": col,
                    "tipo": f"{tipo}({largo})" if largo else tipo,
                    "nullable": nullable,
                    "autogenerada": autogenerada,
                })

            cur.execute(SQL_MY_PK, (db,))
            for tabla, col in cur.fetchall():
                esquema["pk"].setdefault(tabla, []).append(col)

            cur.execute(SQL_MY_UNICOS, (db,))
            for tabla, col in cur.fetchall():
                esquema["unicos"].setdefault(tabla, []).append(col)

            cur.execute(SQL_MY_FK, (db,))

        vistas = set()
        for hija, col_fk, padre, col_pk in cur.fetchall():
            clave = (hija, col_fk, padre, col_pk)
            if clave in vistas:
                continue
            vistas.add(clave)
            esquema["relaciones"].append({
                "tabla_hija": hija,
                "columna_fk": col_fk,
                "tabla_padre": padre,
                "columna_pk": col_pk,
            })
        cur.close()
    finally:
        conn.close()

    esquema["orden_insercion"] = orden_topologico(esquema)
    return esquema


# ---------------------------------------------------------------------------
# Orden topologico: tablas padre antes que tablas hija
# ---------------------------------------------------------------------------
def orden_topologico(esquema: Dict[str, Any]) -> List[str]:
    """
    Calcula el orden de insercion con el algoritmo de Kahn.

    Por que esta en codigo y no en el prompt: la guia exige "respetando el orden
    topologico (tablas padre antes que tablas hijo)". Pedirselo al modelo en el
    prompt funciona casi siempre, pero "casi siempre" no es un criterio de
    correccion. Calculado aqui es deterministico y verificable.

    Las autorreferencias (una tabla con FK hacia si misma, por ejemplo
    empleado.jefe_id -> empleado.id) se ignoran como arista: no impiden
    insertar la tabla, solo obligan a que la FK sea nullable.

    Si hay un ciclo real entre tablas distintas, se devuelven primero las
    ordenables y despues las del ciclo, para no perder ninguna.
    """
    tablas = list(esquema["tablas"].keys())
    grado: Dict[str, int] = {t: 0 for t in tablas}
    hijas_de: Dict[str, List[str]] = {t: [] for t in tablas}

    aristas = set()
    for rel in esquema["relaciones"]:
        padre, hija = rel["tabla_padre"], rel["tabla_hija"]
        if padre == hija:                       # autorreferencia
            continue
        if padre not in grado or hija not in grado:
            continue
        if (padre, hija) in aristas:            # FK compuesta: una sola arista
            continue
        aristas.add((padre, hija))
        hijas_de[padre].append(hija)
        grado[hija] += 1

    pendientes = sorted([t for t in tablas if grado[t] == 0])
    orden: List[str] = []

    while pendientes:
        actual = pendientes.pop(0)
        orden.append(actual)
        for hija in sorted(hijas_de[actual]):
            grado[hija] -= 1
            if grado[hija] == 0:
                pendientes.append(hija)
        pendientes.sort()

    # Ciclo: lo que quedo sin ordenar se anexa al final para no perderlo.
    faltantes = [t for t in tablas if t not in orden]
    return orden + sorted(faltantes)


# ---------------------------------------------------------------------------
# Conteos y extraccion de datos
# ---------------------------------------------------------------------------
def contar_filas(dialecto: Dialecto, tablas: List[str]) -> Dict[str, int]:
    """Cuenta las filas reales de cada tabla. Es la prueba del conteo exacto."""
    conn = conectar_sql(dialecto)
    conteo: Dict[str, int] = {}
    try:
        cur = conn.cursor()
        for tabla in tablas:
            cur.execute(f"SELECT COUNT(*) FROM {citar(tabla, dialecto)};")
            conteo[tabla] = int(cur.fetchone()[0])
        cur.close()
    finally:
        conn.close()
    return conteo


def extraer_datos_reales(
    esquema: Dict[str, Any], dialecto: Dialecto
) -> Dict[str, List[Dict[str, Any]]]:
    """Lee todos los registros insertados en el motor SQL para enviarlos a NoSQL."""
    conn = conectar_sql(dialecto)
    datos: Dict[str, List[Dict[str, Any]]] = {}
    try:
        cur = conn.cursor()
        for tabla in esquema["tablas"]:
            cur.execute(f"SELECT * FROM {citar(tabla, dialecto)};")
            columnas = [desc[0] for desc in cur.description]
            datos[tabla] = [
                {col: serializar_valor(val) for col, val in zip(columnas, fila)}
                for fila in cur.fetchall()
            ]
        cur.close()
    finally:
        conn.close()
    return datos
