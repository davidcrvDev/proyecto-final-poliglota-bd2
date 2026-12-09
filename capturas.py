#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Genera las capturas de pantalla que exige el informe tecnico.

Las de la aplicacion y las de Neo4j Browser se toman con Playwright: son PNG
sin compresion, nitidos, y salen siempre igual sin depender del monitor.

Para que las pestanas del visor de auditoria tengan contenido hace falta una
corrida completa, asi que el script lanza el pipeline y espera a que termine
antes de fotografiar. Son unos 3 minutos.

Las capturas de terminal las hace capturas_terminal.ps1, que si necesita la
pantalla.

Uso:
    python capturas.py
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "docs" / "capturas"
APP = "http://localhost:8000/"
NEO4J = "http://localhost:7474/"
ANCHO, ALTO = 1440, 900

EJEMPLO = "postgres_con_errores.sql"
REGISTROS = "5"


def capturar_app() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        navegador = p.chromium.launch(args=["--force-color-profile=srgb"])
        contexto = navegador.new_context(
            viewport={"width": ANCHO, "height": ALTO},
            device_scale_factor=2,          # el doble de pixeles: se lee nitido al imprimir
            locale="es-CO",
        )
        pagina = contexto.new_page()

        pagina.goto(APP, wait_until="networkidle")
        pagina.wait_for_timeout(2500)

        pagina.select_option("#ejemplos", EJEMPLO)
        pagina.wait_for_function(
            "document.querySelector('#sqlOriginal').value.length > 100", timeout=15000
        )
        pagina.fill("#registros", REGISTROS)
        pagina.wait_for_timeout(800)
        pagina.click("#btnEjecutar")

        print("  pipeline lanzado, esperando a que termine...")
        # Mientras corre se toma la foto de la consola en movimiento
        pagina.wait_for_timeout(25000)
        pagina.screenshot(path=str(SALIDA / "01_interfaz_ejecutando.png"), full_page=True)
        print("  01_interfaz_ejecutando.png")

        for _ in range(90):
            if "Completado" in pagina.inner_text("#faseActual"):
                break
            if "error" in pagina.inner_text("#faseActual").lower():
                print("  AVISO: el pipeline termino con error")
                break
            pagina.wait_for_timeout(4000)

        pagina.wait_for_timeout(2500)

        pestanas = [
            ("deteccion", "02_deteccion.png"),
            ("sql", "03_sql_corregido.png"),
            ("esquema", "04_esquema.png"),
            ("poblado", "05_conteo_exacto.png"),
            ("nosql", "06_nosql.png"),
        ]
        for vista, archivo in pestanas:
            pagina.click(f'.pestana[data-vista="{vista}"]')
            pagina.wait_for_timeout(1200)
            pagina.screenshot(path=str(SALIDA / archivo), full_page=True)
            print(f"  {archivo}")

        contexto.close()
        navegador.close()


def capturar_neo4j() -> None:
    with sync_playwright() as p:
        navegador = p.chromium.launch(args=["--force-color-profile=srgb"])
        contexto = navegador.new_context(
            viewport={"width": ANCHO, "height": ALTO}, device_scale_factor=2
        )
        pagina = contexto.new_page()

        pagina.goto(NEO4J, wait_until="networkidle")
        pagina.wait_for_selector('input[name="password"]', timeout=30000)
        pagina.fill('input[name="username"]', "neo4j")
        pagina.fill('input[name="password"]', "proyectobd2")
        pagina.click('[data-testid="connection-form-submit"]')
        pagina.wait_for_selector('[data-testid="main-editor"]', timeout=45000)
        pagina.wait_for_timeout(4000)

        # El aviso emergente se monta en un portal flotante y tapa el editor
        try:
            boton = pagina.get_by_role("button", name="Got it")
            if boton.count():
                boton.first.click()
        except Exception:
            pass
        pagina.keyboard.press("Escape")
        pagina.evaluate(
            "() => document.querySelectorAll('[data-floating-ui-portal]')"
            ".forEach(e => e.remove())"
        )
        pagina.wait_for_timeout(600)

        pagina.click('[data-testid="main-editor"]', force=True)
        pagina.keyboard.press("Control+A")
        pagina.keyboard.press("Delete")
        pagina.keyboard.type("MATCH (n)-[r]->(m) RETURN n, r, m")
        pagina.keyboard.press("Control+Enter")
        pagina.wait_for_timeout(9000)

        pagina.screenshot(path=str(SALIDA / "10_neo4j_grafo.png"))
        print("  10_neo4j_grafo.png")

        contexto.close()
        navegador.close()


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    print("Capturas de la aplicacion (lanza una corrida completa, ~3 min)")
    capturar_app()
    print("\nCaptura del grafo en Neo4j Browser")
    capturar_neo4j()

    print(f"\nListas en {SALIDA}")
    print("Faltan las de terminal: ejecute  .\\capturas_terminal.ps1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
