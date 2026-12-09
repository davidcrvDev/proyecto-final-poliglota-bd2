# Video de sustentación

**Entregable:** [`final/demostracion_proyecto_final_BD2.mp4`](final/demostracion_proyecto_final_BD2.mp4)
· 4 min 30 s · 1280×720 · 30 fps · **sin audio**

El guion de voz, cronometrado contra este archivo, está en
[`../docs/guion_video.md`](../docs/guion_video.md).

---

## Cómo se genera

```bash
python video/grabar_app.py      # bloque 1 · la aplicación, flujo completo de 6 fases
python video/grabar_neo4j.py    # bloque 2 · Neo4j Browser con el grafo
.\video\grabar_terminal.ps1     # bloque 3 · terminal real (PowerShell)
python video/montar.py          # une los tres y produce el MP4 final
```

Requiere los seis contenedores levantados (`docker compose up -d`), `ffmpeg` en el PATH y
Playwright con Chromium:

```bash
pip install playwright && python -m playwright install chromium
```

Los bloques en bruto quedan en `bruto/` y están excluidos de git: pesan unos 20 MB y se
regeneran en un par de minutos.

---

## Los tres bloques

**Todos son grabación real. Ninguno está simulado ni recreado.**

| Bloque | Script | Técnica | Qué se ve |
|---|---|---|---|
| 1 · La aplicación | `grabar_app.py` | Grabación nativa del navegador (Playwright) | Una ejecución **real y completa** del pipeline |
| 2 · Neo4j Browser | `grabar_neo4j.py` | Grabación nativa del navegador (Playwright) | Conexión y consulta **reales** contra el contenedor |
| 3 · Verificación | `grabar_terminal.ps1` | **Captura de pantalla** de Windows Terminal | Ejecución en vivo de `docker compose ps`, `psql`, `mongosh` y `cqlsh` |

Los dos primeros usan la grabación de video que trae Playwright: captura el contenido de la
página, no la pantalla, así que sale nítido y a la misma resolución en cualquier equipo.

---

## Bloque 3: dos trampas de Windows que hay que esquivar

Grabar una consola en Windows actual tiene dos obstáculos. Quedan documentados aquí porque
costaron un buen rato de diagnóstico:

1. **`FindWindow` no encuentra la consola.** El anfitrión por defecto ya no es `conhost` sino
   **Windows Terminal**, así que la ventana pertenece al proceso `WindowsTerminal` y no al
   `powershell.exe` que uno lanzó. `grabar_terminal.ps1` la localiza comparando
   `MainWindowTitle` sobre la lista de procesos.

2. **`ffmpeg -f gdigrab -i title="..."` falla** con *«Failed to capture image»*. Windows
   Terminal se dibuja con DirectX y GDI no puede leer su contenido. Lo que sí funciona es
   capturar `-i desktop` recortado con `-offset_x`, `-offset_y` y `-video_size` al rectángulo
   exacto de la ventana, tras ponerla al frente con `SetWindowPos(HWND_TOPMOST)`.

**Privacidad:** se graba solo ese rectángulo, nunca el escritorio completo. Además,
`verificacion_motores.ps1` deja la ventana abierta 30 s de más a propósito: si se cerrara antes
de que termine la grabación, la captura seguiría apuntando al mismo rectángulo y recogería lo
que hubiera debajo. `montar.py` recorta esa cola.

---

## Ajustes del montaje

`montar.py` aplica tres correcciones, todas documentadas en el script:

- **Recorta el arranque de cada bloque.** Playwright empieza a grabar al crear el contexto,
  antes de que la página pinte nada; Neo4j Browser además tarda unos 8 s en montarse.
- **Recorta la cola del bloque 3**, el margen de seguridad descrito arriba.
- **Acelera el bloque 1 un 20 %.** Sin eso el total pasa de los 5 minutos que fija la guía.
  A 1.2× no se percibe y el video entra en 4:30.

---

## Poner la voz

```bash
python video/locutar.py      # abre la grabadora sincronizada en el navegador
python video/poner_voz.py    # pega el audio al video y normaliza el volumen
```

`locutar.py` levanta un servidor en `http://localhost:8800` y abre una página que reproduce el
video, muestra la frase que toca leer, y **graba el micrófono arrancando a la vez que la
imagen**. Al no haber dos reproducciones separadas, el audio queda alineado solo.

> Hace falta el servidor porque el navegador solo da acceso al micrófono en un contexto seguro,
> y `file://` no lo es. `http://localhost` sí.

La página mide el desfase real entre el arranque del micrófono y el del video (unas decenas de
milisegundos) y lo deja escrito en el nombre del archivo. `poner_voz.py` lo lee de ahí, recorta
esos milisegundos del principio del audio y normaliza el volumen a −16 LUFS, que es el estándar
para voz hablada.

El resultado es `final/demostracion_CON_VOZ.mp4`. Tanto el audio en bruto como ese archivo están
excluidos de git: el entregable versionado es el video sin voz más el guion.
