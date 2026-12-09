#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Une las dos piezas locutadas en un solo video.

Orden: primero la presentacion (el contexto), despues la demostracion (la
prueba). Es el orden natural de una sustentacion.

Dos decisiones del montaje:

  * Se saca a 1280x720, no a 1080p. La presentacion baja de resolucion pero su
    texto es grande y aguanta; ampliar la demostracion, en cambio, emborronaria
    la consola y las tablas, que es justo lo que hay que poder leer.

  * No se anade transicion. No hace falta: la presentacion ya termina con un
    fundido a negro y la demostracion ya empieza con un fundido desde negro,
    asi que el empalme sale limpio por si solo.

Los archivos originales no se tocan: esto escribe uno nuevo.

Uso:
    python video/unir.py
    python video/unir.py --orden demo presentacion
"""

import argparse
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ / "video") not in sys.path:
    sys.path.insert(0, str(RAIZ / "video"))

from piezas import PIEZAS, obtener  # noqa: E402

DESTINO = RAIZ / "video" / "final" / "completo_CON_VOZ.mp4"
ANCHO, ALTO = 1280, 720


def duracion(ruta: Path) -> float:
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(ruta)],
        capture_output=True, text=True, check=True,
    )
    return float(salida.stdout.strip())


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Une las piezas locutadas.")
    parser.add_argument("--orden", nargs="+", choices=list(PIEZAS),
                        default=["presentacion", "demo"],
                        help="Orden de las piezas (por defecto: presentacion demo)")
    args = parser.parse_args()

    piezas = [obtener(n) for n in args.orden]
    faltan = [p["con_voz"].name for p in piezas if not p["con_voz"].exists()]
    if faltan:
        print("Faltan piezas locutadas: " + ", ".join(faltan))
        print("Grabalas con 'python video/locutar.py --pieza <nombre>' "
              "y pegalas con 'python video/poner_voz.py --pieza <nombre>'")
        return 1

    entradas, filtros, etiquetas = [], [], []
    total = 0.0
    print("Uniendo:")
    for i, (nombre, pieza) in enumerate(zip(args.orden, piezas)):
        d = duracion(pieza["con_voz"])
        print(f"  {i+1}. {pieza['titulo']:34s} {int(d // 60)}:{d % 60:04.1f}   "
              f"[empieza en {int(total // 60)}:{total % 60:04.1f}]")
        total += d
        entradas += ["-i", str(pieza["con_voz"])]
        filtros.append(
            f"[{i}:v]scale={ANCHO}:{ALTO}:flags=lanczos:force_original_aspect_ratio=decrease,"
            f"pad={ANCHO}:{ALTO}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"fps=30,setsar=1,format=yuv420p[v{i}]"
        )
        # El audio se reencuadra al mismo formato para que concat no proteste
        filtros.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=mono[a{i}]")
        etiquetas.append(f"[v{i}][a{i}]")

    filtros.append("".join(etiquetas) + f"concat=n={len(piezas)}:v=1:a=1[v][a]")

    comando = (
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        + entradas
        + ["-filter_complex", ";".join(filtros), "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(DESTINO)]
    )
    print(f"\nTotal previsto: {int(total // 60)}:{total % 60:04.1f}")
    subprocess.run(comando, check=True)

    real = duracion(DESTINO)
    mb = DESTINO.stat().st_size / 1024 / 1024
    print(f"\nListo: {DESTINO}")
    print(f"  {int(real // 60)}:{real % 60:04.1f}   {mb:.1f} MB   {ANCHO}x{ALTO}")
    if real > 300:
        print()
        print("  AVISO: la guia pide que el video demostrativo dure entre 3 y 5 minutos.")
        print("  Este unido los pasa, asi que conviene entregar como 'video demostrativo'")
        print("  la demostracion sola (4:30) y dejar este como material adicional.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
