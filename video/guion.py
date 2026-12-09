#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Genera el material para locutar un video.

De la tabla de tiempos de video/piezas.py salen tres cosas, asi que no pueden
desincronizarse entre si:

  docs/<guion>.srt      subtitulos, para cargarlos sobre el video limpio
  docs/<guion>.md       el guion en tabla, con entrada y salida
  <pieza>_TELEPROMPTER.mp4
                        copia del video con el guion en una barra inferior,
                        para locutar sin perder de vista la imagen

Uso:
    python video/guion.py                       ambas piezas
    python video/guion.py --pieza demo
    python video/guion.py --pieza presentacion
"""

import argparse
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ / "video") not in sys.path:
    sys.path.insert(0, str(RAIZ / "video"))

from piezas import PIEZAS, obtener  # noqa: E402

ALTO_BARRA = 170

# Cabecera ASS con la resolucion declarada explicitamente.
#
# Hace falta porque libass escala el tamano de letra respecto al PlayResY del
# guion de subtitulos, no del video. Con un SRT suelto, ffmpeg asume una altura
# pequena y el texto sale al triple de grande, invadiendo la imagen.
CABECERA_ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: {alto}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Guion,Segoe UI,25,&H00F0E6DB,&H00F0E6DB,&H00100C08,&H00000000,1,0,0,0,100,100,0,0,1,2,0,2,40,40,16,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

PIE_COMUN = """
---

## Si el docente pregunta

**«¿Qué hace que esto sea un agente y no una llamada a una IA?»**
El lazo cerrado. El modelo propone y una herramienta determinista dispone: `sqlglot` revalida
cada corrección, el motor real revalida el DDL, el `SELECT COUNT(*)` revalida el poblado y el
conteo final revalida las tres migraciones. El modelo nunca tiene la última palabra.

**«¿Cuántos agentes tiene?»**
Seis fases, cinco agentes, un solo modelo. La fase 2 no llama al modelo: despliega el DDL y lee
`information_schema`. Y van en secuencia, no en paralelo: cada fase necesita lo que produjo la
anterior.

**«¿Por qué dos verificadores y no uno?»**
Porque validan cosas distintas. `sqlglot` valida sintaxis sin conectarse a nada. El motor valida
semántica: que el tipo exista, que la tabla referenciada exista, que la longitud sea válida.
PostgreSQL deshace la prueba con `ROLLBACK`; MySQL no puede, porque su DDL hace *commit*
implícito, así que usa una base temporal que elimina al terminar.

**«¿Qué pasa si se acaba la cuota de Gemini en plena demostración?»**
Hay una cascada de proveedores en `agentes/llm.py`. Ante un 429 o un 404 rota primero de modelo
dentro de Gemini y después de proveedor. De hecho, en el video de la demo se ve corriendo
`gemini-3.1-flash-lite`: el modelo principal se había quedado sin cuota y el sistema bajó solo
al siguiente, sin que el pipeline se enterara.

**«¿Los datos en NoSQL los inventa el modelo?»**
En MongoDB y Cassandra el agente produce los documentos y los `INSERT`, sí — a partir de los
registros reales que se leyeron del motor SQL. En Neo4j no: ahí el código construye el grafo
directamente desde esas filas. En los tres casos, al terminar se cuenta **consultando a cada
motor**, no creyendo lo que el agente dijo que hizo.

**«¿Y si ejecuto el mismo script dos veces?»**
Funciona. `limpiar_esquema()` vacía el sandbox antes de cada despliegue, y la prueba del segundo
verificador corre en un **esquema temporal aislado** — si corriera sobre `public`, la segunda vez
el motor diría «la tabla ya existe» y el agente intentaría corregir un script que está bien.

**«¿Dónde está la API key?»**
En el `.env`, que está en `.gitignore` y nunca se sube. En el código no hay ninguna clave.
`.env.example` es la plantilla, sin valores reales.

**«¿Por qué Django y no Tkinter?»**
Porque así la aplicación es el sexto servicio del `docker-compose`. Un compañero solo necesita
Docker: `docker compose up -d` y abrir el navegador. Sin instalar Python, ni `pip`, ni librerías
gráficas, y funciona igual en Windows, Mac y Linux.
"""

PIE_DEMO = """
---

## Cómo se grabó

Los tres bloques son grabación real. Ninguno está simulado ni recreado.

| Bloque | Técnica | Qué se ve |
|---|---|---|
| 1 · La aplicación | Grabación nativa del navegador con Playwright | Una ejecución **real y completa** del pipeline |
| 2 · Neo4j Browser | Grabación nativa del navegador con Playwright | Conexión y consulta **reales** contra el contenedor |
| 3 · Verificación | **Captura de pantalla** de una consola de Windows Terminal | Ejecución en vivo de `docker compose ps`, `psql`, `mongosh` y `cqlsh` |

Para regenerarlo:

```bash
python video/grabar_app.py      # bloque 1
python video/grabar_neo4j.py    # bloque 2
.\\video\\grabar_terminal.ps1     # bloque 3
python video/montar.py          # une los tres
```
""" + PIE_COMUN

PIE_PRESENTACION = """
---

## Cómo se generó

Las cinco diapositivas se maquetan en HTML a 1920×1080, se fotografían con Playwright y se
encadenan con fundidos cruzados. Las duraciones no son iguales: cada lámina dura lo que necesita
su parte del guion.

```bash
python presentacion.py                # las 5 diapositivas (PNG + PPTX + PDF)
python video/presentacion_video.py    # el video de 2:01
python video/guion.py --pieza presentacion
```
""" + PIE_COMUN

PIES = {"demo": PIE_DEMO, "presentacion": PIE_PRESENTACION}


# ---------------------------------------------------------------------------
def srt_tiempo(s: float) -> str:
    h, resto = divmod(s, 3600)
    m, seg = divmod(resto, 60)
    ms = int(round((seg - int(seg)) * 1000))
    return f"{int(h):02d}:{int(m):02d}:{int(seg):02d},{ms:03d}"


def ass_tiempo(s: float) -> str:
    h, resto = divmod(s, 3600)
    m, seg = divmod(resto, 60)
    return f"{int(h):d}:{int(m):02d}:{seg:05.2f}"


def partir(texto: str, ancho: int = 72):
    """Parte el texto en lineas para que quepa en pantalla."""
    lineas, actual = [], ""
    for palabra in texto.split():
        if len(actual) + len(palabra) + 1 > ancho:
            lineas.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    if actual:
        lineas.append(actual)
    return lineas


def duracion(ruta: Path) -> float:
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(ruta)],
        capture_output=True, text=True, check=True,
    )
    return float(salida.stdout.strip())


# ---------------------------------------------------------------------------
def generar_srt(pieza: dict) -> None:
    bloques = []
    for i, (inicio, fin, texto) in enumerate(pieza["guion"], 1):
        bloques.append(
            f"{i}\n{srt_tiempo(inicio)} --> {srt_tiempo(fin)}\n"
            + "\n".join(partir(texto)) + "\n"
        )
    pieza["srt"].write_text("\n".join(bloques), encoding="utf-8")

    total = sum(len(t.split()) for _, _, t in pieza["guion"])
    locucion = sum(f - i for i, f, _ in pieza["guion"])
    print(f"  subtitulos : {pieza['srt'].name}")
    print(f"               {len(pieza['guion'])} bloques · {total} palabras · "
          f"{total / locucion * 60:.0f} palabras por minuto")


def generar_markdown(pieza: dict, nombre: str, dur: float) -> None:
    guion = pieza["guion"]
    palabras = sum(len(t.split()) for _, _, t in guion)
    locucion = sum(f - i for i, f, _ in guion)

    p = [f"# Guion de voz — {pieza['titulo']}\n"]
    p.append(f"**Video:** `{pieza['video'].relative_to(RAIZ).as_posix()}` · "
             f"{int(dur // 60)} min {dur % 60:.0f} s · sin audio\n")
    p.append("> Se genera con `python video/guion.py` desde la misma tabla que produce los "
             "subtítulos, así que **nunca pueden desincronizarse**.\n")

    p.append("## Cómo grabar\n")
    p.append(f"1. **`{pieza['teleprompter'].name}`** — el mismo video con el guion escrito "
             "abajo. Lo reproduces, lees lo que aparece, y ya está sincronizado.\n")
    p.append(f"2. **`{pieza['srt'].name}`** — subtítulos para cargar sobre el video limpio.\n")
    p.append(f"3. **`python video/locutar.py --pieza {nombre}`** — graba tu voz sincronizada "
             "con la imagen; luego `python video/poner_voz.py --pieza " f"{nombre}` la pega.\n")
    p.append(f"Son **{palabras} palabras** en {len(guion)} intervenciones, a "
             f"{palabras / locucion * 60:.0f} palabras por minuto. Ritmo tranquilo.\n")

    p.append("---\n")
    p.append("## El guion\n")
    p.append("| # | Entra | Sale | Qué decir |")
    p.append("|---|---|---|---|")
    for i, (inicio, fin, texto) in enumerate(guion, 1):
        ini = f"{int(inicio // 60)}:{inicio % 60:05.2f}"
        fi = f"{int(fin // 60)}:{fin % 60:05.2f}"
        p.append(f"| {i} | **{ini}** | {fi} | {texto} |")
    p.append("")
    p.append(PIES[nombre])

    pieza["markdown"].write_text("\n".join(p), encoding="utf-8")
    print(f"  guion      : {pieza['markdown'].name}")


def generar_teleprompter(pieza: dict) -> None:
    """
    Copia del video con el guion debajo, para ensayar y grabar.

    El texto NO se superpone al video: se anade una barra al pie y ahi van las
    lineas, para no perder de vista lo que pasa en pantalla.
    """
    alto = 720 + ALTO_BARRA
    ass = RAIZ / "video" / "bruto" / f"guion_{pieza['video'].stem}.ass"
    ass.parent.mkdir(parents=True, exist_ok=True)

    lineas = [CABECERA_ASS.format(alto=alto)]
    for inicio, fin, texto in pieza["guion"]:
        cuerpo = "\\N".join(partir(texto))
        lineas.append(
            f"Dialogue: 0,{ass_tiempo(inicio)},{ass_tiempo(fin)},Guion,,0,0,0,,{cuerpo}"
        )
    ass.write_text("\n".join(lineas) + "\n", encoding="utf-8")

    ruta = str(ass).replace("\\", "/").replace(":", "\\:")
    filtro = (
        f"scale=1280:720,pad=1280:{alto}:0:0:color=0x0b1018,"
        f"drawbox=x=0:y=720:w=1280:h=2:color=0x4da3ff@1:t=fill,"
        f"subtitles='{ruta}'"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(pieza["video"]),
         "-vf", filtro, "-c:v", "libx264", "-preset", "medium", "-crf", "22",
         "-pix_fmt", "yuv420p", str(pieza["teleprompter"])],
        check=True,
    )
    mb = pieza["teleprompter"].stat().st_size / 1024 / 1024
    print(f"  prompter   : {pieza['teleprompter'].name}  ({mb:.1f} MB)")


# ---------------------------------------------------------------------------
def procesar(nombre: str) -> int:
    pieza = obtener(nombre)
    if not pieza["video"].exists():
        print(f"[{nombre}] falta el video: {pieza['video']}")
        return 1

    dur = duracion(pieza["video"])
    print(f"\n[{nombre}] {pieza['titulo']} · {int(dur // 60)}:{dur % 60:04.1f}")

    for i, (inicio, fin, _) in enumerate(pieza["guion"]):
        if fin > dur:
            print(f"  AVISO: el bloque {i+1} termina en {fin}s y el video dura {dur:.1f}s")
        if i and inicio < pieza["guion"][i - 1][1]:
            print(f"  AVISO: el bloque {i+1} se solapa con el anterior")

    generar_srt(pieza)
    generar_markdown(pieza, nombre, dur)
    generar_teleprompter(pieza)
    return 0


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Genera el material de locucion.")
    parser.add_argument("--pieza", choices=list(PIEZAS), help="Solo esta pieza")
    args = parser.parse_args()

    nombres = [args.pieza] if args.pieza else list(PIEZAS)
    return max(procesar(n) for n in nombres)


if __name__ == "__main__":
    sys.exit(main())
