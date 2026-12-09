#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Montaje final del video de sustentacion.

Une los tres bloques grabados en un solo MP4 de 1280x720:

    bloque_a_app.webm        la aplicacion, flujo completo de 6 fases
    bloque_b_neo4j.webm      Neo4j Browser con el grafo
    bloque_c_terminal.webm   verificacion en los motores

Dos ajustes que importan:

  * Se recorta el arranque de cada bloque. Playwright empieza a grabar al crear
    el contexto, antes de que la pagina pinte nada, asi que los primeros
    segundos son pantalla en blanco. Neo4j Browser tarda unos 8 s en montarse.

  * El bloque A se acelera un 20 %. Sin eso el total pasa de 5 minutos, que es
    el limite que fija la guia. A 1.2x no se nota y entra en 4:38.

Uso:
    python video/montar.py
"""

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BRUTO = RAIZ / "video" / "bruto"
FINAL = RAIZ / "video" / "final" / "demostracion_proyecto_final_BD2.mp4"

# (archivo, recorte inicial, recorte final, factor de velocidad)
#
# El recorte final del bloque 3 quita la cola en la que la consola ya no hace
# nada: el script deja la ventana abierta a proposito unos segundos de mas para
# que la grabacion nunca llegue a captar el escritorio que hay debajo.
BLOQUES = [
    ("bloque_a_app.webm", 0.6, 0.0, 1.20),
    ("bloque_b_neo4j.webm", 8.0, 0.0, 1.0),
    ("bloque_c_terminal.mp4", 5.0, 8.5, 1.0),
]

FUNDIDO_ENTRADA = 0.6
FUNDIDO_SALIDA = 0.9


def duracion(ruta: Path) -> float:
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(ruta)],
        capture_output=True, text=True, check=True,
    )
    return float(salida.stdout.strip())


def main() -> int:
    faltan = [b for b, _, _, _ in BLOQUES if not (BRUTO / b).exists()]
    if faltan:
        print("Faltan bloques por grabar: " + ", ".join(faltan))
        print("Ejecute primero grabar_app.py, grabar_neo4j.py y grabar_terminal.ps1")
        return 1

    total = 0.0
    entradas, filtros, etiquetas = [], [], []
    for i, (archivo, inicio, fin, velocidad) in enumerate(BLOQUES):
        ruta = BRUTO / archivo
        entradas += ["-i", str(ruta)]
        util = duracion(ruta) - inicio - fin
        total += util / velocidad
        pts = f"(PTS-STARTPTS)/{velocidad}" if velocidad != 1.0 else "PTS-STARTPTS"
        corte = f"trim=start={inicio}:end={inicio + util}" if fin else f"trim=start={inicio}"
        filtros.append(
            f"[{i}:v]{corte},setpts={pts},fps=30,"
            f"scale=1280:720:flags=lanczos,setsar=1,format=yuv420p[v{i}]"
        )
        etiquetas.append(f"[v{i}]")

    filtros.append(
        "".join(etiquetas) + f"concat=n={len(BLOQUES)}:v=1:a=0,"
        f"fade=t=in:st=0:d={FUNDIDO_ENTRADA},"
        f"fade=t=out:st={total - FUNDIDO_SALIDA:.2f}:d={FUNDIDO_SALIDA}[v]"
    )

    FINAL.parent.mkdir(parents=True, exist_ok=True)
    comando = (
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        + entradas
        + ["-filter_complex", ";".join(filtros), "-map", "[v]",
           "-c:v", "libx264", "-preset", "slow", "-crf", "20",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(FINAL)]
    )

    print(f"Montando {len(BLOQUES)} bloques -> {total/60:.2f} min...")
    subprocess.run(comando, check=True)

    real = duracion(FINAL)
    mb = FINAL.stat().st_size / 1024 / 1024
    print(f"Video final: {FINAL}")
    print(f"  duracion: {int(real // 60)}:{int(real % 60):02d}   tamano: {mb:.1f} MB")
    if not 180 <= real <= 300:
        print("  AVISO: la guia pide entre 3 y 5 minutos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
