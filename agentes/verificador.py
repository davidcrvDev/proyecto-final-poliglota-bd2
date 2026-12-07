#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 2 - EL SEGUNDO VERIFICADOR: el motor real.

sqlglot valida SINTAXIS, no SEMANTICA. Un script puede parsear perfecto y aun
asi ser rechazado por el motor: un tipo que no existe, una FK que apunta a una
tabla inexistente, una longitud invalida. Solo el motor sabe eso.

    sqlglot dice      "esto esta bien escrito".
    PostgreSQL dice   "esto se puede crear de verdad".

Aqui el verificador del lazo del agente deja de ser un parser y pasa a ser la
propia base de datos:

    ejecutar en el motor -> error real -> el agente corrige -> volver a ejecutar

Como se deshacen los cambios de la prueba, sin dejar basura:
  - PostgreSQL: el DDL es transaccional, basta con ROLLBACK.
  - MySQL: el DDL hace commit implicito, asi que se usa una base de datos
    temporal que se elimina al terminar.
"""

from typing import Optional, Tuple

from agentes.revisor import corregir_con_ia
from db.conexiones import BD_TEMPORAL_MYSQL, CONFIG_SQL, conectar_sql
from db.sqltools import dividir_sentencias, ejecutar_drenando

Dialecto = str

MAX_INTENTOS_MOTOR = 3


ESQUEMA_TEMPORAL_PG = "verificacion_tmp"


def verificar_en_postgres(sql: str) -> Tuple[bool, Optional[str]]:
    """
    Ejecuta el DDL dentro de una transaccion y la deshace con ROLLBACK.

    Nada de lo que se cree aqui sobrevive: es una prueba en seco contra el
    motor de verdad.

    La prueba corre dentro de un ESQUEMA TEMPORAL propio, no sobre 'public'.
    Hace falta porque si no, en la segunda corrida del mismo script el motor
    responderia 'relation "x" already exists' por las tablas que dejo la
    corrida anterior. Ese error no es culpa del script, pero el agente lo
    tomaria como tal y "corregiria" algo que no estaba roto. Aislar la prueba
    deja el veredicto limpio: solo falla si el script realmente esta mal.
    """
    try:
        conn = conectar_sql("postgres")
    except Exception as e:
        return False, f"No se pudo conectar a PostgreSQL: {e}"

    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute(f"DROP SCHEMA IF EXISTS {ESQUEMA_TEMPORAL_PG} CASCADE;")
            cur.execute(f"CREATE SCHEMA {ESQUEMA_TEMPORAL_PG};")
            cur.execute(f"SET LOCAL search_path TO {ESQUEMA_TEMPORAL_PG};")
            for sentencia in dividir_sentencias(sql):
                cur.execute(sentencia)
        conn.rollback()          # <-- deshace el esquema entero y su contenido
        return True, None
    except Exception as e:
        conn.rollback()
        return False, str(e).strip()
    finally:
        conn.close()


def verificar_en_mysql(sql: str) -> Tuple[bool, Optional[str]]:
    """
    Ejecuta el DDL en una base temporal y la elimina.

    MySQL no permite deshacer DDL con ROLLBACK (hace commit implicito en cada
    CREATE TABLE), asi que el equivalente es una base desechable.
    """
    config = dict(CONFIG_SQL["mysql"])
    config.pop("database", None)
    try:
        import mysql.connector

        conn = mysql.connector.connect(**config)
    except Exception as e:
        return False, f"No se pudo conectar a MySQL: {e}"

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
    """Dirige la verificacion al motor que corresponda."""
    return verificar_en_postgres(sql) if dialecto == "postgres" else verificar_en_mysql(sql)


def validar_contra_motor(
    sql: str,
    dialecto: Dialecto,
    emitir=None,
    max_intentos: int = MAX_INTENTOS_MOTOR,
) -> Tuple[str, bool, Optional[str]]:
    """
    Lazo completo contra el motor real: ejecutar, y si rechaza, realimentar el
    error exacto del MOTOR al agente para que corrija, y volver a ejecutar.

    Devuelve (sql_resultante, exito, error_final).
    """
    def _log(mensaje: str, nivel: str = "info") -> None:
        if emitir:
            emitir(mensaje, nivel)

    sql_actual = sql

    for intento in range(1, max_intentos + 1):
        ok, error_motor = verificar_en_motor(sql_actual, dialecto)
        if ok:
            _log(
                f"Verificador 2 ({dialecto.upper()} real): el esquema se crea sin "
                f"errores. Cambios deshechos.",
                "ok",
            )
            return sql_actual, True, None

        _log(f"Verificador 2 ({dialecto.upper()} real) RECHAZO: {error_motor}", "warn")

        if intento == max_intentos:
            return sql_actual, False, error_motor

        _log(
            f"Realimentando el error del MOTOR al agente "
            f"(intento {intento}/{max_intentos - 1})...",
            "info",
        )
        sql_actual, exito, error_final = corregir_con_ia(
            sql_actual, dialecto, error_motor, emitir=emitir
        )
        if not exito:
            return sql_actual, False, error_final

    return sql_actual, False, "Se agotaron los intentos contra el motor real."
