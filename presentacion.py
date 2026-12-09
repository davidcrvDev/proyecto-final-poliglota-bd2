#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Genera la presentacion de sustentacion: cinco diapositivas, casi sin texto.

Como se hace: cada diapositiva se maqueta en HTML/CSS a 1920x1080, se fotografia
con Playwright y se monta en un .pptx a pantalla completa. Asi se tiene control
total del diseno, que con las formas nativas de PowerPoint seria mucho mas
trabajo y quedaria peor.

Salida:
    docs/presentacion_sustentacion.pptx
    docs/presentacion_sustentacion.pdf
    docs/presentacion/diapositiva_N.png

Uso:
    python presentacion.py
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "docs" / "presentacion"
PPTX = RAIZ / "docs" / "presentacion_sustentacion.pptx"
PDF = RAIZ / "docs" / "presentacion_sustentacion.pdf"
ANCHO, ALTO = 1920, 1080

ESTILO = """
:root{
  --fondo:#0d1320; --panel:#161f33; --borde:#2a3850; --texto:#e6edf8;
  --tenue:#8da0bd; --azul:#4da3ff; --verde:#3fcf8e; --morado:#b490ff;
  --ambar:#f0b429; --rojo:#ff6b6b;
}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--fondo);font-family:"Segoe UI",system-ui,sans-serif;color:var(--texto)}
.d{width:1920px;height:1080px;position:relative;overflow:hidden;
   background:radial-gradient(1400px 800px at 50% -10%,#1b2744 0%,#0d1320 60%);
   display:flex;flex-direction:column;justify-content:center;padding:92px 110px}
.d::after{content:"";position:absolute;left:0;right:0;bottom:0;height:7px;
   background:linear-gradient(90deg,var(--azul),var(--morado),var(--verde))}
.pie{position:absolute;bottom:40px;left:110px;right:110px;display:flex;
   justify-content:space-between;color:#5d6f8c;font-size:21px;letter-spacing:.3px}

h1{font-size:88px;line-height:1.05;letter-spacing:-1.5px}
h2{font-size:62px;line-height:1.1;margin-bottom:56px;letter-spacing:-.8px}
.sub{font-size:31px;color:var(--tenue);margin-top:26px;font-weight:400}
.eyebrow{font-size:23px;letter-spacing:4px;text-transform:uppercase;
   color:var(--azul);font-weight:700;margin-bottom:28px}

/* --- piezas --- */
.motor{display:flex;flex-direction:column;align-items:center;gap:16px}
.bola{width:148px;height:148px;border-radius:50%;display:flex;align-items:center;
   justify-content:center;font-size:62px;border:3px solid;background:#111a2b}
.motor span{font-size:25px;font-weight:600}
.fila{display:flex;align-items:center;justify-content:center;gap:52px}
.flecha{font-size:60px;color:#3d4e6b}

.tarjeta{background:var(--panel);border:2px solid var(--borde);border-radius:22px;
   padding:40px 44px;flex:1}
.tarjeta .t{font-size:36px;font-weight:700;margin-bottom:16px}
.tarjeta .c{font-size:27px;color:var(--tenue);line-height:1.42}

.cifra{font-size:104px;font-weight:800;line-height:1;letter-spacing:-3px}
.etq{font-size:25px;color:var(--tenue);margin-top:14px}

.azul{color:var(--azul);border-color:var(--azul)}
.verde{color:var(--verde);border-color:var(--verde)}
.morado{color:var(--morado);border-color:var(--morado)}
.ambar{color:var(--ambar);border-color:var(--ambar)}
.rojo{color:var(--rojo);border-color:var(--rojo)}
.gris{color:#8da0bd;border-color:#4a5c78}
.cmd{font-family:Consolas,monospace;font-size:40px;color:var(--verde);
   background:#0a1019;border:2px solid var(--borde);border-radius:16px;
   padding:28px 44px;display:inline-block}
"""


def diapositivas() -> list:
    pie = lambda n: (
        f'<div class="pie"><span>Bases de Datos II · Politécnico Colombiano Jaime Isaza Cadavid</span>'
        f'<span>{n} / 5</span></div>'
    )

    motores = """
    <div class="fila">
      <div class="motor"><div class="bola azul">🐘</div><span>PostgreSQL</span></div>
      <div class="motor"><div class="bola azul">🐬</div><span>MySQL</span></div>
      <div class="motor"><div class="bola verde">🍃</div><span>MongoDB</span></div>
      <div class="motor"><div class="bola ambar">🗄️</div><span>Cassandra</span></div>
      <div class="motor"><div class="bola morado">🕸️</div><span>Neo4j</span></div>
    </div>"""

    d1 = f"""<div class="d">
      <div class="eyebrow">Proyecto Final</div>
      <h1>Persistencia Políglota<br>con <span class="azul">Agentes de IA</span></h1>
      <p class="sub">Juan David Carvajal Osorno &nbsp;·&nbsp; Docente: Manolo Pájaro Borrás</p>
      <div style="margin-top:84px">{motores}</div>
      {pie(1)}</div>"""

    # Las seis fases, con su etiqueta. 'agente' marca cuales llaman al modelo:
    # la fase 2 no lo hace, es codigo determinista que consulta el catalogo.
    fases = [
        ("1", "corrige", "azul", True),
        ("2", "inspecciona", "gris", False),
        ("3", "puebla", "azul", True),
        ("4", "MongoDB", "verde", True),
        ("5", "Cassandra", "ambar", True),
        ("6", "Neo4j", "morado", True),
    ]
    bolas = "".join(
        f'<div class="motor" style="gap:11px">'
        f'<div class="bola {color}" style="width:96px;height:96px;font-size:36px;'
        f'{"border-style:dashed;" if not agente else ""}">{n}</div>'
        f'<span style="font-size:21px;font-weight:600">{etq}</span>'
        f'<span style="font-size:16px;color:{"#6f82a0" if not agente else "#8da0bd"}">'
        f'{"determinista" if not agente else "agente"}</span></div>'
        for n, etq, color, agente in fases
    )

    d2 = f"""<div class="d">
      <h2>Entra un script SQL.<br>Salen cinco motores poblados.</h2>
      <div class="fila" style="gap:40px">
        <div class="motor"><div class="bola rojo">📄</div>
          <span>.sql</span>
          <span style="font-size:17px;color:#6f82a0">con errores o sin ellos</span></div>
        <div class="flecha">→</div>
        <div style="display:flex;flex-direction:column;align-items:center;gap:20px">
          <div style="display:flex;gap:18px">{bolas}</div>
          <span style="font-size:24px;color:var(--tenue)">
            seis fases <b style="color:#8da0bd">en secuencia</b> · cinco con agente</span>
        </div>
        <div class="flecha">→</div>
        <div style="display:flex;flex-direction:column;gap:20px">
          <div class="motor" style="flex-direction:row;gap:18px">
            <div class="bola verde" style="width:76px;height:76px;font-size:32px">🍃</div>
            <span>documental</span></div>
          <div class="motor" style="flex-direction:row;gap:18px">
            <div class="bola ambar" style="width:76px;height:76px;font-size:32px">🗄️</div>
            <span>columnar</span></div>
          <div class="motor" style="flex-direction:row;gap:18px">
            <div class="bola morado" style="width:76px;height:76px;font-size:32px">🕸️</div>
            <span>grafos</span></div>
        </div>
      </div>
      <p class="sub" style="text-align:center;margin-top:60px">
        Un solo modelo, llamado en cinco momentos distintos.
        Cada fase alimenta a la siguiente con hechos ya verificados.</p>
      {pie(2)}</div>"""

    d3 = f"""<div class="d">
      <div class="eyebrow">La idea clave</div>
      <h2>El modelo propone.<br>La herramienta <span class="verde">dispone</span>.</h2>
      <div class="fila" style="gap:44px;align-items:stretch">
        <div class="tarjeta" style="border-color:var(--azul)">
          <div class="t azul">🔍 &nbsp;sqlglot</div>
          <div class="c">«¿Está bien escrito?»<br><br>Valida la <b>sintaxis</b>.<br>No se conecta a nada.</div>
        </div>
        <div class="tarjeta" style="border-color:var(--verde)">
          <div class="t verde">🗃️ &nbsp;El motor real</div>
          <div class="c">«¿Se puede crear de verdad?»<br><br>Valida la <b>semántica</b>.<br>La prueba no deja rastro.</div>
        </div>
      </div>
      <div style="text-align:center;margin-top:34px;font-size:22px;color:#6f82a0">
        PostgreSQL deshace con <b style="color:#8da0bd">rollback</b> ·
        MySQL usa una <b style="color:#8da0bd">base temporal</b>, porque su DDL no es transaccional
      </div>
      <div style="text-align:center;margin-top:30px;font-size:30px;color:var(--tenue)">
        error&nbsp; → &nbsp;<span class="morado">el agente corrige</span>&nbsp; → &nbsp;se vuelve a verificar&nbsp; ↻
      </div>
      {pie(3)}</div>"""

    d4 = f"""<div class="d">
      <h2>El mismo dato,<br>tres formas de pensarlo.</h2>
      <div class="fila" style="gap:36px;align-items:stretch">
        <div class="tarjeta" style="border-color:var(--verde)">
          <div class="t verde">Documental</div>
          <div class="c">La mascota vive <b>dentro</b> del dueño.<br><br>
            <span style="color:var(--verde);font-size:30px">{{ dueño: {{ mascotas: [ … ] }} }}</span></div>
        </div>
        <div class="tarjeta" style="border-color:var(--ambar)">
          <div class="t ambar">Columnar</div>
          <div class="c">El dueño se <b>repite</b> a propósito.<br>Sin JOIN.<br><br>
            <span style="color:var(--ambar);font-size:30px">partition key</span></div>
        </div>
        <div class="tarjeta" style="border-color:var(--morado)">
          <div class="t morado">Grafos</div>
          <div class="c">La llave foránea <b>es</b> la relación.<br><br>
            <span style="color:var(--morado);font-size:30px">(Mascota)-[:PERTENECE_A]→(Dueño)</span></div>
        </div>
      </div>
      <p class="sub" style="text-align:center;margin-top:56px">
        Cada agente decide el modelo.
        <b style="color:var(--verde)">El motor confirma el resultado.</b></p>
      {pie(4)}</div>"""

    d5 = f"""<div class="d">
      <div class="eyebrow">Resultado</div>
      <div class="fila" style="gap:92px;margin:36px 0 64px">
        <div style="text-align:center"><div class="cifra azul">6</div><div class="etq">servicios en Docker</div></div>
        <div style="text-align:center"><div class="cifra verde">5/5</div><div class="etq">registros exactos<br>por tabla</div></div>
        <div style="text-align:center"><div class="cifra morado">49</div><div class="etq">pruebas verdes</div></div>
        <div style="text-align:center"><div class="cifra ambar">1</div><div class="etq">solo comando</div></div>
      </div>
      <div style="text-align:center"><div class="cmd">docker compose up -d</div></div>
      <p class="sub" style="text-align:center;margin-top:44px">
        Sin instalar Python. Sin instalar nada. Solo Docker.</p>
      {pie(5)}</div>"""

    return [d1, d2, d3, d4, d5]


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    from playwright.sync_api import sync_playwright
    from pptx import Presentation
    from pptx.util import Emu

    SALIDA.mkdir(parents=True, exist_ok=True)
    laminas = diapositivas()

    rutas = []
    with sync_playwright() as p:
        navegador = p.chromium.launch(args=["--force-color-profile=srgb"])
        pagina = navegador.new_context(
            viewport={"width": ANCHO, "height": ALTO}, device_scale_factor=1
        ).new_page()

        for i, cuerpo in enumerate(laminas, 1):
            pagina.set_content(f"<style>{ESTILO}</style>{cuerpo}")
            pagina.wait_for_timeout(450)
            ruta = SALIDA / f"diapositiva_{i}.png"
            pagina.screenshot(path=str(ruta))
            rutas.append(ruta)
            print(f"  diapositiva_{i}.png")

        navegador.close()

    # --- PPTX: cada imagen a pantalla completa en 16:9 ---
    pres = Presentation()
    pres.slide_width = Emu(12192000)    # 13.333 in
    pres.slide_height = Emu(6858000)    # 7.5 in
    vacia = pres.slide_layouts[6]
    for ruta in rutas:
        lamina = pres.slides.add_slide(vacia)
        lamina.shapes.add_picture(
            str(ruta), 0, 0, width=pres.slide_width, height=pres.slide_height
        )
    pres.save(str(PPTX))
    print(f"\nPresentacion: {PPTX}")

    # --- PDF: las mismas imagenes, una por pagina ---
    try:
        from PIL import Image

        paginas = [Image.open(r).convert("RGB") for r in rutas]
        paginas[0].save(str(PDF), save_all=True, append_images=paginas[1:])
        print(f"PDF:          {PDF}")
    except ImportError:
        print("PDF de la presentacion: falta Pillow (pip install pillow)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
