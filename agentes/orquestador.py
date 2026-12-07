#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 2 - Orquestador del flujo multi-agente.

Las SEIS fases obligatorias de la guia, en secuencia, cada una alimentando a la
siguiente con hechos verificados contra un motor real y no con suposiciones:

  FASE 1  Deteccion estricta y correccion SQL
          comentarios y literales desnudados -> patrones ponderados ->
          sqlglot -> ejecucion real en Docker con ROLLBACK -> agente corrector
  FASE 2  Materializacion e inspeccion de relaciones (information_schema)
  FASE 3  Poblado sintetico con integridad referencial y conteo exacto
  FASE 4  Migracion documental a MongoDB
  FASE 5  Migracion columnar a Apache Cassandra
  FASE 6  Migracion de grafos a Neo4j

Cada fase emite eventos. La interfaz los consume en vivo; la CLI los imprime.
"""

import time
import traceback
from typing import Any, Callable, Dict, List, Optional

from agentes import llm
from agentes import migrador_cassandra, migrador_mongo, migrador_neo4j
from agentes.poblador import poblar_tablas
from agentes.revisor import corregir_con_ia, detectar_dialecto, formatear_sql, validar_sql
from agentes.verificador import validar_contra_motor
from db.catalogo import contar_filas, extraer_datos_reales, inspeccionar_esquema
from db.conexiones import ejecutar_esquema_sql, limpiar_esquema

Dialecto = str

FASES = {
    1: "Deteccion y correccion SQL",
    2: "Materializacion e inspeccion de relaciones",
    3: "Poblado sintetico con integridad referencial",
    4: "Migracion documental a MongoDB",
    5: "Migracion columnar a Cassandra",
    6: "Migracion de grafos a Neo4j",
}

MIN_REGISTROS = 1
MAX_REGISTROS = 50


class RangoInvalido(ValueError):
    """La cantidad de registros pedida esta fuera del rango permitido."""


def validar_cantidad(valor: Any) -> int:
    """
    Valida el rango 1-50 que exige la guia.

    Se valida AQUI, en la logica de negocio, ademas de en el formulario: una
    validacion que solo vive en el HTML se saltea con una peticion directa.
    """
    try:
        cantidad = int(valor)
    except (TypeError, ValueError):
        raise RangoInvalido(
            f"La cantidad de registros debe ser un numero entero "
            f"entre {MIN_REGISTROS} y {MAX_REGISTROS}."
        )
    if cantidad < MIN_REGISTROS or cantidad > MAX_REGISTROS:
        raise RangoInvalido(
            f"La cantidad de registros debe estar entre {MIN_REGISTROS} y "
            f"{MAX_REGISTROS}. Se recibio: {cantidad}."
        )
    return cantidad


class Ejecucion:
    """
    Una corrida del pipeline. Mantiene el estado entre fases para que la
    interfaz pueda lanzar el flujo completo o una fase suelta.
    """

    def __init__(
        self,
        sql_original: str,
        registros: int,
        nombre_origen: str = "script.sql",
        dialecto_forzado: Optional[Dialecto] = None,
        escuchador: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self.sql_original = sql_original
        self.registros = validar_cantidad(registros)
        self.nombre_origen = nombre_origen
        self.dialecto_forzado = dialecto_forzado
        self.escuchador = escuchador

        self.eventos: List[Dict[str, Any]] = []
        self.estado = "pendiente"
        self.fase_actual = 0
        self.progreso = 0
        self.error: Optional[str] = None

        self.sql_corregido: Optional[str] = None
        self.dialecto: Optional[Dialecto] = None
        self.resultado: Dict[str, Any] = {
            "origen": nombre_origen,
            "registros_solicitados": self.registros,
            "fases_completadas": [],
        }

    # -- eventos ------------------------------------------------------------
    def emitir(self, mensaje: str, nivel: str = "info", fase: Optional[int] = None) -> None:
        evento = {
            "t": time.strftime("%H:%M:%S"),
            "fase": fase if fase is not None else self.fase_actual,
            "nivel": nivel,
            "mensaje": mensaje,
            "proveedor": llm.proveedor_activo(),
            "progreso": self.progreso,
        }
        self.eventos.append(evento)
        if self.escuchador:
            self.escuchador(evento)

    def _emisor_de_fase(self, fase: int):
        def _e(mensaje: str, nivel: str = "info") -> None:
            self.emitir(mensaje, nivel, fase)
        return _e

    def _abrir_fase(self, numero: int) -> None:
        self.fase_actual = numero
        self.progreso = int((numero - 1) / len(FASES) * 100)
        self.emitir(f"===== FASE {numero}/6 · {FASES[numero]} =====", "fase", numero)

    def _cerrar_fase(self, numero: int) -> None:
        self.progreso = int(numero / len(FASES) * 100)
        if numero not in self.resultado["fases_completadas"]:
            self.resultado["fases_completadas"].append(numero)

    # -- FASE 1 -------------------------------------------------------------
    def fase_1_detectar_y_corregir(self) -> Dict[str, Any]:
        self._abrir_fase(1)
        emitir = self._emisor_de_fase(1)

        dialecto, detalles = detectar_dialecto(self.sql_original)
        if self.dialecto_forzado:
            dialecto = self.dialecto_forzado
            detalles["forzado_por_usuario"] = True
        self.dialecto = dialecto

        emitir(
            f"Dialecto detectado: {dialecto.upper()}  "
            f"(MySQL {detalles['puntos_mysql']} vs PostgreSQL {detalles['puntos_postgres']})",
            "ok",
        )
        emitir(f"Desempate: {detalles['desempate']}", "info")
        for p in (detalles["patrones_mysql"] + detalles["patrones_postgres"]):
            emitir(f"  patron '{p['patron']}' x{p['apariciones']} (peso {p['peso']})", "info")

        sql = self.sql_original
        correccion: Dict[str, Any] = {
            "uso_agente": False,
            "error_sintactico": None,
            "error_motor": None,
        }

        # Verificador 1: sqlglot
        es_valido, error = validar_sql(sql, dialecto)
        if es_valido:
            emitir("Verificador 1 (sqlglot): sintaxis valida.", "ok")
            sql = formatear_sql(sql, dialecto)
        else:
            correccion["error_sintactico"] = error
            correccion["uso_agente"] = True
            emitir(f"Verificador 1 (sqlglot): error de sintaxis -> {error}", "warn")
            emitir("Lanzando el agente corrector...", "info")
            sql, exito, error_final = corregir_con_ia(sql, dialecto, error, emitir=emitir)
            if not exito:
                raise RuntimeError(f"No fue posible corregir la sintaxis: {error_final}")

        # Verificador 2: el motor real, con ROLLBACK
        emitir("Verificador 2: probando el DDL contra el motor real en Docker...", "info")
        sql, exito, error_motor = validar_contra_motor(sql, dialecto, emitir=emitir)
        if not exito:
            correccion["error_motor"] = error_motor
            correccion["uso_agente"] = True
            raise RuntimeError(f"El motor real rechazo el script: {error_motor}")
        if error_motor is None and correccion["error_sintactico"] is None:
            pass

        self.sql_corregido = sql
        self.resultado["deteccion"] = detalles
        self.resultado["dialecto"] = dialecto
        self.resultado["sql_original"] = self.sql_original
        self.resultado["sql_corregido"] = sql
        self.resultado["correccion"] = correccion
        self._cerrar_fase(1)
        return detalles

    # -- FASE 2 -------------------------------------------------------------
    def fase_2_materializar(self) -> Dict[str, Any]:
        self._abrir_fase(2)
        emitir = self._emisor_de_fase(2)

        if not self.sql_corregido or not self.dialecto:
            raise RuntimeError("La fase 2 necesita que la fase 1 haya terminado.")

        limpiar_esquema(self.dialecto)
        emitir(f"Sandbox de {self.dialecto.upper()} limpiado (ejecucion repetible).", "info")

        ejecutar_esquema_sql(self.sql_corregido, self.dialecto)
        emitir(f"Esquema desplegado en {self.dialecto.upper()}.", "ok")

        esquema = inspeccionar_esquema(self.dialecto)
        if not esquema["tablas"]:
            raise RuntimeError("El script no creo ninguna tabla: no hay nada que migrar.")

        emitir(
            f"information_schema: {len(esquema['tablas'])} tablas, "
            f"{sum(len(v) for v in esquema['pk'].values())} columnas de PK y "
            f"{len(esquema['relaciones'])} llaves foraneas verificadas.",
            "ok",
        )
        for tabla, columnas in esquema["tablas"].items():
            pk = ", ".join(esquema["pk"].get(tabla, [])) or "-"
            fks = [
                f"{r['columna_fk']}->{r['tabla_padre']}.{r['columna_pk']}"
                for r in esquema["relaciones"] if r["tabla_hija"] == tabla
            ]
            emitir(
                f"  {tabla}: {len(columnas)} columnas · PK({pk})"
                + (f" · FK: {'; '.join(fks)}" if fks else ""),
                "info",
            )

        self.esquema = esquema
        self.resultado["esquema"] = esquema
        self._cerrar_fase(2)
        return esquema

    # -- FASE 3 -------------------------------------------------------------
    def fase_3_poblar(self) -> Dict[str, Any]:
        self._abrir_fase(3)
        emitir = self._emisor_de_fase(3)

        esquema = self.resultado.get("esquema")
        if not esquema:
            raise RuntimeError("La fase 3 necesita que la fase 2 haya terminado.")

        emitir(
            f"Objetivo: EXACTAMENTE {self.registros} registros por tabla "
            f"en {len(esquema['tablas'])} tablas.",
            "info",
        )
        resumen = poblar_tablas(esquema, self.dialecto, self.registros, emitir=emitir)

        datos = extraer_datos_reales(esquema, self.dialecto)
        emitir(
            f"Extraidos {sum(len(f) for f in datos.values())} registros reales "
            f"desde {self.dialecto.upper()} para alimentar los motores NoSQL.",
            "ok",
        )

        self.datos = datos
        self.resultado["poblado"] = resumen
        self._cerrar_fase(3)
        return resumen

    # -- FASES 4, 5, 6 ------------------------------------------------------
    def _fase_nosql(self, numero: int, modulo, clave: str) -> Dict[str, Any]:
        self._abrir_fase(numero)
        emitir = self._emisor_de_fase(numero)

        esquema = self.resultado.get("esquema")
        datos = getattr(self, "datos", None)
        if not esquema or datos is None:
            raise RuntimeError(f"La fase {numero} necesita que la fase 3 haya terminado.")

        resultado = modulo.migrar(esquema, datos, emitir=emitir)
        if resultado.get("justificacion"):
            emitir(f"Justificacion del agente: {resultado['justificacion']}", "info")

        self.resultado[clave] = resultado
        self._cerrar_fase(numero)
        return resultado

    def fase_4_mongodb(self) -> Dict[str, Any]:
        return self._fase_nosql(4, migrador_mongo, "mongodb")

    def fase_5_cassandra(self) -> Dict[str, Any]:
        return self._fase_nosql(5, migrador_cassandra, "cassandra")

    def fase_6_neo4j(self) -> Dict[str, Any]:
        return self._fase_nosql(6, migrador_neo4j, "neo4j")

    # -- Verificacion final -------------------------------------------------
    def verificar(self) -> Dict[str, Any]:
        esquema = self.resultado.get("esquema", {})
        conteo = contar_filas(self.dialecto, list(esquema.get("tablas", {}).keys()))
        verificacion = {
            "sql": {"motor": self.dialecto, "tablas": conteo},
            "mongodb": self.resultado.get("mongodb", {}).get("colecciones", []),
            "cassandra": self.resultado.get("cassandra", {}).get("tablas", []),
            "neo4j": {
                "nodos": self.resultado.get("neo4j", {}).get("total_nodos", 0),
                "relaciones": self.resultado.get("neo4j", {}).get("total_relaciones", 0),
            },
        }
        self.resultado["verificacion_final"] = verificacion
        self.emitir("===== VERIFICACION FINAL (consultando cada motor) =====", "fase")
        for tabla, filas in conteo.items():
            self.emitir(f"  {self.dialecto.upper()} · {tabla}: {filas} filas", "ok")
        return verificacion

    # -- Flujo completo -----------------------------------------------------
    def ejecutar_todo(self) -> Dict[str, Any]:
        self.estado = "corriendo"
        inicio = time.time()
        try:
            self.emitir(
                f"Proveedor de IA: {llm.proveedor_activo()}", "info", 0
            )
            self.fase_1_detectar_y_corregir()
            self.fase_2_materializar()
            self.fase_3_poblar()
            self.fase_4_mongodb()
            self.fase_5_cassandra()
            self.fase_6_neo4j()
            self.verificar()

            self.progreso = 100
            self.estado = "completado"
            self.resultado["duracion_s"] = round(time.time() - inicio, 1)
            self.resultado["proveedor"] = llm.proveedor_activo()
            self.emitir(
                f"PIPELINE COMPLETADO en {self.resultado['duracion_s']} s. "
                f"Los cinco motores quedaron poblados.",
                "ok",
                6,
            )
        except Exception as e:
            self.estado = "error"
            self.error = str(e)
            self.resultado["error"] = str(e)
            self.resultado["traza"] = traceback.format_exc()[-1500:]
            self.emitir(f"ERROR: {e}", "error")
        return self.resultado
