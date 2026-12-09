#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Monta el video de la presentacion a partir de las cinco diapositivas.

Son imagenes fijas a 1920x1080 encadenadas con fundidos cruzados. La duracion
de cada una esta calculada para que quepa su parte del guion sin agobio: no
son cinco tiempos iguales, cada lamina dura lo que necesita.

Requiere que presentacion.py haya generado docs/presentacion/diapositiva_N.png

Uso:
    python video/presentacion_video.py
"""

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LAMINAS = RAIZ / "docs" / "presentacion"
DESTINO = RAIZ / "video" / "final" / "presentacion_proyecto_final_BD2.mp4"

# Segundos en pantalla de cada diapositiva, antes de descontar los fundidos.
# Se reparten segun cuanto hay que contar en cada una, no a partes iguales.
DURACIONES = [18, 30, 27, 27, 22]
FUNDIDO = 0.8


def tiempos() -> list:
    """
    Devuelve, para cada lamina, el intervalo en que se ve ENTERA en el video
    final. Es lo que necesita el guion para saber cuando entra cada frase.

    Con xfade las laminas se solapan durante el fundido, asi que el inicio real
    de la lamina k no es la suma de las anteriores: hay que descontar un
    fundido por cada transicion ya ocurrida.
    """
    n = len(DURACIONES)
    # Mismo calculo que usa la cadena de filtros: el desplazamiento de la
    # transicion i descuenta los i fundidos ya consumidos.
    desplazamientos, acumulado = [], 0.0
    for i in range(1, n):
        acumulado += DURACIONES[i - 1]
        desplazamientos.append(acumulado - i * FUNDIDO)

    total = sum(DURACIONES) - (n - 1) * FUNDIDO
    intervalos = []
    for i in range(n):
        inicio = 0.0 if i == 0 else desplazamientos[i - 1] + FUNDIDO
        fin = total if i == n - 1 else desplazamientos[i]
        intervalos.append((round(inicio, 2), round(fin, 2)))
    return intervalos


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    rutas = [LAMINAS / f"diapositiva_{i}.png" for i in range(1, len(DURACIONES) + 1)]
    faltan = [r.name for r in rutas if not r.exists()]
    if faltan:
        print("Faltan diapositivas: " + ", ".join(faltan))
        print("Generelas con 'python presentacion.py'")
        return 1

    entradas = []
    for ruta, d in zip(rutas, DURACIONES):
        entradas += ["-loop", "1", "-t", str(d), "-i", str(ruta)]

    # Cadena de fundidos cruzados. El desplazamiento de cada uno se acumula
    # restando los fundidos ya consumidos.
    filtros = []
    etiqueta = "[0:v]"
    acumulado = 0.0
    for i in range(1, len(rutas)):
        acumulado += DURACIONES[i - 1]
        desplazamiento = acumulado - i * FUNDIDO
        salida = f"[x{i}]"
        filtros.append(
            f"{etiqueta}[{i}:v]xfade=transition=fade:duration={FUNDIDO}:"
            f"offset={desplazamiento:.2f}{salida}"
        )
        etiqueta = salida

    total = sum(DURACIONES) - (len(rutas) - 1) * FUNDIDO
    filtros.append(
        f"{etiqueta}fps=30,format=yuv420p,"
        f"fade=t=in:st=0:d=0.7,fade=t=out:st={total - 0.9:.2f}:d=0.9[v]"
    )

    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    comando = (
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        + entradas
        + ["-filter_complex", ";".join(filtros), "-map", "[v]",
           "-c:v", "libx264", "-preset", "slow", "-crf", "20",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(DESTINO)]
    )

    print(f"Montando {len(rutas)} diapositivas -> {total:.1f} s")
    subprocess.run(comando, check=True)

    mb = DESTINO.stat().st_size / 1024 / 1024
    print(f"Video de la presentacion: {DESTINO}")
    print(f"  {int(total // 60)}:{total % 60:04.1f}   {mb:.1f} MB")
    print()
    print("  Lamina   Se ve entera")
    for i, (a, b) in enumerate(tiempos(), 1):
        print(f"    {i}      {a:6.1f} s  ->  {b:6.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
