#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
BLOQUE A del video — el flujo completo en la interfaz web.

Graba con Playwright, que captura el video del navegador nativamente. No es una
captura del escritorio: es el contenido de la pagina, asi que sale nitido y con
la misma resolucion siempre, sin depender del monitor de quien lo ejecute.

El recorrido es el que pide la guia:
    cargar un script con errores -> elegir el numero de registros ->
    ejecutar -> recorrer el visor de auditoria

Uso:
    python video/grabar_app.py
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "video" / "bruto"
URL = "http://localhost:8000/"
ANCHO, ALTO = 1280, 720

# El rotulo de abajo a la izquierda. Sirve para dos cosas: que el video se
# entienda sin audio, y que sea facil sincronizar la voz despues.
ROTULO_JS = """
(texto) => {
  let r = document.getElementById('__rotulo');
  if (!r) {
    r = document.createElement('div');
    r.id = '__rotulo';
    r.style.cssText = [
      'position:fixed','left:18px','bottom:18px','z-index:99999',
      'background:rgba(10,14,22,.93)','color:#dbe3f0',
      'border:1px solid #4da3ff','border-left:4px solid #4da3ff',
      'border-radius:8px','padding:10px 16px',
      'font:600 15px/1.35 Segoe UI,system-ui,sans-serif',
      'max-width:62%','box-shadow:0 8px 28px rgba(0,0,0,.55)',
      'transition:opacity .25s'
    ].join(';');
    document.body.appendChild(r);
  }
  r.textContent = texto;
  r.style.opacity = texto ? '1' : '0';
}
"""

# Halo azul sobre el elemento con el que se esta interactuando, para que se vea
# donde esta pasando la accion.
RESALTAR_JS = """
(sel) => {
  document.querySelectorAll('[data-halo]').forEach(e => {
    e.style.outline = ''; e.style.outlineOffset = ''; e.removeAttribute('data-halo');
  });
  if (!sel) return;
  const e = document.querySelector(sel);
  if (!e) return;
  e.setAttribute('data-halo', '1');
  e.style.outline = '3px solid #4da3ff';
  e.style.outlineOffset = '3px';
  e.scrollIntoView({block: 'center', behavior: 'smooth'});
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
            device_scale_factor=1,
        )
        pagina = contexto.new_page()

        def rotulo(texto: str) -> None:
            pagina.evaluate(ROTULO_JS, texto)

        def resaltar(sel) -> None:
            pagina.evaluate(RESALTAR_JS, sel)

        def pausa(ms: int) -> None:
            pagina.wait_for_timeout(ms)

        # ---------------------------------------------------- 1. La aplicacion
        pagina.goto(URL, wait_until="networkidle")
        pausa(1500)

        rotulo("Proyecto Final · Persistencia Políglota con Agentes de IA")
        pausa(3000)

        rotulo("Los cinco motores corren en Docker. Todos responden.")
        resaltar("#semaforo")
        pausa(4000)
        resaltar(None)

        # ------------------------------------------- 2. Cargar script con errores
        rotulo("Cargamos un script que trae errores a propósito")
        resaltar("#ejemplos")
        pausa(2500)

        pagina.select_option("#ejemplos", "postgres_con_errores.sql")
        pagina.wait_for_function(
            "document.querySelector('#sqlOriginal').value.length > 100", timeout=15000
        )
        pausa(1200)

        rotulo("Dos errores de sintaxis y uno SEMÁNTICO: una FK a una tabla que no existe")
        resaltar("#sqlOriginal")
        pausa(4500)

        # Recorre el script para que se vea el contenido
        pagina.evaluate(
            "() => { const t = document.querySelector('#sqlOriginal');"
            " t.scrollTop = t.scrollHeight * 0.55; }"
        )
        pausa(3000)
        pagina.evaluate("() => { document.querySelector('#sqlOriginal').scrollTop = 0; }")
        pausa(1200)
        resaltar(None)

        # --------------------------------------------------- 3. Parametros
        rotulo("Pedimos 5 registros por tabla. El campo solo acepta de 1 a 50.")
        resaltar("#registros")
        pagina.fill("#registros", "")
        pausa(500)
        pagina.type("#registros", "5", delay=260)
        pausa(3000)
        resaltar(None)

        # --------------------------------------------------- 4. Ejecutar
        rotulo("Lanzamos el flujo completo: seis agentes en secuencia")
        resaltar("#btnEjecutar")
        pausa(2500)
        pagina.click("#btnEjecutar")
        resaltar(None)
        pausa(800)

        # Deja la consola de eventos centrada en pantalla
        pagina.evaluate("() => window.scrollTo({top: 170, behavior: 'smooth'})")
        pausa(1200)

        rotulo("FASE 1 · Detección del dialecto y los dos verificadores")
        pausa(9000)
        rotulo("sqlglot dice «está bien escrito». El motor dice «se puede crear de verdad».")
        pausa(12000)
        rotulo("La página no se congela: el pipeline corre en un hilo aparte")
        pausa(10000)
        rotulo("FASE 2 · El esquema se LEE de information_schema, no se adivina")
        pausa(12000)
        rotulo("FASE 3 · Orden topológico calculado en código, y conteo EXACTO verificado")
        pausa(14000)

        # Espera a que termine, sin bloquear el rotulo
        for i in range(60):
            estado = pagina.inner_text("#faseActual")
            if "Completado" in estado or "error" in estado.lower():
                break
            if i == 4:
                rotulo("FASE 4 · MongoDB: el agente decide qué embeber y qué referenciar")
            elif i == 14:
                rotulo("FASE 5 · Cassandra: modelo desnormalizado orientado a consultas")
            elif i == 24:
                rotulo("FASE 6 · Neo4j: entidades a nodos, llaves foráneas a relaciones")
            pausa(5000)

        rotulo("Pipeline completado. Los cinco motores quedaron poblados.")
        pausa(5000)

        # ------------------------------------- 5. Recorrido del visor de auditoria
        pagina.evaluate("() => window.scrollTo({top: 120, behavior: 'smooth'})")
        pausa(1000)

        recorrido = [
            ("deteccion", "Patrones PONDERADOS y el puntaje con el que decidió el motor", 9000),
            ("sql", "El script original frente al corregido por el agente", 9000),
            ("esquema", "Tablas, llaves primarias y foráneas verificadas en el motor real", 9000),
            ("poblado", "Conteo EXACTO: cada cifra sale de un SELECT COUNT(*)", 9000),
            ("nosql", "La justificación de modelado de los tres agentes NoSQL", 7000),
        ]
        for vista, texto, espera in recorrido:
            rotulo(texto)
            pagina.click(f'.pestana[data-vista="{vista}"]')
            pausa(1200)
            pagina.evaluate("() => window.scrollTo({top: 160, behavior: 'smooth'})")
            pausa(espera)
            # Baja por la pestaña para que se vea todo su contenido
            pagina.evaluate("() => window.scrollBy({top: 420, behavior: 'smooth'})")
            pausa(5000)

        rotulo("Ahora, la verificación en cada motor")
        pausa(3500)
        rotulo("")
        pausa(1200)

        video = pagina.video
        contexto.close()
        navegador.close()

        destino = SALIDA / "bloque_a_app.webm"
        if destino.exists():
            destino.unlink()
        Path(video.path()).rename(destino)
        print(f"Bloque A grabado: {destino}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
