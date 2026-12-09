#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Genera el material para locutar el video.

Produce dos cosas a partir de una sola tabla de tiempos:

  1. docs/guion_video.srt   subtitulos con el texto a leer. Cargalos en el
                            reproductor y veras en pantalla que decir y cuando.
  2. video/final/demostracion_TELEPROMPTER.mp4
                            copia del video con el guion incrustado abajo. Es
                            un archivo de trabajo para ensayar y grabar, NO el
                            entregable.

Los tiempos salen de medir los cambios de rotulo fotograma a fotograma con
cronometrar.py, no de estimarlos.

Uso:
    python video/guion.py
"""

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VIDEO = RAIZ / "video" / "final" / "demostracion_proyecto_final_BD2.mp4"
SRT = RAIZ / "docs" / "guion_video.srt"
TELEPROMPTER = RAIZ / "video" / "final" / "demostracion_TELEPROMPTER.mp4"

# (inicio, fin, texto a leer)
# El ritmo esta calculado a ~155 palabras por minuto, que es una locucion
# tranquila. Cada bloque deja aire al final a proposito.
GUION = [
    (2.0, 10.8,
     "Este es el proyecto final de Bases de Datos Dos: una aplicación web que "
     "orquesta un flujo de seis agentes sobre contenedores Docker."),

    (11.0, 18.6,
     "Arriba, el semáforo: los cinco motores corriendo. Cargo un script que "
     "trae tres errores sembrados a propósito."),

    (19.0, 26.8,
     "Dos de sintaxis, y uno semántico: una llave foránea que apunta a una "
     "tabla que no existe. Pido cinco registros por tabla."),

    (27.2, 43.2,
     "Fase uno. Lo primero es detectar el dialecto. Los patrones están "
     "ponderados, y se evalúan sobre el script desnudo: sin comentarios y con "
     "las cadenas vaciadas, para que una palabra clave dentro de un comentario "
     "no sume puntos falsos."),

    (43.6, 51.6,
     "Y fíjense en que la página no se congela: el pipeline corre en un hilo "
     "aparte y los eventos van llegando conforme ocurren."),

    (52.0, 73.2,
     "Aquí está la idea central. El primer verificador es sqlglot: encuentra el "
     "error de sintaxis y dispara al agente. El segundo verificador es el motor "
     "real: el DDL se ejecuta de verdad contra el contenedor, dentro de una "
     "transacción que después se deshace con rollback. Ahí cae el error "
     "semántico."),

    (73.6, 91.2,
     "Fase dos: el esquema no se adivina leyendo el script, se le pregunta al "
     "motor. Fase tres: el orden de inserción lo calcula el código con el "
     "algoritmo de Kahn, y el conteo se verifica con un SELECT COUNT. "
     "Pipeline completado."),

    (91.8, 104.0,
     "Este es el visor de auditoría. El puntaje con el que decidió el motor, y "
     "cada patrón con su peso. El script no parsea en ningún dialecto y aun así "
     "lo clasifica bien."),

    (104.5, 117.0,
     "El script original frente al corregido por el agente, con su enlace de "
     "descarga. Y las tablas con sus llaves primarias y foráneas, leídas del "
     "catálogo del motor."),

    (117.5, 129.8,
     "Pedí cinco registros por tabla y hay cinco en cada una. Esa cifra no la "
     "dice el agente: sale de consultarle a la base."),

    (130.2, 144.0,
     "Y aquí la justificación de modelado de los tres agentes NoSQL: qué embebió "
     "Mongo, qué claves de partición eligió Cassandra, y cómo armó el grafo "
     "Neo4j."),

    (149.0, 169.5,
     "Ahora verificamos fuera de la aplicación. Esto es Neo4j Browser, "
     "conectándose a la instancia que corre en Docker."),

    (172.8, 184.2,
     "Pido el grafo completo con un MATCH de todos los nodos y relaciones."),

    (185.0, 201.5,
     "Quince nodos y diez relaciones. Cada entidad del modelo relacional se "
     "convirtió en un nodo con su etiqueta: Dueño, Mascota e Historial de "
     "citas."),

    (202.2, 211.5,
     "Y cada llave foránea, en una relación dirigida. El mismo dato que está en "
     "PostgreSQL, ahora navegable como grafo."),

    (213.0, 223.0,
     "Por último, la verificación desde la terminal. Los seis servicios en "
     "Docker, todos saludables."),

    (223.8, 243.5,
     "PostgreSQL, el origen: las tres tablas que creó el script ya corregido, y "
     "sus filas reales, con nombres y ciudades coherentes."),

    (244.2, 256.5,
     "MongoDB. Y este documento prueba la decisión de modelado: el agente "
     "embebió las mascotas dentro del dueño, y dentro de cada mascota, su "
     "historial de citas."),

    (257.2, 269.5,
     "Y Cassandra, desnormalizado: el dueño se repite junto a cada mascota, "
     "porque aquí no hay JOIN. Los cuatro destinos verificados. Gracias."),
]


def srt_tiempo(s: float) -> str:
    h, resto = divmod(s, 3600)
    m, seg = divmod(resto, 60)
    ms = int(round((seg - int(seg)) * 1000))
    return f"{int(h):02d}:{int(m):02d}:{int(seg):02d},{ms:03d}"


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


def generar_srt() -> None:
    bloques = []
    for i, (inicio, fin, texto) in enumerate(GUION, 1):
        bloques.append(
            f"{i}\n{srt_tiempo(inicio)} --> {srt_tiempo(fin)}\n"
            + "\n".join(partir(texto)) + "\n"
        )
    SRT.write_text("\n".join(bloques), encoding="utf-8")

    total = sum(len(t.split()) for _, _, t in GUION)
    duracion = sum(f - i for i, f, _ in GUION)
    print(f"Subtitulos: {SRT}")
    print(f"  {len(GUION)} bloques · {total} palabras · {duracion:.0f} s de locucion")
    print(f"  ritmo medio: {total / duracion * 60:.0f} palabras por minuto")


ALTO_BARRA = 170
ASS = RAIZ / "video" / "bruto" / "guion.ass"

# Cabecera ASS con la resolucion declarada explicitamente.
#
# Hace falta porque libass escala el tamano de letra respecto al PlayResY del
# guion de subtitulos, no respecto al video. Con un SRT suelto, ffmpeg asume
# una altura pequena y el texto sale al triple de grande, invadiendo la imagen.
# Declarando PlayResX/PlayResY, FontSize son pixeles de verdad.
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


def ass_tiempo(s: float) -> str:
    h, resto = divmod(s, 3600)
    m, seg = divmod(resto, 60)
    return f"{int(h):d}:{int(m):02d}:{seg:05.2f}"


def generar_teleprompter() -> None:
    """
    Copia del video con el guion debajo, para ensayar y grabar.

    El texto NO se superpone al video: se anade una barra al pie y ahi van las
    lineas. Asi se lee el guion sin perder de vista lo que pasa en pantalla.
    """
    alto = 720 + ALTO_BARRA

    lineas = [CABECERA_ASS.format(alto=alto)]
    for inicio, fin, texto in GUION:
        cuerpo = "\\N".join(partir(texto))
        lineas.append(
            f"Dialogue: 0,{ass_tiempo(inicio)},{ass_tiempo(fin)},Guion,,0,0,0,,{cuerpo}"
        )
    ASS.parent.mkdir(parents=True, exist_ok=True)
    ASS.write_text("\n".join(lineas) + "\n", encoding="utf-8")

    ruta = str(ASS).replace("\\", "/").replace(":", "\\:")
    filtro = (
        f"pad=1280:{alto}:0:0:color=0x0b1018,"
        f"drawbox=x=0:y=720:w=1280:h=2:color=0x4da3ff@1:t=fill,"
        f"subtitles='{ruta}'"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(VIDEO),
         "-vf", filtro,
         "-c:v", "libx264", "-preset", "medium", "-crf", "22",
         "-pix_fmt", "yuv420p", str(TELEPROMPTER)],
        check=True,
    )
    mb = TELEPROMPTER.stat().st_size / 1024 / 1024
    print(f"Teleprompter: {TELEPROMPTER}  ({mb:.1f} MB) · 1280x{alto}")


PIE_MARKDOWN = """
---

## Cómo se grabó

Los tres bloques son grabación real. Ninguno está simulado ni recreado.

| Bloque | Técnica | Qué se ve |
|---|---|---|
| 1 · La aplicación | Grabación nativa del navegador con Playwright | Una ejecución **real y completa** del pipeline, con sus seis fases |
| 2 · Neo4j Browser | Grabación nativa del navegador con Playwright | Conexión y consulta **reales** contra el contenedor de Neo4j |
| 3 · Verificación | **Captura de pantalla** de una consola de Windows Terminal | Ejecución en vivo de `docker compose ps`, `psql`, `mongosh` y `cqlsh` |

En el bloque 3 se graba únicamente el rectángulo de esa ventana, no el escritorio.

Para regenerarlo todo:

```bash
python video/grabar_app.py      # bloque 1 · la aplicación
python video/grabar_neo4j.py    # bloque 2 · Neo4j Browser
.\\video\\grabar_terminal.ps1     # bloque 3 · terminal real (PowerShell)
python video/montar.py          # une los tres y produce el MP4 final
python video/guion.py           # regenera este guion, el .srt y el teleprompter
```

---

## Si el docente pregunta

**«¿Qué hace que esto sea un agente y no una llamada a una IA?»**
El lazo cerrado. El modelo propone y una herramienta determinista dispone: `sqlglot` revalida
cada corrección, el motor real revalida el DDL, el `SELECT COUNT(*)` revalida el poblado y el
conteo final revalida las tres migraciones. El modelo nunca tiene la última palabra.

**«¿Por qué dos verificadores y no uno?»**
Porque validan cosas distintas. `sqlglot` valida sintaxis sin conectarse a nada. El motor valida
semántica: que el tipo exista, que la tabla referenciada exista, que la longitud sea válida. Un
script puede pasar el primero y fallar el segundo — es justo el caso del ejemplo del video.

**«¿Qué pasa si se acaba la cuota de Gemini en plena demostración?»**
Hay una cascada de proveedores en `agentes/llm.py`. Ante un 429 o un 404 rota primero de modelo
dentro de Gemini y después de proveedor. De hecho, en el video se ve corriendo
`gemini-3.1-flash-lite`: el modelo principal se había quedado sin cuota y el sistema bajó solo
al siguiente, sin que el pipeline se enterara.

**«¿Por qué en Neo4j el Cypher lo genera el código y no el modelo?»**
Porque los nodos son uno a uno con filas que ya están verificadas en el motor SQL. Pedirle al
modelo que reescriba esos datos solo añadiría una oportunidad de inventarlos. El criterio de
modelado sigue siendo suyo: él decide etiquetas, tipos de relación, sentido y qué tablas son
puentes.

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


def generar_markdown(duracion_video: float) -> None:
    """Escribe el guion en markdown desde la MISMA tabla que el .srt."""
    palabras = sum(len(t.split()) for _, _, t in GUION)
    locucion = sum(f - i for i, f, _ in GUION)

    p = []
    p.append("# Guion de voz — cronometrado al segundo\n")
    p.append(f"**Video:** `video/final/demostracion_proyecto_final_BD2.mp4` · "
             f"{int(duracion_video // 60)} min {duracion_video % 60:.0f} s · 1280×720 · sin audio\n")
    p.append("> Este archivo se genera con `python video/guion.py` desde la misma tabla que "
             "produce los subtítulos, así que **nunca pueden desincronizarse**. Los tiempos "
             "salen de medir los cambios de rótulo fotograma a fotograma, no de estimarlos.\n")

    p.append("## La forma cómoda de grabar\n")
    p.append("No intentes seguir un cronómetro. Tienes dos ayudas:\n")
    p.append("1. **`video/final/demostracion_TELEPROMPTER.mp4`** — el mismo video con el guion "
             "escrito en una barra inferior. Lo reproduces, lees lo que aparece, y ya está "
             "sincronizado. Es un archivo de trabajo, no el entregable.\n")
    p.append("2. **`docs/guion_video.srt`** — subtítulos para cargar sobre el video original "
             "en VLC o en el Reproductor de Windows, si prefieres ver la imagen limpia.\n")
    p.append(f"Son **{palabras} palabras** repartidas en {len(GUION)} intervenciones, a "
             f"{palabras / locucion * 60:.0f} palabras por minuto: un ritmo tranquilo, con "
             f"pausas entre bloque y bloque. No hay que correr.\n")

    p.append("---\n")
    p.append("## El guion\n")
    p.append("| # | Entra | Sale | Qué decir |")
    p.append("|---|---|---|---|")
    for i, (inicio, fin, texto) in enumerate(GUION, 1):
        ini = f"{int(inicio // 60)}:{inicio % 60:05.2f}"
        fi = f"{int(fin // 60)}:{fin % 60:05.2f}"
        p.append(f"| {i} | **{ini}** | {fi} | {texto} |")
    p.append("")

    p.append(PIE_MARKDOWN)

    destino = RAIZ / "docs" / "guion_video.md"
    destino.write_text("\n".join(p), encoding="utf-8")
    print(f"Guion markdown: {destino}")


def main() -> int:
    if not VIDEO.exists():
        print(f"No existe {VIDEO}")
        return 1

    fin_video = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(VIDEO)],
        capture_output=True, text=True, check=True).stdout)

    # Comprobaciones: que nada se salga del video ni se solape
    for i, (inicio, fin, _) in enumerate(GUION):
        if fin > fin_video:
            print(f"AVISO: el bloque {i+1} termina en {fin}s y el video dura {fin_video:.1f}s")
        if i and inicio < GUION[i - 1][1]:
            print(f"AVISO: el bloque {i+1} se solapa con el anterior")

    generar_srt()
    generar_markdown(fin_video)
    generar_teleprompter()
    return 0


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
