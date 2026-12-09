#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Pega la voz grabada al video.

La pagina de locutar.py guarda el audio con el desfase medido en el nombre
(por ejemplo voz_desfase142ms.webm): son los milisegundos que el video tardo en
arrancar DESPUES del microfono. Aqui se recortan esos milisegundos del
principio del audio y con eso queda alineado al fotograma.

Ademas se normaliza el volumen a -16 LUFS, que es el estandar para voz: evita
que se oiga demasiado bajo o que sature, sin tocar nada a mano.

Uso:
    python video/poner_voz.py                      busca el audio mas reciente
    python video/poner_voz.py mi_audio.webm        uno concreto
    python video/poner_voz.py mi_audio.webm --desfase 250
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BRUTO = RAIZ / "video" / "bruto"
LIMPIO = RAIZ / "video" / "final" / "demostracion_proyecto_final_BD2.mp4"
DESTINO = RAIZ / "video" / "final" / "demostracion_CON_VOZ.mp4"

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


def buscar_audio() -> Path | None:
    candidatos = sorted(
        list(BRUTO.glob("voz*.webm")) + list(BRUTO.glob("voz*.mp3"))
        + list(BRUTO.glob("voz*.m4a")) + list(BRUTO.glob("voz*.wav")),
        key=lambda p: p.stat().st_mtime,
    )
    return candidatos[-1] if candidatos else None


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Pega la voz grabada al video.")
    parser.add_argument("audio", nargs="?", help="Archivo de audio (por defecto, el mas reciente de video/bruto)")
    parser.add_argument("--desfase", type=int, help="Milisegundos a recortar del inicio del audio")
    parser.add_argument("--sin-normalizar", action="store_true", help="No ajustar el volumen")
    args = parser.parse_args()

    if not LIMPIO.exists():
        print(f"Falta el video sin voz: {LIMPIO}")
        return 1

    audio = Path(args.audio) if args.audio else buscar_audio()
    if audio and not audio.is_absolute():
        audio = (BRUTO / audio.name) if (BRUTO / audio.name).exists() else audio.resolve()
    if not audio or not audio.exists():
        print("No se encontro ningun audio.")
        print(f"Graba con 'python video/locutar.py' y deja el archivo en {BRUTO}")
        return 1

    desfase = args.desfase
    if desfase is None:
        encontrado = re.search(r"desfase(-?\d+)ms", audio.name)
        desfase = int(encontrado.group(1)) if encontrado else 0

    dur_video = duracion(LIMPIO)
    dur_audio = duracion(audio)

    print(f"Video : {LIMPIO.name}  ({dur_video:.1f} s)")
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
        "-i", str(LIMPIO),
        "-ss", f"{desfase / 1000:.3f}", "-i", str(audio),
        "-filter_complex", f"[1:a]{','.join(filtros)}[a]",
        "-map", "0:v", "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart",
        str(DESTINO),
    ]
    print("Pegando y normalizando...")
    subprocess.run(comando, check=True)

    final = duracion(DESTINO)
    mb = DESTINO.stat().st_size / 1024 / 1024
    print()
    print(f"Listo: {DESTINO}")
    print(f"  {int(final // 60)}:{final % 60:04.1f}   {mb:.1f} MB   video + voz")
    if abs(final - dur_video) > 0.5:
        print(f"  AVISO: dura {final - dur_video:+.1f} s respecto al video sin voz.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
