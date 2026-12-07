#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 1 (soporte) - Registro de ejecuciones en memoria.

El pipeline completo tarda minutos. Si se ejecutara dentro de la peticion HTTP,
el navegador quedaria colgado y la guia pide justo lo contrario:

    "una barra de progreso o consola visual de eventos que informe que agente
     esta trabajando SIN CONGELAR LA INTERFAZ"

Por eso cada corrida se lanza en un HILO aparte y sus eventos se van guardando
aqui. El navegador consulta /api/estado/<id>/?desde=N cada segundo y recibe solo
los eventos nuevos. La peticion HTTP termina de inmediato; el trabajo sigue.

Se guarda en memoria del proceso a proposito: es una herramienta de laboratorio
de un solo usuario y no hay nada que valga la pena persistir entre reinicios.
"""

import threading
import uuid
from typing import Any, Dict, List, Optional

from agentes.orquestador import Ejecucion

_LOCK = threading.Lock()
_EJECUCIONES: Dict[str, "Corrida"] = {}
MAX_HISTORIAL = 20


class Corrida:
    """Una ejecucion del pipeline mas el hilo que la empuja."""

    def __init__(self, ejecucion: Ejecucion) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.ejecucion = ejecucion
        self.hilo: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    # -- lanzamiento --------------------------------------------------------
    def lanzar_todo(self) -> None:
        self.hilo = threading.Thread(
            target=self.ejecucion.ejecutar_todo, name=f"pipeline-{self.id}", daemon=True
        )
        self.hilo.start()

    def lanzar_fases(self, fases: List[int]) -> None:
        """Ejecuta solo las fases indicadas (botones por fase de la interfaz)."""
        def _correr() -> None:
            metodos = {
                1: self.ejecucion.fase_1_detectar_y_corregir,
                2: self.ejecucion.fase_2_materializar,
                3: self.ejecucion.fase_3_poblar,
                4: self.ejecucion.fase_4_mongodb,
                5: self.ejecucion.fase_5_cassandra,
                6: self.ejecucion.fase_6_neo4j,
            }
            self.ejecucion.estado = "corriendo"
            try:
                for n in sorted(fases):
                    metodos[n]()
                if 6 in fases:
                    self.ejecucion.verificar()
                self.ejecucion.estado = "completado"
            except Exception as e:
                self.ejecucion.estado = "error"
                self.ejecucion.error = str(e)
                self.ejecucion.resultado["error"] = str(e)
                self.ejecucion.emitir(f"ERROR: {e}", "error")

        self.hilo = threading.Thread(target=_correr, name=f"fases-{self.id}", daemon=True)
        self.hilo.start()

    # -- lectura ------------------------------------------------------------
    def estado(self, desde: int = 0) -> Dict[str, Any]:
        with self._lock:
            eventos = self.ejecucion.eventos[desde:]
            return {
                "id": self.id,
                "estado": self.ejecucion.estado,
                "progreso": self.ejecucion.progreso,
                "fase_actual": self.ejecucion.fase_actual,
                "error": self.ejecucion.error,
                "eventos": eventos,
                "total_eventos": len(self.ejecucion.eventos),
                "resultado": self.ejecucion.resultado
                if self.ejecucion.estado in ("completado", "error")
                else None,
            }


def crear(
    sql: str,
    registros: int,
    nombre_origen: str,
    dialecto_forzado: Optional[str] = None,
) -> Corrida:
    corrida = Corrida(
        Ejecucion(
            sql_original=sql,
            registros=registros,
            nombre_origen=nombre_origen,
            dialecto_forzado=dialecto_forzado,
        )
    )
    with _LOCK:
        _EJECUCIONES[corrida.id] = corrida
        if len(_EJECUCIONES) > MAX_HISTORIAL:
            for viejo in list(_EJECUCIONES)[: len(_EJECUCIONES) - MAX_HISTORIAL]:
                _EJECUCIONES.pop(viejo, None)
    return corrida


def obtener(id_corrida: str) -> Optional[Corrida]:
    with _LOCK:
        return _EJECUCIONES.get(id_corrida)
