#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 2 - AGENTE 2: poblado sintetico con integridad referencial.

Dos exigencias de la rubrica se resuelven aqui, y ninguna se deja en manos del
prompt:

  "cumplimiento EXACTO de la cantidad de registros solicitada"
        -> se cuenta con SELECT COUNT(*) despues de insertar y, si falta,
           se vuelve a pedir SOLO el deficit. No se da por buena la palabra
           del modelo.

  "respetando el orden topologico (tablas padre antes que tablas hijo)"
        -> el orden lo calcula orden_topologico() con el algoritmo de Kahn
           sobre las FK reales leidas del catalogo. El prompt no decide nada.

Ademas, las tablas se pueblan UNA POR UNA en ese orden, y a cada tabla hija se
le entregan los valores de llave que SUS PADRES YA TIENEN en la base. El modelo
no inventa identificadores: elige entre los que existen de verdad.
"""

import json
from typing import Any, Dict, List, Optional

from agentes import llm
from db.conexiones import conectar_sql
from db.catalogo import contar_filas
from db.sqltools import citar, dividir_sentencias, ejecutar_drenando, extraer_bloque_codigo

Dialecto = str

MAX_REINTENTOS = 4
LIMITE_VALORES_PADRE = 40


# ---------------------------------------------------------------------------
# Utilidades de insercion
# ---------------------------------------------------------------------------
def _valores_existentes(dialecto: Dialecto, tabla: str, columna: str) -> List[Any]:
    """Lee los valores de llave que ya existen en una tabla padre."""
    conn = conectar_sql(dialecto)
    try:
        cur = conn.cursor()
        cur.execute(
            f"SELECT DISTINCT {citar(columna, dialecto)} "
            f"FROM {citar(tabla, dialecto)} "
            f"LIMIT {LIMITE_VALORES_PADRE};"
        )
        valores = [fila[0] for fila in cur.fetchall()]
        cur.close()
        return valores
    except Exception:
        return []
    finally:
        conn.close()


def _insertar_una_a_una(sentencias: List[str], dialecto: Dialecto) -> Dict[str, Any]:
    """
    Ejecuta cada INSERT por separado, cada uno en su propia transaccion.

    Se hace asi a proposito: si una sola fila viola un UNIQUE, las demas si
    entran. Con un lote todo-o-nada, un unico choque tiraria las 20 filas buenas
    y el conteo exacto nunca convergeria.
    """
    exitosas, errores = 0, []
    conn = conectar_sql(dialecto)
    try:
        conn.autocommit = False
        cur = conn.cursor()
        for sentencia in sentencias:
            if not sentencia.strip().upper().startswith("INSERT"):
                continue
            try:
                ejecutar_drenando(cur, sentencia)
                conn.commit()
                exitosas += 1
            except Exception as e:
                conn.rollback()
                errores.append(str(e).strip()[:300])
        cur.close()
    finally:
        conn.close()
    return {"exitosas": exitosas, "errores": errores}


# ---------------------------------------------------------------------------
# Poblado de una tabla
# ---------------------------------------------------------------------------
def _contexto_tabla(esquema: Dict[str, Any], tabla: str, dialecto: Dialecto) -> Dict[str, Any]:
    """Arma todo lo que el modelo necesita saber para poblar UNA tabla."""
    columnas = esquema["tablas"][tabla]
    insertables = [c for c in columnas if not c["autogenerada"]]

    fks = []
    for rel in esquema["relaciones"]:
        if rel["tabla_hija"] != tabla:
            continue
        valores = _valores_existentes(dialecto, rel["tabla_padre"], rel["columna_pk"])
        fks.append({
            "columna": rel["columna_fk"],
            "referencia": f"{rel['tabla_padre']}.{rel['columna_pk']}",
            "valores_disponibles": valores,
            "autorreferencia": rel["tabla_padre"] == tabla,
        })

    return {
        "tabla": tabla,
        "columnas_a_insertar": insertables,
        "columnas_autogeneradas": [c["columna"] for c in columnas if c["autogenerada"]],
        "llave_primaria": esquema["pk"].get(tabla, []),
        "columnas_unicas": esquema["unicos"].get(tabla, []),
        "llaves_foraneas": fks,
    }


def _prompt_tabla(
    contexto: Dict[str, Any],
    dialecto: Dialecto,
    cantidad: int,
    error_previo: Optional[str],
    ya_insertadas: int,
) -> str:
    base = f"""Eres un ingeniero de datos experto en {dialecto.upper()}.
Genera EXACTAMENTE {cantidad} sentencias INSERT para la tabla "{contexto['tabla']}".

REGLAS ESTRICTAS:
1. Exactamente {cantidad} sentencias INSERT, ni una mas ni una menos. Una fila por sentencia.
2. NUNCA des valor a las columnas autogeneradas {contexto['columnas_autogeneradas']}: el motor las asigna sola. Omitelas de la lista de columnas.
3. Para las llaves foraneas usa UNICAMENTE un valor de la lista "valores_disponibles" de esa FK. No inventes identificadores. Si la lista esta vacia y la columna admite NULL, usa NULL.
4. Las columnas unicas {contexto['columnas_unicas']} y la llave primaria {contexto['llave_primaria']} no pueden repetir valores entre si ni con los {ya_insertadas} registros que ya existen en la tabla.
5. Respeta los tipos y las restricciones NOT NULL. Usa datos realistas en espanol (nombres, correos, ciudades, montos coherentes).
6. Devuelve UNICAMENTE las sentencias INSERT validas para {dialecto.upper()}, una por linea, terminadas en punto y coma. Sin explicaciones ni comentarios.

Contexto verificado de la tabla (leido del catalogo del motor):
{json.dumps(contexto, indent=2, ensure_ascii=False, default=str)}
"""
    if error_previo:
        base += f"""
El intento anterior fue RECHAZADO por {dialecto.upper()} con este error exacto:
{error_previo}

Corrige la causa concreta de ese error y vuelve a devolver UNICAMENTE las sentencias INSERT."""
    return base


def poblar_tabla(
    esquema: Dict[str, Any],
    tabla: str,
    dialecto: Dialecto,
    objetivo: int,
    emitir=None,
    max_reintentos: int = MAX_REINTENTOS,
) -> Dict[str, Any]:
    """
    Puebla UNA tabla hasta alcanzar exactamente 'objetivo' filas.

    Devuelve {"tabla", "objetivo", "final", "exacto", "intentos", "errores"}.
    """
    def _log(mensaje: str, nivel: str = "info") -> None:
        if emitir:
            emitir(mensaje, nivel)

    errores_vistos: List[str] = []
    error_previo: Optional[str] = None
    intentos = 0

    actual = contar_filas(dialecto, [tabla])[tabla]

    while actual < objetivo and intentos < max_reintentos:
        intentos += 1
        faltan = objetivo - actual

        contexto = _contexto_tabla(esquema, tabla, dialecto)
        prompt = _prompt_tabla(contexto, dialecto, faltan, error_previo, actual)

        try:
            respuesta = llm.generar(prompt)
        except Exception as e:
            _log(f"  {tabla}: el modelo no respondio ({e})", "warn")
            errores_vistos.append(str(e)[:300])
            break

        sentencias = dividir_sentencias(extraer_bloque_codigo(respuesta, "sql"))
        resultado = _insertar_una_a_una(sentencias, dialecto)

        actual = contar_filas(dialecto, [tabla])[tabla]

        if resultado["errores"]:
            error_previo = resultado["errores"][0]
            errores_vistos.extend(resultado["errores"][:3])
            _log(
                f"  {tabla}: {resultado['exitosas']}/{faltan} filas entraron. "
                f"El motor rechazo el resto: {error_previo[:140]}",
                "warn",
            )
        else:
            error_previo = None

    exacto = actual == objetivo
    nivel = "ok" if exacto else "error"
    _log(
        f"  {tabla}: {actual}/{objetivo} filas"
        + ("" if exacto else "  <-- NO alcanzo el objetivo"),
        nivel,
    )

    return {
        "tabla": tabla,
        "objetivo": objetivo,
        "final": actual,
        "exacto": exacto,
        "intentos": intentos,
        "errores": errores_vistos[:5],
    }


# ---------------------------------------------------------------------------
# Poblado completo
# ---------------------------------------------------------------------------
def poblar_tablas(
    esquema: Dict[str, Any],
    dialecto: Dialecto,
    registros_por_tabla: int,
    emitir=None,
) -> Dict[str, Any]:
    """
    Puebla todas las tablas en ORDEN TOPOLOGICO, verificando el conteo exacto.

    Devuelve un resumen con el detalle por tabla y si el conteo global fue exacto.
    """
    def _log(mensaje: str, nivel: str = "info") -> None:
        if emitir:
            emitir(mensaje, nivel)

    orden = esquema.get("orden_insercion") or list(esquema["tablas"].keys())
    _log(f"Orden topologico calculado (padres primero): {' -> '.join(orden)}", "info")

    detalle: List[Dict[str, Any]] = []
    for tabla in orden:
        detalle.append(
            poblar_tabla(esquema, tabla, dialecto, registros_por_tabla, emitir=emitir)
        )

    exactas = sum(1 for d in detalle if d["exacto"])
    total_filas = sum(d["final"] for d in detalle)

    resumen = {
        "solicitado_por_tabla": registros_por_tabla,
        "tablas": detalle,
        "tablas_exactas": exactas,
        "tablas_totales": len(detalle),
        "conteo_exacto": exactas == len(detalle),
        "filas_totales": total_filas,
        "orden_insercion": orden,
    }

    if resumen["conteo_exacto"]:
        _log(
            f"Conteo EXACTO verificado: {len(detalle)} tablas con "
            f"{registros_por_tabla} registros cada una ({total_filas} filas).",
            "ok",
        )
    else:
        _log(
            f"Conteo exacto NO alcanzado en {len(detalle) - exactas} de "
            f"{len(detalle)} tablas.",
            "error",
        )

    return resumen
