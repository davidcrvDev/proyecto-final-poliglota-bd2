#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Ejecucion del pipeline por terminal.

La ENTREGA oficial es la interfaz web (la guia prohibe entregas solo-CLI); esto
existe para depurar sin levantar Django y para comprobar la infraestructura.

Uso:
    python cli.py --motores                        comprueba los cinco motores
    python cli.py ejemplos_sql/mysql_con_errores.sql
    python cli.py ejemplos_sql/postgres_valido.sql --registros 10
    python cli.py script.sql --dialecto postgres --fases 1,2
"""

import argparse
import sys

from agentes import llm
from agentes.orquestador import Ejecucion, RangoInvalido
from db.conexiones import estado_motores

COLORES = {
    "info": "", "ok": "\033[92m", "warn": "\033[93m",
    "error": "\033[91m", "fase": "\033[95m",
}
RESET = "\033[0m"


def _imprimir(evento) -> None:
    color = COLORES.get(evento["nivel"], "")
    print(f"{color}[{evento['t']}] {evento['mensaje']}{RESET if color else ''}")


def comprobar_motores() -> int:
    print("Comprobando los cinco motores...\n")
    estado = estado_motores()
    for nombre, info in estado.items():
        marca = "OK  " if info["ok"] else "FALLA"
        print(f"  [{marca}] {nombre:12s} {info['detalle']}")
    print(f"\n  Proveedor de IA: {llm.proveedor_activo()}")
    return 0 if all(m["ok"] for m in estado.values()) else 1


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Pipeline poliglota con agentes de IA.")
    parser.add_argument("archivo", nargs="?", help="Script .sql de entrada")
    parser.add_argument("--registros", type=int, default=5, help="Registros por tabla (1-50)")
    parser.add_argument("--dialecto", choices=["mysql", "postgres"], help="Forzar el motor de origen")
    parser.add_argument("--fases", help="Fases a ejecutar, por ejemplo 1,2,3")
    parser.add_argument("--motores", action="store_true", help="Solo comprobar la infraestructura")
    args = parser.parse_args()

    if args.motores:
        return comprobar_motores()

    if not args.archivo:
        parser.print_help()
        return 1

    try:
        with open(args.archivo, encoding="utf-8") as f:
            sql = f.read()
    except OSError as e:
        print(f"No se pudo leer el archivo: {e}")
        return 1

    try:
        ejecucion = Ejecucion(
            sql_original=sql,
            registros=args.registros,
            nombre_origen=args.archivo,
            dialecto_forzado=args.dialecto,
            escuchador=_imprimir,
        )
    except RangoInvalido as e:
        print(f"Error: {e}")
        return 1

    if args.fases:
        metodos = {
            1: ejecucion.fase_1_detectar_y_corregir,
            2: ejecucion.fase_2_materializar,
            3: ejecucion.fase_3_poblar,
            4: ejecucion.fase_4_mongodb,
            5: ejecucion.fase_5_cassandra,
            6: ejecucion.fase_6_neo4j,
        }
        for numero in sorted(int(f) for f in args.fases.split(",")):
            metodos[numero]()
        return 0

    resultado = ejecucion.ejecutar_todo()
    return 0 if ejecucion.estado == "completado" else 1


if __name__ == "__main__":
    sys.exit(main())
