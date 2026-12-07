#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 2 - AGENTE 3: migracion documental a MongoDB.

La trampa facil seria copiar cada tabla a una coleccion: eso no es modelar en
MongoDB, es traducir. El agente decide que EMBEBER y que REFERENCIAR a partir
de las relaciones reales leidas del catalogo, y devuelve ademas la
JUSTIFICACION de cada decision, que la interfaz muestra en el visor de
auditoria (la guia lo exige: "que embebio MongoDB").

Criterio que se le pide al agente:
  - relaciones 1:N fuertes  -> embebidas como subdocumentos
  - relaciones N:M o entidades independientes -> referenciadas por identificador
"""

import json
from typing import Any, Dict, List

from agentes.dialogo import generar_json
from db.conexiones import MONGO_DB_NAME, conectar_mongo


def _prompt(esquema: Dict[str, Any], datos: Dict[str, List[Dict[str, Any]]]) -> str:
    return f"""Eres un arquitecto experto en MongoDB.
Transforma el siguiente esquema relacional y sus registros REALES en un diseno documental optimo.

CRITERIO DE MODELADO:
- Embebe como subdocumento las relaciones 1:N fuertes (la hija no tiene vida propia sin el padre, y siempre se leen juntas).
- Deja en colecciones separadas y referencia por identificador las entidades independientes y las relaciones N:M.
- No pierdas registros: todos los datos reales deben quedar representados.

Devuelve UNICAMENTE un JSON valido con esta estructura EXACTA:
{{
  "justificacion": "parrafo breve explicando la estrategia general",
  "decisiones": [
    {{"entidad": "nombre_tabla", "estrategia": "embebido|coleccion_propia", "dentro_de": "coleccion padre o null", "motivo": "una frase"}}
  ],
  "colecciones": {{
    "nombre_coleccion": [ {{ ...documento... }} ]
  }}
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
    """Disena y puebla las colecciones. Devuelve el resumen y la justificacion."""
    def _log(mensaje: str, nivel: str = "info") -> None:
        if emitir:
            emitir(mensaje, nivel)

    diseno = generar_json(
        _prompt(esquema, datos), emitir=emitir, claves_requeridas=["colecciones"]
    )

    colecciones: Dict[str, List[Dict[str, Any]]] = diseno.get("colecciones", {}) or {}
    justificacion = diseno.get("justificacion", "")
    decisiones = diseno.get("decisiones", []) or []

    cliente = conectar_mongo()
    resumen: List[Dict[str, Any]] = []
    try:
        db = cliente[MONGO_DB_NAME]

        # Sandbox repetible: se vacia la base ENTERA, no solo las colecciones
        # que esta corrida va a escribir. Si solo se borraran esas, una
        # coleccion de una corrida anterior con otro esquema sobreviviria y
        # falsearia la evidencia final. Cassandra y Neo4j hacen lo mismo.
        for previa in db.list_collection_names():
            db[previa].drop()

        for nombre, documentos in colecciones.items():
            documentos = documentos or []
            if documentos:
                db[nombre].insert_many(documentos)
            # Se cuenta consultando a Mongo, no confiando en len(documentos).
            total = db[nombre].count_documents({})
            resumen.append({"coleccion": nombre, "documentos": total})
            _log(f"  MongoDB · coleccion '{nombre}': {total} documentos", "ok")
    finally:
        cliente.close()

    embebidas = [d for d in decisiones if d.get("estrategia") == "embebido"]
    if embebidas:
        _log(
            "  Decision de modelado: embebio "
            + ", ".join(f"{d['entidad']} dentro de {d.get('dentro_de')}" for d in embebidas),
            "info",
        )

    return {
        "motor": "MongoDB",
        "base": MONGO_DB_NAME,
        "colecciones": resumen,
        "justificacion": justificacion,
        "decisiones": decisiones,
        "total_documentos": sum(r["documentos"] for r in resumen),
    }
