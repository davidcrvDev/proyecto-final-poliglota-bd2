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
    python video/locutar.py
"""

import http.server
import json
import socketserver
import sys
import threading
import webbrowser
from functools import partial
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PUERTO = 8800
PAGINA = f"http://localhost:{PUERTO}/video/locutar/index.html"


def escribir_guion() -> int:
    """Vuelca la tabla del guion a JSON para que la lea la pagina."""
    sys.path.insert(0, str(RAIZ / "video"))
    from guion import GUION  # noqa: E402

    datos = [{"inicio": i, "fin": f, "texto": t} for i, f, t in GUION]
    destino = RAIZ / "video" / "locutar" / "guion.json"
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(datos)


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, formato, *args):
        pass


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    video = RAIZ / "video" / "final" / "demostracion_proyecto_final_BD2.mp4"
    if not video.exists():
        print(f"Falta el video: {video}")
        return 1

    n = escribir_guion()

    socketserver.TCPServer.allow_reuse_address = True
    manejador = partial(Silencioso, directory=str(RAIZ))
    with socketserver.TCPServer(("127.0.0.1", PUERTO), manejador) as servidor:
        print("=" * 66)
        print("  GRABADORA DE VOZ SINCRONIZADA")
        print("=" * 66)
        print(f"  {n} intervenciones cargadas")
        print(f"  Abriendo {PAGINA}")
        print()
        print("  1. Autoriza el microfono cuando el navegador lo pida.")
        print("  2. Pulsa 'Empezar a grabar'. Hay una cuenta atras de 3 segundos.")
        print("  3. Lee la frase grande conforme aparezca.")
        print("  4. Al final, 'Descargar el audio' y dejalo en video/bruto/.")
        print()
        print("  Para cerrar el servidor: Ctrl+C en esta ventana.")
        print("=" * 66)

        threading.Timer(1.0, lambda: webbrowser.open(PAGINA)).start()
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            print("\nServidor cerrado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
