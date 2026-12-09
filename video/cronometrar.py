#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Mide los tiempos EXACTOS en que cambia lo que se muestra en el video.

Para que el guion de voz sirva de verdad hay que saber el segundo preciso en
que entra cada rotulo, no una estimacion. Esto lo detecta mirando los propios
fotogramas:

  * Bloques 1 y 2: se recorta la franja del rotulo (abajo a la izquierda) y se
    compara cada muestra con la anterior. Un salto grande = cambio de rotulo.
  * Bloque 3: no hay rotulo flotante, sino encabezados que imprime la consola,
    asi que se mira el fotograma completo.

Uso:
    python video/cronometrar.py
"""

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VIDEO = RAIZ / "video" / "final" / "demostracion_proyecto_final_BD2.mp4"

MUESTRAS_POR_SEGUNDO = 4
ANCHO_MUESTRA, ALTO_MUESTRA = 80, 24

# Region del rotulo dentro del fotograma de 1280x720
ROTULO = "crop=840:56:14:650"
COMPLETO = "crop=1280:600:0:40"

# Donde empieza cada bloque, en segundos (se calcula al montar)
INICIO_BLOQUE_2 = 145.0
INICIO_BLOQUE_3 = 212.2


def muestrear(recorte: str, desde: float, hasta: float):
    """Devuelve [(segundo, bytes_en_gris)] del recorte indicado."""
    ancho, alto = ANCHO_MUESTRA, ALTO_MUESTRA
    comando = [
        "ffmpeg", "-v", "error",
        "-ss", str(desde), "-to", str(hasta), "-i", str(VIDEO),
        "-vf", f"{recorte},scale={ancho}:{alto},format=gray,fps={MUESTRAS_POR_SEGUNDO}",
        "-f", "rawvideo", "-",
    ]
    crudo = subprocess.run(comando, capture_output=True, check=True).stdout
    tam = ancho * alto
    return [
        (desde + i / MUESTRAS_POR_SEGUNDO, crudo[i * tam:(i + 1) * tam])
        for i in range(len(crudo) // tam)
    ]


def diferencia(a: bytes, b: bytes) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def cambios(muestras, umbral: float, separacion: float = 1.5):
    """Momentos en que la imagen cambia de forma notable."""
    puntos = []
    for i in range(1, len(muestras)):
        d = diferencia(muestras[i - 1][1], muestras[i][1])
        if d >= umbral:
            t = muestras[i][0]
            if not puntos or t - puntos[-1] >= separacion:
                puntos.append(t)
    return puntos


def mmss(s: float) -> str:
    return f"{int(s // 60)}:{s % 60:05.2f}"


def main() -> int:
    if not VIDEO.exists():
        print(f"No existe {VIDEO}")
        return 1

    print(f"Analizando {VIDEO.name}\n")

    print("=== BLOQUES 1 y 2 · cambios de rotulo ===")
    m = muestrear(ROTULO, 0, INICIO_BLOQUE_3)
    for t in cambios(m, umbral=6.0):
        print(f"  {mmss(t):>8s}   ({t:6.2f} s)")

    print("\n=== BLOQUE 3 · cambios de pantalla en la terminal ===")
    m3 = muestrear(COMPLETO, INICIO_BLOQUE_3, 10_000)
    for t in cambios(m3, umbral=4.0, separacion=2.5):
        print(f"  {mmss(t):>8s}   ({t:6.2f} s)")

    return 0


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
