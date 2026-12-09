#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Pega la voz grabada al video.

La pagina de locutar.py guarda el audio con la pieza y el desfase en el nombre
(por ejemplo voz_presentacion_desfase142ms.webm): son los milisegundos que el
video tardo en arrancar DESPUES del microfono. Aqui se recortan esos
milisegundos del principio del audio y con eso queda alineado al fotograma.

Ademas se normaliza el volumen a -16 LUFS, que es el estandar para voz: evita
que se oiga demasiado bajo o que sature, sin tocar nada a mano.

Uso:
    python video/poner_voz.py                            la demostracion
    python video/poner_voz.py --pieza presentacion       las diapositivas
    python video/poner_voz.py mi_audio.webm --desfase 250
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ / "video") not in sys.path:
    sys.path.insert(0, str(RAIZ / "video"))

from piezas import PIEZAS, obtener  # noqa: E402

BRUTO = RAIZ / "video" / "bruto"

# Nivel de referencia para voz hablada (EBU R128)
LUFS = -16
PICO_MAXIMO = -1.5


def duracion(ruta: Path) -> float:
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(ruta)],
        capture_output=True, text=True, check=True,
    )
    return float(salida.stdout.strip())


def buscar_audio(nombre: str) -> Path | None:
    """
    El audio de esta pieza, el mas reciente.

    Se prefiere el que lleve el nombre de la pieza; si no hay ninguno asi, se
    acepta cualquier 'voz*' por si el archivo se renombro a mano.
    """
    patrones = [f"voz_{nombre}*", "voz*"]
    for patron in patrones:
        candidatos = [
            r for ext in ("webm", "mp3", "m4a", "wav", "ogg")
            for r in BRUTO.glob(f"{patron}.{ext}")
        ]
        if candidatos:
            return max(candidatos, key=lambda p: p.stat().st_mtime)
    return None


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Pega la voz grabada al video.")
    parser.add_argument("audio", nargs="?", help="Archivo de audio (por defecto, el mas reciente)")
    parser.add_argument("--pieza", choices=list(PIEZAS), default="demo")
    parser.add_argument("--desfase", type=int, help="Milisegundos a recortar del inicio del audio")
    parser.add_argument("--sin-normalizar", action="store_true", help="No ajustar el volumen")
    args = parser.parse_args()

    pieza = obtener(args.pieza)
    limpio, destino = pieza["video"], pieza["con_voz"]

    if not limpio.exists():
        print(f"Falta el video sin voz: {limpio}")
        return 1

    audio = Path(args.audio) if args.audio else buscar_audio(args.pieza)
    if audio and not audio.is_absolute():
        audio = (BRUTO / audio.name) if (BRUTO / audio.name).exists() else audio.resolve()
    if not audio or not audio.exists():
        print(f"No se encontro audio para la pieza '{args.pieza}'.")
        print(f"Grabalo con 'python video/locutar.py --pieza {args.pieza}' "
              f"y deja el archivo en {BRUTO}")
        return 1

    desfase = args.desfase
    if desfase is None:
        encontrado = re.search(r"desfase(-?\d+)ms", audio.name)
        desfase = int(encontrado.group(1)) if encontrado else 0

    if args.pieza not in audio.name and not args.audio:
        print(f"  AVISO: '{audio.name}' no menciona la pieza '{args.pieza}'. "
              f"Comprueba que sea el audio correcto.")

    dur_video = duracion(limpio)
    dur_audio = duracion(audio)

    print(f"Pieza : {pieza['titulo']}")
    print(f"Video : {limpio.name}  ({dur_video:.1f} s)")
    print(f"Audio : {audio.name}  ({dur_audio:.1f} s)")
    print(f"Recorte del inicio del audio: {desfase} ms")

    util = dur_audio - desfase / 1000
    if util < dur_video - 5:
        print(f"  AVISO: el audio se queda {dur_video - util:.1f} s corto. "
              f"El final del video quedara en silencio.")

    filtros = ["apad"]                       # rellena con silencio si falta
    if not args.sin_normalizar:
        filtros.insert(0, f"loudnorm=I={LUFS}:TP={PICO_MAXIMO}:LRA=11")

    comando = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(limpio),
        "-ss", f"{desfase / 1000:.3f}", "-i", str(audio),
        "-filter_complex", f"[1:a]{','.join(filtros)}[a]",
        "-map", "0:v", "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart",
        str(destino),
    ]
    print("Pegando y normalizando...")
    subprocess.run(comando, check=True)

    final = duracion(destino)
    mb = destino.stat().st_size / 1024 / 1024
    print()
    print(f"Listo: {destino}")
    print(f"  {int(final // 60)}:{final % 60:04.1f}   {mb:.1f} MB   video + voz")
    if abs(final - dur_video) > 0.5:
        print(f"  AVISO: dura {final - dur_video:+.1f} s respecto al video sin voz.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
