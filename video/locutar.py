#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Abre la grabadora de voz sincronizada.

Levanta un servidor local y abre la pagina que reproduce el video, muestra la
frase que toca leer y graba el microfono. Como el microfono y el video arrancan
a la vez, el audio queda alineado solo: no hay que cuadrar nada despues.

Por que un servidor y no abrir el HTML a pelo: el navegador solo da acceso al
microfono en un contexto seguro, y file:// no lo es. http://localhost si.

Uso:
    python video/locutar.py                        la demostracion
    python video/locutar.py --pieza presentacion   las diapositivas
"""

import argparse
import http.server
import json
import socketserver
import sys
import threading
import webbrowser
from functools import partial
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ / "video") not in sys.path:
    sys.path.insert(0, str(RAIZ / "video"))

from piezas import PIEZAS, obtener  # noqa: E402

PUERTO = 8800
PAGINA = f"http://localhost:{PUERTO}/video/locutar/index.html"


def escribir_pieza(nombre: str) -> dict:
    """Vuelca la pieza elegida a JSON para que la lea la pagina."""
    pieza = obtener(nombre)
    datos = {
        "nombre": nombre,
        "titulo": pieza["titulo"],
        "video": "/" + pieza["video"].relative_to(RAIZ).as_posix(),
        "guion": [{"inicio": i, "fin": f, "texto": t} for i, f, t in pieza["guion"]],
    }
    destino = RAIZ / "video" / "locutar" / "pieza.json"
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    return pieza


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, formato, *args):
        pass


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Grabadora de voz sincronizada.")
    parser.add_argument("--pieza", choices=list(PIEZAS), default="demo")
    args = parser.parse_args()

    pieza = escribir_pieza(args.pieza)
    if not pieza["video"].exists():
        print(f"Falta el video: {pieza['video']}")
        return 1

    socketserver.TCPServer.allow_reuse_address = True
    manejador = partial(Silencioso, directory=str(RAIZ))
    with socketserver.TCPServer(("127.0.0.1", PUERTO), manejador) as servidor:
        print("=" * 68)
        print(f"  GRABADORA DE VOZ · {pieza['titulo'].upper()}")
        print("=" * 68)
        print(f"  {len(pieza['guion'])} intervenciones · {pieza['video'].name}")
        print(f"  Abriendo {PAGINA}")
        print()
        print("  1. Autoriza el microfono cuando el navegador lo pida.")
        print("  2. Pulsa 'Empezar a grabar'. Hay una cuenta atras de 3 segundos.")
        print("  3. Lee la frase grande conforme aparezca.")
        print("  4. Al final, 'Descargar el audio' y dejalo en video/bruto/.")
        print()
        print(f"  Luego:  python video/poner_voz.py --pieza {args.pieza}")
        print("  Para cerrar el servidor: Ctrl+C en esta ventana.")
        print("=" * 68)

        threading.Timer(1.0, lambda: webbrowser.open(PAGINA)).start()
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            print("\nServidor cerrado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
