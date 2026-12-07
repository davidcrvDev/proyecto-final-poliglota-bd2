#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 2 - Conversacion con un modelo cuando se espera JSON de vuelta.

Los tres agentes NoSQL piden al modelo un diseno estructurado en JSON. Un
modelo puede devolver JSON perfecto en una corrida y en la siguiente anteponer
una frase de cortesia, cortar la respuesta a mitad o responder en prosa.

Que una sustentacion en vivo se caiga por eso seria absurdo, asi que aqui se
aplica el MISMO principio que en el resto del proyecto: el modelo propone, una
comprobacion determinista dispone, y si falla se le devuelve el error concreto
para que reintente.

    generar -> parsear -> si no parsea, realimentar el error -> reintentar
"""

from typing import Any, Callable, List, Optional

from agentes import llm
from db.sqltools import extraer_json

MAX_REINTENTOS = 3


def generar_json(
    prompt: str,
    emitir: Optional[Callable[..., None]] = None,
    max_reintentos: int = MAX_REINTENTOS,
    claves_requeridas: Optional[List[str]] = None,
) -> Any:
    """
    Pide una respuesta JSON y no se da por vencido al primer traspie.

    claves_requeridas permite exigir que el objeto traiga ciertas llaves de
    primer nivel; si falta alguna, se considera respuesta invalida y se
    reintenta indicando cual falta.
    """
    def _log(mensaje: str, nivel: str = "info") -> None:
        if emitir:
            emitir(mensaje, nivel)

    entrada = prompt
    ultimo_fallo: Optional[str] = None

    for intento in range(1, max_reintentos + 1):
        try:
            respuesta = llm.generar(entrada)
        except Exception as e:
            ultimo_fallo = f"el modelo no respondio: {e}"
            _log(f"  Intento {intento}/{max_reintentos}: {ultimo_fallo}", "warn")
            if intento == max_reintentos:
                break
            continue

        try:
            datos = extraer_json(respuesta)
        except ValueError as e:
            ultimo_fallo = str(e)
            _log(f"  Intento {intento}/{max_reintentos}: {ultimo_fallo}", "warn")
            entrada = (
                f"{prompt}\n\n"
                f"IMPORTANTE: tu respuesta anterior fue rechazada porque no era un JSON "
                f"valido ({ultimo_fallo}).\n"
                f"Responde AHORA solo con el objeto JSON, empezando por '{{' y terminando "
                f"por '}}'. Sin texto antes ni despues, sin bloques de markdown y sin "
                f"comentarios. Si la respuesta es larga, se conciso para no truncarla."
            )
            continue

        if claves_requeridas:
            faltan = [c for c in claves_requeridas
                      if not isinstance(datos, dict) or c not in datos]
            if faltan:
                ultimo_fallo = f"al JSON le faltan las claves {faltan}"
                _log(f"  Intento {intento}/{max_reintentos}: {ultimo_fallo}", "warn")
                entrada = (
                    f"{prompt}\n\n"
                    f"IMPORTANTE: tu respuesta anterior fue rechazada porque {ultimo_fallo}. "
                    f"Incluye TODAS las claves de la estructura pedida."
                )
                continue

        if intento > 1:
            _log(f"  El modelo devolvio un JSON valido en el intento {intento}.", "ok")
        return datos

    raise RuntimeError(
        f"El modelo no devolvio un JSON utilizable tras {max_reintentos} intentos. "
        f"Ultimo problema: {ultimo_fallo}"
    )
