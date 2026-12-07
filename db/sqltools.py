#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 3 - Utilidades de texto SQL.

Funciones puras, sin conexiones ni llamadas de red. Se usan desde los agentes
y desde la capa de conexiones.
"""

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any, List


def serializar_valor(valor: Any) -> Any:
    """Convierte tipos SQL (Decimal, date, datetime, bytes) a tipos compatibles con JSON/Mongo."""
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, (bytes, bytearray)):
        return valor.decode("utf-8", errors="replace")
    return valor


def extraer_json(texto: str) -> Any:
    """
    Extrae un objeto JSON desde la respuesta de un modelo, tolerando los
    adornos tipicos con los que suele envolverlo.

    Se intenta, en orden:
      1. El contenido de un bloque ```json ... ```
      2. El texto tal cual
      3. El fragmento entre la primera '{' y la ultima '}' (o '[' y ']'),
         por si el modelo antepuso una frase de cortesia
      4. Lo mismo, pero quitando las comas colgantes antes de } o ]

    Si nada funciona se lanza ValueError con un extracto de lo recibido, para
    que el agente pueda realimentar el problema en el reintento.
    """
    import json

    candidatos = []

    bloque = re.search(r"```(?:json)?\s*(.*?)```", texto, re.IGNORECASE | re.DOTALL)
    if bloque:
        candidatos.append(bloque.group(1).strip())

    candidatos.append((texto or "").strip())

    for apertura, cierre in (("{", "}"), ("[", "]")):
        ini, fin = texto.find(apertura), texto.rfind(cierre)
        if ini != -1 and fin > ini:
            candidatos.append(texto[ini:fin + 1])

    for crudo in list(candidatos):
        if crudo:
            candidatos.append(re.sub(r",\s*([}\]])", r"\1", crudo))

    for crudo in candidatos:
        if not crudo:
            continue
        try:
            return json.loads(crudo)
        except (json.JSONDecodeError, ValueError):
            continue

    extracto = (texto or "")[:300].replace("\n", " ")
    raise ValueError(
        f"La respuesta no contiene un JSON valido. Se recibieron "
        f"{len(texto or '')} caracteres. Inicio: {extracto!r}"
    )


def extraer_bloque_codigo(texto: str, lenguaje: str = "sql") -> str:
    """Extrae el codigo de un bloque markdown ```lenguaje ... ``` si el modelo lo envolvio."""
    match = re.search(rf"```(?:{lenguaje})?\s*(.*?)```", texto, re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else texto.strip()


def desnudar_sql(sql: str) -> str:
    """
    Devuelve el script sin comentarios y con el contenido de las cadenas vaciado.

    Para que se entienda por que hace falta: la deteccion de dialecto busca
    patrones como AUTO_INCREMENT o ::cast. Si un comentario dice

        -- ojo: aqui iria un AUTO_INCREMENT

    o si un INSERT guarda el texto 'el cliente pidio ENGINE=InnoDB', esos
    patrones se contarian como evidencia del motor y falsearian el puntaje.
    La guia del proyecto lo exige explicitamente:

        "Limpiar comentarios y literales de texto antes de evaluar patrones
         ponderados por motor"

    Lo que se conserva: la ESTRUCTURA. Las comillas siguen ahi, solo se vacia
    lo de adentro, para que el texto siga siendo reconocible como SQL.

    Importante: los backticks de MySQL NO se tocan, porque son identificadores
    (nombres de tabla y columna), no literales de texto. Lo mismo con los
    bloques $$ de PostgreSQL: son codigo, y se conservan.
    """
    salida: List[str] = []
    i, n = 0, len(sql)
    comilla = None       # ' o "
    comentario = None    # "linea" o "bloque"

    while i < n:
        c = sql[i]
        par = sql[i:i + 2]

        if comentario == "linea":
            if c == "\n":
                comentario = None
                salida.append(c)
            i += 1
            continue

        if comentario == "bloque":
            if par == "*/":
                comentario = None
                i += 2
            else:
                if c == "\n":
                    salida.append(c)   # conserva el numero de linea
                i += 1
            continue

        if comilla:
            if c == "\\" and i + 1 < n:          # escape estilo MySQL
                i += 2
                continue
            if c == comilla:
                if i + 1 < n and sql[i + 1] == comilla:   # comilla escapada ''
                    i += 2
                    continue
                salida.append(c)
                comilla = None
            i += 1
            continue

        if par == "--":
            comentario = "linea"
            i += 2
            continue
        if par == "/*":
            comentario = "bloque"
            i += 2
            continue
        if c in ("'", '"'):
            comilla = c
            salida.append(c)
            i += 1
            continue

        salida.append(c)
        i += 1

    return "".join(salida)


def dividir_sentencias(script: str) -> List[str]:
    """
    Divide un script en sentencias por ';', ignorando los ';' que aparezcan
    dentro de cadenas, comentarios o bloques dollar-quoted de PostgreSQL.

    Hace falta porque el parametro 'multi=True' de cursor.execute() fue
    ELIMINADO en mysql-connector-python 9.0, y porque partir el CQL con un
    split(';') ingenuo rompe cualquier texto que contenga un punto y coma.
    """
    sentencias: List[str] = []
    actual: List[str] = []
    i, n = 0, len(script)
    comilla = None       # ' o "
    dollar = None        # etiqueta $$ o $tag$
    comentario = None    # "linea" o "bloque"

    while i < n:
        c = script[i]
        par = script[i:i + 2]

        if comentario == "linea":
            if c == "\n":
                comentario = None
            actual.append(c)
            i += 1
            continue

        if comentario == "bloque":
            if par == "*/":
                actual.append("*/")
                i += 2
                comentario = None
            else:
                actual.append(c)
                i += 1
            continue

        if dollar:
            if script.startswith(dollar, i):
                actual.append(dollar)
                i += len(dollar)
                dollar = None
            else:
                actual.append(c)
                i += 1
            continue

        if comilla:
            actual.append(c)
            if c == comilla:
                if i + 1 < n and script[i + 1] == comilla:   # comilla escapada ''
                    actual.append(script[i + 1])
                    i += 2
                    continue
                comilla = None
            i += 1
            continue

        if par == "--":
            comentario = "linea"
            actual.append(c)
            i += 1
            continue
        if par == "/*":
            comentario = "bloque"
            actual.append(c)
            i += 1
            continue
        if c in ("'", '"'):
            comilla = c
            actual.append(c)
            i += 1
            continue

        etiqueta = re.match(r"\$[A-Za-z_]\w*\$|\$\$", script[i:])
        if etiqueta:
            dollar = etiqueta.group(0)
            actual.append(dollar)
            i += len(dollar)
            continue

        if c == ";":
            texto = "".join(actual).strip()
            if texto:
                sentencias.append(texto)
            actual = []
            i += 1
            continue

        actual.append(c)
        i += 1

    resto = "".join(actual).strip()
    if resto:
        sentencias.append(resto)
    return sentencias


def ejecutar_drenando(cur, sentencia: str) -> None:
    """
    Ejecuta una sentencia consumiendo cualquier resultado que devuelva.

    mysql-connector lanza "Unread result found" al cerrar el cursor si una
    sentencia produjo un result set que nadie leyo (le pasa, por ejemplo, a
    USE y a algunas sentencias administrativas).
    """
    cur.execute(sentencia)
    while True:
        try:
            if getattr(cur, "with_rows", False):
                cur.fetchall()
        except Exception:
            pass
        try:
            if not cur.nextset():
                break
        except Exception:
            break


def citar(identificador: str, dialecto: str) -> str:
    """Cita un identificador segun el motor, por si el nombre es una palabra reservada."""
    return f'"{identificador}"' if dialecto == "postgres" else f"`{identificador}`"
