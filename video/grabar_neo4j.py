#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
BLOQUE B del video — el grafo en Neo4j Browser.

Neo4j Browser es una aplicacion web, asi que se graba con la misma tecnica que
la interfaz del proyecto: video nativo de Playwright, nitido y sin depender del
monitor.

Uso:
    python video/grabar_neo4j.py
"""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "video" / "bruto"
URL = "http://localhost:7474/"
ANCHO, ALTO = 1280, 720

USUARIO = os.getenv("NEO4J_USER", "neo4j")
CLAVE = os.getenv("NEO4J_PASSWORD", "proyectobd2")

CONSULTA = "MATCH (n)-[r]->(m) RETURN n, r, m"

ROTULO_JS = """
(texto) => {
  let r = document.getElementById('__rotulo');
  if (!r) {
    r = document.createElement('div');
    r.id = '__rotulo';
    r.style.cssText = [
      'position:fixed','left:18px','bottom:18px','z-index:2147483647',
      'background:rgba(10,14,22,.95)','color:#dbe3f0',
      'border:1px solid #4da3ff','border-left:4px solid #4da3ff',
      'border-radius:8px','padding:10px 16px',
      'font:600 15px/1.35 Segoe UI,system-ui,sans-serif',
      'max-width:62%','box-shadow:0 8px 28px rgba(0,0,0,.55)',
      'pointer-events:none'
    ].join(';');
    document.body.appendChild(r);
  }
  r.textContent = texto;
  r.style.opacity = texto ? '1' : '0';
}
"""


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        navegador = p.chromium.launch(args=["--force-color-profile=srgb"])
        contexto = navegador.new_context(
            viewport={"width": ANCHO, "height": ALTO},
            record_video_dir=str(SALIDA),
            record_video_size={"width": ANCHO, "height": ALTO},
            locale="es-CO",
        )
        pagina = contexto.new_page()

        def rotulo(t: str) -> None:
            try:
                pagina.evaluate(ROTULO_JS, t)
            except Exception:
                pass

        def pausa(ms: int) -> None:
            pagina.wait_for_timeout(ms)

        pagina.goto(URL, wait_until="networkidle")
        pagina.wait_for_selector('input[name="password"]', timeout=30000)
        pausa(1500)

        rotulo("Neo4j Browser · verificación visual del grafo")
        pausa(3000)

        rotulo("Nos conectamos a la instancia que corre en Docker")
        pagina.fill('input[name="username"]', USUARIO)
        pausa(400)
        pagina.type('input[name="password"]', CLAVE, delay=110)
        pausa(1200)
        pagina.click('[data-testid="connection-form-submit"]')

        # Espera a que el editor quede disponible tras conectar
        pagina.wait_for_selector('[data-testid="main-editor"]', timeout=45000)
        pausa(4000)

        # Despeja la pantalla: el aviso emergente de Neo4j y la barra lateral
        # roban sitio al grafo, que es lo que interesa ver.
        #
        # El aviso "Graph styling has moved!" se monta en un portal flotante que
        # sigue capturando los clics aunque se cierre con el boton. Se elimina
        # del DOM directamente, que es lo unico que lo quita del todo.
        def despejar() -> None:
            pagina.evaluate(
                "() => document.querySelectorAll('[data-floating-ui-portal]')"
                ".forEach(e => e.remove())"
            )

        try:
            boton = pagina.get_by_role("button", name="Got it")
            if boton.count():
                boton.first.click()
                pausa(600)
        except Exception:
            pass
        pagina.keyboard.press("Escape")
        pausa(400)
        despejar()
        pausa(400)

        try:
            pagina.click('[aria-label="Collapse Sidebar"]', timeout=4000)
            pausa(1000)
        except Exception:
            pass
        despejar()

        rotulo("Conectado. Pedimos el grafo completo.")
        pausa(2500)

        # Escribe la consulta en el editor
        pagina.click('[data-testid="main-editor"]', force=True)
        pausa(600)
        pagina.keyboard.press("Control+A")
        pagina.keyboard.press("Delete")
        pagina.keyboard.type(CONSULTA, delay=55)
        pausa(2200)

        rotulo("MATCH (n)-[r]->(m) RETURN n, r, m")
        pausa(2000)
        pagina.keyboard.press("Control+Enter")

        pausa(6000)

        # Mejoras de encuadre, todas opcionales: si alguna no funciona el video
        # sigue siendo valido, solo con el grafo algo mas pequeno.
        try:
            # Quita los marcos de bienvenida para que el resultado ocupe todo
            pagina.evaluate("""
                () => document.querySelectorAll('[data-testid="frame"]').forEach((f, i) => {
                    const t = (f.innerText || '');
                    if (t.includes(':welcome') || t.includes(':connect')) f.remove();
                })
            """)
            pausa(600)
        except Exception:
            pass
        try:
            # Pliega la barra lateral izquierda: son ~400 px mas para el grafo
            pagina.click('[aria-label="Collapse Sidebar"]', force=True, timeout=3000)
            pausa(1200)
        except Exception:
            pass

        pausa(2500)
        rotulo("Cada entidad del modelo relacional es un nodo con su etiqueta")
        pausa(8000)
        rotulo("Y cada llave foránea es una relación dirigida: Cita → Mascota → Dueño")
        pausa(9000)
        rotulo("El mismo dato que está en PostgreSQL, ahora navegable como grafo")
        pausa(8000)
        rotulo("")
        pausa(1500)

        video = pagina.video
        contexto.close()
        navegador.close()

        destino = SALIDA / "bloque_b_neo4j.webm"
        if destino.exists():
            destino.unlink()
        Path(video.path()).rename(destino)
        print(f"Bloque B grabado: {destino}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
