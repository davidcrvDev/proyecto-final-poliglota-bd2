#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Convierte el informe tecnico de Markdown a PDF.

La guia acepta el informe "en PDF o Markdown", asi que el .md ya cumple. Esto
genera ademas el PDF, que presenta mejor y se puede imprimir.

Como funciona: se convierte el Markdown a HTML, se le aplica una hoja de
estilos pensada para papel, y se imprime con Chromium a traves de Playwright.
No hace falta LaTeX ni Word.

Uso:
    python informe_pdf.py
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ORIGEN = RAIZ / "docs" / "informe_tecnico.md"
DESTINO = RAIZ / "docs" / "informe_tecnico.pdf"

ESTILO = """
@page { size: A4; margin: 18mm 15mm 16mm; }
* { box-sizing: border-box; }
body {
  font: 10.5pt/1.55 "Segoe UI", system-ui, sans-serif;
  color: #1b2330; margin: 0;
}
h1 {
  font-size: 23pt; color: #0f3c6e; margin: 0 0 4pt;
  border-bottom: 2.5pt solid #4da3ff; padding-bottom: 7pt;
}
h2 {
  font-size: 15pt; color: #0f3c6e; margin: 20pt 0 8pt;
  border-bottom: .6pt solid #c3d2e4; padding-bottom: 4pt;
  page-break-after: avoid;
}
h3 {
  font-size: 11.5pt; color: #2c5d94; margin: 14pt 0 5pt;
  page-break-after: avoid;
}
p { margin: 0 0 7pt; }
strong { color: #0f2238; }

blockquote {
  margin: 9pt 0; padding: 7pt 13pt;
  border-left: 3pt solid #4da3ff; background: #f2f7fd;
  color: #44566e; font-size: 10pt;
}

table {
  border-collapse: collapse; width: 100%;
  margin: 8pt 0 13pt; font-size: 9.5pt;
  page-break-inside: avoid;
}
th, td { border: .6pt solid #ccd8e6; padding: 4.5pt 7pt; text-align: left; }
th { background: #eaf2fb; color: #0f3c6e; font-weight: 700; }
tr:nth-child(even) td { background: #fafcfe; }

code {
  font-family: Consolas, "Cascadia Mono", monospace;
  font-size: 9pt; background: #eef3f9; color: #194272;
  padding: 1pt 4pt; border-radius: 3pt;
}
pre {
  background: #f5f8fc; border: .6pt solid #d6e2ef; border-left: 3pt solid #4da3ff;
  border-radius: 4pt; padding: 8pt 11pt; overflow-x: auto;
  font-size: 8.8pt; line-height: 1.45; page-break-inside: avoid;
}
pre code { background: none; padding: 0; }

img {
  max-width: 100%; height: auto; display: block;
  margin: 7pt auto 14pt; border: .6pt solid #c3d2e4; border-radius: 4pt;
  page-break-inside: avoid;
}
hr { border: 0; border-top: .6pt solid #d6e2ef; margin: 16pt 0; }
a { color: #1a5fa8; text-decoration: none; }
"""


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    if not ORIGEN.exists():
        print(f"Falta el informe: {ORIGEN}")
        print("Generelo con 'python evidencias.py'")
        return 1

    try:
        import markdown
    except ImportError:
        print("Falta la libreria 'markdown'.  Instalela con:  pip install markdown")
        return 1

    from playwright.sync_api import sync_playwright

    cuerpo = markdown.markdown(
        ORIGEN.read_text(encoding="utf-8"),
        extensions=["tables", "fenced_code", "sane_lists"],
    )
    html = (
        f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
        f"<style>{ESTILO}</style></head><body>{cuerpo}</body></html>"
    )

    temporal = RAIZ / "docs" / "_informe_temporal.html"
    temporal.write_text(html, encoding="utf-8")

    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch()
            pagina = navegador.new_page()
            # Las imagenes son locales: hay que servirlas desde el mismo sitio
            pagina.goto(temporal.as_uri(), wait_until="networkidle")
            pagina.pdf(
                path=str(DESTINO),
                format="A4",
                print_background=True,
                margin={"top": "18mm", "bottom": "16mm", "left": "15mm", "right": "15mm"},
            )
            navegador.close()
    finally:
        temporal.unlink(missing_ok=True)

    mb = DESTINO.stat().st_size / 1024 / 1024
    print(f"Informe en PDF: {DESTINO}  ({mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
