#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 2 - AGENTE 1: deteccion de dialecto, validacion y correccion sintactica.

Dos capas, y el orden importa:

  1. CAPA DETERMINISTA (sqlglot): detecta el dialecto, valida la sintaxis,
     formatea y transpila. Funciona SIEMPRE, sin red y sin API key.

  2. CAPA AGENTE (modelo de lenguaje): cuando el parser encuentra un error real,
     recibe el script junto con el mensaje exacto del error, propone una
     correccion, y esa correccion SE VUELVE A VALIDAR con sqlglot. Si sigue
     fallando, se realimenta el nuevo error y se reintenta.

El ciclo "generar -> validar con una herramienta -> realimentar el error ->
reintentar" es lo que convierte esto en un AGENTE y no en una simple llamada a
una IA: el modelo nunca tiene la ultima palabra, la tiene el parser.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import sqlglot
from sqlglot.errors import ParseError

from agentes import llm
from db.sqltools import desnudar_sql, extraer_bloque_codigo

# sqlglot avisa por consola cuando una sentencia no la soporta por completo y la
# conserva como texto opaco ('Command'). Es informativo, no es un error, y
# ensucia la salida. Los ParseError reales se siguen capturando igual.
logging.getLogger("sqlglot").setLevel(logging.ERROR)

Dialecto = str  # "mysql" | "postgres"

MAX_REINTENTOS = 3


# ---------------------------------------------------------------------------
# Patrones PONDERADOS por motor
# ---------------------------------------------------------------------------
# La guia pide "patrones ponderados por motor". No todas las senales valen lo
# mismo: un AUTO_INCREMENT es prueba concluyente de MySQL, mientras que un
# DATETIME solo es un indicio. El peso refleja esa diferencia.
#
#   3 = exclusivo del motor, no existe en el otro
#   2 = muy caracteristico, raro de ver en el otro
#   1 = indicio debil, puede aparecer en ambos
#
# (regex, peso, etiqueta legible para el visor de auditoria)
PATRONES_MYSQL: List[Tuple[str, int, str]] = [
    (r"`[^`]+`",                                    3, "identificadores con backticks"),
    (r"\bAUTO_INCREMENT\b",                         3, "AUTO_INCREMENT"),
    (r"\bENGINE\s*=\s*\w+",                         3, "ENGINE=..."),
    (r"\bDEFAULT\s+CHARSET\b",                      3, "DEFAULT CHARSET"),
    (r"\b(TINYINT|MEDIUMINT|LONGTEXT|TINYTEXT)\b",  3, "tipos propios de MySQL"),
    (r"\bLIMIT\s+\d+\s*,\s*\d+",                    3, "LIMIT offset, count"),
    (r"\bUNSIGNED\b",                               2, "UNSIGNED"),
    (r"\bIFNULL\s*\(",                              2, "IFNULL()"),
    (r"\bDATETIME\b",                               2, "DATETIME"),
    (r"\bON\s+UPDATE\s+CURRENT_TIMESTAMP\b",        2, "ON UPDATE CURRENT_TIMESTAMP"),
    (r"\bSHOW\s+(TABLES|DATABASES)\b",              2, "SHOW TABLES/DATABASES"),
    (r"\bUSE\s+[`'\"]?\w+[`'\"]?\s*;",              2, "USE <base>;"),
    (r"\bCOLLATE\s+utf8\w*",                        1, "COLLATE utf8..."),
]

PATRONES_POSTGRES: List[Tuple[str, int, str]] = [
    (r"\b(SMALLSERIAL|SERIAL|BIGSERIAL)\b",         3, "SERIAL / BIGSERIAL"),
    (r"::[a-zA-Z_]\w*",                             3, "operador de cast ::tipo"),
    (r"\bILIKE\b",                                  3, "ILIKE"),
    (r"\b(JSONB|BYTEA|TIMESTAMPTZ)\b",              3, "tipos propios de PostgreSQL"),
    (r"\bON\s+CONFLICT\b",                          3, "ON CONFLICT (upsert)"),
    (r"\bCREATE\s+EXTENSION\b",                     3, "CREATE EXTENSION"),
    (r"\bRETURNING\b",                              2, "RETURNING"),
    (r"\bGENERATED\s+(ALWAYS|BY\s+DEFAULT)\s+AS\s+IDENTITY\b", 2, "GENERATED AS IDENTITY"),
    (r"\$[A-Za-z_]*\$",                             2, "bloques dollar-quoted $$"),
    (r"\b\w+\s*\(\d+\)\s*\[\]",                     2, "arrays nativos tipo[]"),
    (r"\bnextval\s*\(",                             2, "nextval()"),
    (r"\bUUID\b",                                   1, "UUID"),
]

# Peso del desempate por parseo. Vale mas que cualquier patron suelto porque no
# es una suposicion sobre el texto: es el parser diciendo "esto si lo entiendo".
PESO_DESEMPATE = 4


def detectar_dialecto(sql: str) -> Tuple[Dialecto, Dict[str, Any]]:
    """
    Detecta si un script pertenece a MySQL o PostgreSQL combinando DOS senales
    independientes, y devuelve el detalle completo del puntaje.

    Senal 1 - patrones lexicos ponderados sobre el script DESNUDO (sin
    comentarios ni contenido de cadenas). Funciona aunque el SQL este roto,
    porque solo mira el texto.

    Senal 2 - intento de parseo con sqlglot en ambos dialectos. Si parsea en uno
    y falla en el otro, el ganador recibe PESO_DESEMPATE puntos.

    Por que se desnuda primero: sin eso, un comentario que diga
    "-- aqui iria un AUTO_INCREMENT" o un INSERT que guarde el texto
    'pidio ENGINE=InnoDB' sumarian puntos falsos. La guia lo exige
    explicitamente.
    """
    limpio = desnudar_sql(sql)

    encontrados_mysql: List[Dict[str, Any]] = []
    puntos_mysql = 0
    for patron, peso, etiqueta in PATRONES_MYSQL:
        apariciones = len(re.findall(patron, limpio, re.IGNORECASE | re.DOTALL))
        if apariciones:
            puntos_mysql += peso
            encontrados_mysql.append(
                {"patron": etiqueta, "peso": peso, "apariciones": apariciones}
            )

    encontrados_postgres: List[Dict[str, Any]] = []
    puntos_postgres = 0
    for patron, peso, etiqueta in PATRONES_POSTGRES:
        apariciones = len(re.findall(patron, limpio, re.IGNORECASE | re.DOTALL))
        if apariciones:
            puntos_postgres += peso
            encontrados_postgres.append(
                {"patron": etiqueta, "peso": peso, "apariciones": apariciones}
            )

    valido_mysql, _ = validar_sql(sql, "mysql")
    valido_postgres, _ = validar_sql(sql, "postgres")

    desempate = None
    if valido_mysql and not valido_postgres:
        puntos_mysql += PESO_DESEMPATE
        desempate = f"parsea en MySQL y no en PostgreSQL (+{PESO_DESEMPATE} a MySQL)"
    elif valido_postgres and not valido_mysql:
        puntos_postgres += PESO_DESEMPATE
        desempate = f"parsea en PostgreSQL y no en MySQL (+{PESO_DESEMPATE} a PostgreSQL)"
    elif valido_mysql and valido_postgres:
        desempate = "parsea en ambos: sin desempate, decide el puntaje lexico"
    else:
        desempate = "no parsea en ninguno: deciden solo los patrones lexicos"

    dialecto: Dialecto = "postgres" if puntos_postgres > puntos_mysql else "mysql"

    detalles: Dict[str, Any] = {
        "puntos_mysql": puntos_mysql,
        "puntos_postgres": puntos_postgres,
        "patrones_mysql": encontrados_mysql,
        "patrones_postgres": encontrados_postgres,
        "valido_mysql": valido_mysql,
        "valido_postgres": valido_postgres,
        "desempate": desempate,
        "dialecto": dialecto,
    }
    return dialecto, detalles


def validar_sql(sql: str, dialecto: Dialecto) -> Tuple[bool, Optional[str]]:
    """Valida la sintaxis bajo un dialecto concreto. El veredicto es de sqlglot."""
    try:
        sentencias = sqlglot.parse(sql, read=dialecto)
        if not sentencias or all(s is None for s in sentencias):
            return False, "El script esta vacio o no contiene sentencias SQL validas."
        return True, None
    except ParseError as e:
        return False, str(e)


def formatear_sql(sql: str, origen: Dialecto, destino: Optional[Dialecto] = None) -> str:
    """
    Formatea un script valido y, si se indica destino, lo transpila de dialecto.

    No es un reemplazo de texto: sqlglot reconstruye el AST y lo vuelve a
    escribir. Por eso un 'LIMIT 0, 5' de MySQL se convierte en
    'LIMIT 5 OFFSET 0' de PostgreSQL.
    """
    destino_final = destino or origen
    sentencias = sqlglot.transpile(sql, read=origen, write=destino_final, pretty=True)
    return ";\n\n".join(s.strip() for s in sentencias if s.strip()) + ";"


def corregir_con_ia(
    sql: str,
    dialecto: Dialecto,
    error: Optional[str],
    max_reintentos: int = MAX_REINTENTOS,
    emitir=None,
) -> Tuple[str, bool, Optional[str]]:
    """
    Repara un script invalido con el agente y REVALIDA cada intento con sqlglot.

    Devuelve (sql_resultante, exito, error_final).

    El parametro 'emitir' es un callback opcional para que la interfaz vea el
    progreso de cada reintento en vivo.
    """
    def _log(mensaje: str, nivel: str = "info") -> None:
        if emitir:
            emitir(mensaje, nivel)

    if not llm.hay_proveedor():
        return sql, False, (
            "No hay proveedor de IA configurado. Defina GEMINI_API_KEY en el .env. "
            "La capa determinista (deteccion, validacion, formateo) sigue funcionando."
        )

    sql_actual = sql
    ultimo_error = error

    for intento in range(1, max_reintentos + 1):
        prompt = f"""Eres un DBA experto en {dialecto.upper()}.
Revisa y corrige el siguiente script SQL para que sea 100% valido en {dialecto.upper()}.
Manten intacta la logica original y corrige errores de sintaxis, tipos de datos incompatibles o palabras reservadas mal usadas.
No agregues tablas ni columnas que no existan en el original.
Devuelve UNICAMENTE el codigo SQL corregido, sin explicaciones.

Error detectado por el verificador:
{ultimo_error or 'Ninguno (revisar buenas practicas y compatibilidad de dialecto).'}

Script SQL:
```sql
{sql_actual}
```"""

        try:
            respuesta = llm.generar(prompt)
        except Exception as e:
            mensaje = f"Error al invocar el modelo: {e}"
            _log(f"Intento {intento}/{max_reintentos}: {mensaje}", "warn")
            if intento == max_reintentos:
                return sql_actual, False, mensaje
            continue

        candidato = extraer_bloque_codigo(respuesta, "sql")
        es_valido, nuevo_error = validar_sql(candidato, dialecto)

        if es_valido:
            _log(
                f"El agente corrigio el script en el intento {intento} "
                f"y sqlglot lo revalido.",
                "ok",
            )
            return formatear_sql(candidato, dialecto), True, None

        sql_actual = candidato
        ultimo_error = nuevo_error
        _log(f"Intento {intento}/{max_reintentos}: aun hay errores -> {nuevo_error}", "warn")

    return sql_actual, False, ultimo_error
