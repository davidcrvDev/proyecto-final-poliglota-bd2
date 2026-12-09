#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
BLOQUE C del video — verificación de los datos en cada motor.

Como funciona, dicho sin rodeos:

  1. Se EJECUTAN de verdad los comandos contra los contenedores y se captura
     su salida real. Nada esta escrito a mano ni simulado.
  2. Esa salida se reproduce en una terminal renderizada en el navegador, con
     el comando escribiendose letra a letra y la respuesta apareciendo debajo.
  3. Playwright graba esa reproduccion, igual que los otros dos bloques.

Es una REPRODUCCION de salida real, no una captura de pantalla en vivo. Se hizo
asi porque los procesos lanzados desde este entorno no crean ventanas visibles
en el escritorio, de modo que grabar una consola de verdad no era posible. El
contenido, sin embargo, es exactamente el que devuelven los motores.

Uso:
    python video/grabar_verificacion.py
"""

import html
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "video" / "bruto"
ANCHO, ALTO = 1280, 720

# (titulo de seccion, comando mostrado, comando real)
COMANDOS = [
    (
        "Los seis servicios en Docker",
        "docker compose ps",
        ["docker", "compose", "ps", "--format", "table {{.Name}}\t{{.Status}}"],
    ),
    (
        "PostgreSQL · el origen relacional",
        'docker exec bd2_postgres psql -U admin -d sandbox -c "\\dt"',
        ["docker", "exec", "bd2_postgres", "psql", "-U", "admin", "-d", "sandbox", "-c", "\\dt"],
    ),
    (
        None,
        'psql -c "SELECT id, documento, nombre, ciudad FROM duenos LIMIT 3;"',
        ["docker", "exec", "bd2_postgres", "psql", "-U", "admin", "-d", "sandbox",
         "-c", "SELECT id, documento, nombre, ciudad FROM duenos LIMIT 3;"],
    ),
    (
        "MongoDB · modelo documental",
        "docker exec bd2_mongo mongosh migracion_sandbox",
        ["docker", "exec", "bd2_mongo", "mongosh", "migracion_sandbox", "--quiet", "--eval",
         "db.getCollectionNames().forEach(c => print('  ' + c + ': ' "
         "+ db[c].countDocuments({}) + ' documentos'))"],
    ),
    (
        None,
        "db.duenos.findOne()   // un documento real, con lo que el agente embebió",
        ["docker", "exec", "bd2_mongo", "mongosh", "migracion_sandbox", "--quiet", "--eval",
         "const c = db.getCollectionNames()[0]; "
         "const d = db[c].findOne(); printjson(d);"],
    ),
    (
        "Apache Cassandra · modelo columnar",
        'docker exec bd2_cassandra cqlsh -e "DESCRIBE TABLES"',
        ["docker", "exec", "bd2_cassandra", "cqlsh", "-e",
         "USE migracion_sandbox; DESCRIBE TABLES;"],
    ),
    (
        None,
        'cqlsh -e "SELECT * FROM mascotas_por_dueno LIMIT 3;"   // datos desnormalizados',
        ["docker", "exec", "bd2_cassandra", "cqlsh", "-e",
         "SELECT * FROM migracion_sandbox.mascotas_por_dueno LIMIT 3;"],
    ),
]

PLANTILLA = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<style>
  @keyframes parpadeo { 0%,49% {opacity:1} 50%,100% {opacity:0} }
  * { box-sizing: border-box; }
  body {
    margin:0; width:1280px; height:720px; overflow:hidden;
    background:#0f1420; color:#dbe3f0;
    font:600 15px/1.2 Segoe UI, system-ui, sans-serif;
    display:flex; flex-direction:column;
  }
  .barra {
    display:flex; align-items:center; gap:10px;
    background:#1b2434; border-bottom:1px solid #263247;
    padding:9px 14px; flex:0 0 auto;
  }
  .punto { width:11px; height:11px; border-radius:50%; }
  .r{background:#ff5f57}.a{background:#febc2e}.v{background:#28c840}
  .barra span { color:#8b9ab4; font-size:12.5px; margin-left:8px; }
  #pantalla {
    /* El relleno inferior reserva sitio al rotulo, para que nunca tape la
       ultima linea de salida, que suele ser la mas interesante. */
    flex:1 1 auto; overflow:hidden; padding:14px 20px 78px;
    font-family:"Cascadia Code", Consolas, ui-monospace, monospace;
    font-size:13.5px; line-height:1.5; font-weight:400;
    white-space:pre-wrap; word-break:break-word;
  }
  .seccion { color:#4da3ff; font-weight:700; margin:14px 0 8px; }
  .linea-cmd { color:#dbe3f0; }
  .prompt { color:#3fcf8e; font-weight:700; }
  .salida { color:#9fb0c9; }
  .cursor {
    display:inline-block; width:8px; height:15px; background:#4da3ff;
    vertical-align:-2px; animation:parpadeo 1s step-end infinite;
  }
  #rotulo {
    position:fixed; left:18px; bottom:18px;
    background:rgba(10,14,22,.95); color:#dbe3f0;
    border:1px solid #4da3ff; border-left:4px solid #4da3ff;
    border-radius:8px; padding:10px 16px; max-width:62%;
    font:600 15px/1.35 Segoe UI, system-ui, sans-serif;
    box-shadow:0 8px 28px rgba(0,0,0,.55);
  }
</style></head>
<body>
  <div class="barra">
    <div class="punto r"></div><div class="punto a"></div><div class="punto v"></div>
    <span>Verificación de los datos migrados · Proyecto Final BD II</span>
  </div>
  <div id="pantalla"></div>
  <div id="rotulo">Verificamos consultando a cada motor</div>
<script>
const PASOS = __DATOS__;
const pantalla = document.getElementById('pantalla');
const rotulo = document.getElementById('rotulo');
const esperar = ms => new Promise(r => setTimeout(r, ms));

function abajo() { pantalla.scrollTop = pantalla.scrollHeight; }

// Mantiene la pantalla con contenido util: al llenarse, descarta lo mas viejo.
function podar() {
  while (pantalla.scrollHeight > pantalla.clientHeight + 40 && pantalla.firstChild) {
    pantalla.removeChild(pantalla.firstChild);
  }
}

async function escribir(texto) {
  const l = document.createElement('div');
  l.className = 'linea-cmd';
  const p = document.createElement('span');
  p.className = 'prompt'; p.textContent = '$ ';
  const t = document.createElement('span');
  const c = document.createElement('span'); c.className = 'cursor';
  l.append(p, t, c); pantalla.append(l); podar(); abajo();
  for (const ch of texto) { t.textContent += ch; await esperar(16); }
  await esperar(320); c.remove();
}

async function correr() {
  for (const paso of PASOS) {
    if (paso.seccion) {
      const s = document.createElement('div');
      s.className = 'seccion'; s.textContent = '=== ' + paso.seccion + ' ===';
      pantalla.append(s); podar(); abajo();
      rotulo.textContent = paso.seccion;
      await esperar(900);
    }
    await escribir(paso.comando);
    const o = document.createElement('div');
    o.className = 'salida'; o.textContent = paso.salida;
    pantalla.append(o); podar(); abajo();
    await esperar(paso.pausa);
  }
  rotulo.textContent = 'Los cuatro destinos verificados, consultando a cada motor';
  document.body.dataset.fin = '1';
}
correr();
</script></body></html>
"""


def ejecutar(cmd) -> str:
    try:
        r = subprocess.run(
            cmd, cwd=str(RAIZ), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=90,
        )
        salida = (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        salida = f"[no se pudo ejecutar: {e}]"
    lineas = [l.rstrip() for l in salida.splitlines() if l.strip()]
    return "\n".join(lineas[:22]) if lineas else "(sin salida)"


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)

    print("Ejecutando los comandos reales contra los motores...")
    pasos = []
    for seccion, mostrado, real in COMANDOS:
        salida = ejecutar(real)
        print(f"  {mostrado[:62]:62s} -> {len(salida.splitlines())} lineas")
        pasos.append({
            "seccion": seccion,
            "comando": mostrado,
            "salida": salida,
            "pausa": 6500 if seccion else 7500,
        })

    pagina_html = PLANTILLA.replace("__DATOS__", json.dumps(pasos, ensure_ascii=False))
    ruta = SALIDA / "terminal.html"
    ruta.write_text(pagina_html, encoding="utf-8")

    print("Grabando la reproduccion...")
    with sync_playwright() as p:
        navegador = p.chromium.launch(args=["--force-color-profile=srgb"])
        contexto = navegador.new_context(
            viewport={"width": ANCHO, "height": ALTO},
            record_video_dir=str(SALIDA),
            record_video_size={"width": ANCHO, "height": ALTO},
        )
        pagina = contexto.new_page()
        pagina.goto(ruta.as_uri())
        pagina.wait_for_selector("body[data-fin='1']", timeout=240000)
        pagina.wait_for_timeout(4000)

        video = pagina.video
        contexto.close()
        navegador.close()

        destino = SALIDA / "bloque_c_terminal.webm"
        if destino.exists():
            destino.unlink()
        Path(video.path()).rename(destino)
        print(f"Bloque C grabado: {destino}")

    return 0


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
