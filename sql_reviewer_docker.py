#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Taller sobre Agentes - PARTE II (puente entre los dos agentes)
Politecnico Colombiano Jaime Isaza Cadavid

Version del revisor de la parte I que anade un SEGUNDO VERIFICADOR: ademas de
validar la sintaxis con sqlglot, ejecuta el DDL contra el motor real que corre
en Docker y deshace los cambios.

Por que importa: sqlglot valida SINTAXIS, no SEMANTICA. Un script puede parsear
perfecto y aun asi ser rechazado por el motor (tipo inexistente, FK que apunta a
una tabla que no existe, longitud invalida). Aqui el verificador del lazo del
agente deja de ser un parser y pasa a ser el propio motor de base de datos.

    sqlglot dice "esto esta bien escrito".
    PostgreSQL dice "esto se puede crear de verdad".

El ciclo es el mismo de la parte I, pero realimentado con el error del motor:

    ejecutar en el motor -> error real -> Gemini corrige -> volver a ejecutar

Como se deshacen los cambios:
  - PostgreSQL: el DDL es transaccional, basta con ROLLBACK.
  - MySQL: el DDL hace commit implicito, asi que se usa una base de datos
    temporal que se elimina al terminar.

Uso:
    python sql_reviewer_docker.py <archivo.sql> [postgres|mysql]

Genera <archivo>_corregido.sql, que es la entrada del segundo agente:
    python sql_to_nosql_agent.py <archivo>_corregido.sql postgres 8
"""

import sys
from pathlib import Path
from typing import Optional, Tuple

import mysql.connector
import psycopg2

from sql_reviewer import (
    Dialecto,
    corregir_con_ia,
    detectar_dialecto,
    formatear_sql,
    validar_sql,
)
from sql_to_nosql_agent import CONFIG_SQL, dividir_sentencias, ejecutar_drenando

BD_TEMPORAL_MYSQL = "validacion_tmp"
MAX_INTENTOS_MOTOR = 3


def verificar_en_postgres(sql: str) -> Tuple[bool, Optional[str]]:
    """Ejecuta el DDL dentro de una transaccion y la deshace con ROLLBACK."""
    try:
        conn = psycopg2.connect(**CONFIG_SQL["postgres"])
    except Exception as e:
        return False, f"No se pudo conectar a PostgreSQL en Docker: {e}"

    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.rollback()
        return True, None
    except Exception as e:
        conn.rollback()
        return False, str(e).strip()
    finally:
        conn.close()


def verificar_en_mysql(sql: str) -> Tuple[bool, Optional[str]]:
    """Ejecuta el DDL en una base temporal y la elimina (el DDL de MySQL no es transaccional)."""
    config = dict(CONFIG_SQL["mysql"])
    config.pop("database", None)
    try:
        conn = mysql.connector.connect(**config)
    except Exception as e:
        return False, f"No se pudo conectar a MySQL en Docker: {e}"

    cur = conn.cursor()
    try:
        ejecutar_drenando(cur, f"DROP DATABASE IF EXISTS {BD_TEMPORAL_MYSQL};")
        ejecutar_drenando(cur, f"CREATE DATABASE {BD_TEMPORAL_MYSQL};")
        ejecutar_drenando(cur, f"USE {BD_TEMPORAL_MYSQL};")
        for sentencia in dividir_sentencias(sql):
            ejecutar_drenando(cur, sentencia)
        conn.commit()
        return True, None
    except Exception as e:
        return False, str(e).strip()
    finally:
        try:
            ejecutar_drenando(cur, f"DROP DATABASE IF EXISTS {BD_TEMPORAL_MYSQL};")
            conn.commit()
        except Exception:
            pass
        cur.close()
        conn.close()


def verificar_en_motor(sql: str, dialecto: Dialecto) -> Tuple[bool, Optional[str]]:
    return verificar_en_postgres(sql) if dialecto == "postgres" else verificar_en_mysql(sql)


def revisar_contra_motor(ruta_entrada: str, dialecto_forzado: Optional[Dialecto] = None) -> None:
    archivo = Path(ruta_entrada)
    if not archivo.exists():
        print(f"Error: no se encontro el archivo '{ruta_entrada}'.")
        sys.exit(1)

    sql = archivo.read_text(encoding="utf-8")

    # --- Paso 1: el agente de la parte I (sqlglot + Gemini) -----------------
    dialecto = dialecto_forzado or detectar_dialecto(sql)[0]
    print(f"Archivo analizado : {archivo.name}")
    print(f"Dialecto          : {dialecto.upper()}")

    es_valido, error = validar_sql(sql, dialecto)
    if es_valido:
        print("Verificador 1     : sqlglot -> sintaxis valida.")
        sql = formatear_sql(sql, dialecto)
    else:
        print(f"Verificador 1     : sqlglot -> error de sintaxis: {error}")
        print("Accion            : corrigiendo con el agente...")
        sql, exito, error_final = corregir_con_ia(sql, dialecto, error)
        if not exito:
            print(f"No fue posible corregir la sintaxis: {error_final}")
            sys.exit(1)
        print("Verificador 1     : sqlglot -> corregido y validado.")

    # --- Paso 2: el motor real como segundo verificador ---------------------
    for intento in range(1, MAX_INTENTOS_MOTOR + 1):
        ok, error_motor = verificar_en_motor(sql, dialecto)
        if ok:
            print(f"Verificador 2     : {dialecto.upper()} real -> el esquema se crea sin errores.")
            break

        print(f"Verificador 2     : {dialecto.upper()} real -> RECHAZADO: {error_motor}")
        if intento == MAX_INTENTOS_MOTOR:
            print("Se agotaron los intentos contra el motor real.")
            sys.exit(1)

        print(f"Accion            : realimentando el error del motor al agente "
              f"(intento {intento}/{MAX_INTENTOS_MOTOR - 1})...")
        sql, exito, error_final = corregir_con_ia(sql, dialecto, error_motor)
        if not exito:
            print(f"El agente no logro corregirlo: {error_final}")
            sys.exit(1)

    destino = archivo.with_name(f"{archivo.stem}_corregido.sql")
    destino.write_text(sql, encoding="utf-8")
    print(f"Archivo guardado  : {destino}")
    print()
    print("Siguiente paso:")
    print(f"    python sql_to_nosql_agent.py {destino} {dialecto} 8")


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    if len(sys.argv) < 2:
        print("Uso: python sql_reviewer_docker.py <archivo.sql> [postgres|mysql]")
        sys.exit(1)

    forzado: Optional[Dialecto] = None
    if len(sys.argv) >= 3 and sys.argv[2].lower() in ("postgres", "mysql"):
        forzado = sys.argv[2].lower()  # type: ignore[assignment]

    revisar_contra_motor(sys.argv[1], forzado)
