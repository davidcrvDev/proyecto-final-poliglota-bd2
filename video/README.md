# Video de sustentación

**Entregable:** [`final/demostracion_proyecto_final_BD2.mp4`](final/demostracion_proyecto_final_BD2.mp4)
· 4 min 38 s · 1280×720 · 30 fps · **sin audio**

El guion de voz, sincronizado con los rótulos que aparecen en pantalla, está en
[`../docs/guion_video.md`](../docs/guion_video.md).

---

## Cómo se genera

```bash
python video/grabar_app.py           # bloque 1 · la aplicación, flujo completo de 6 fases
python video/grabar_neo4j.py         # bloque 2 · Neo4j Browser con el grafo
python video/grabar_verificacion.py  # bloque 3 · verificación en los motores
python video/montar.py               # une los tres y produce el MP4 final
```

Requiere los seis contenedores levantados (`docker compose up -d`), `ffmpeg` en el PATH y
Playwright con Chromium instalado:

```bash
pip install playwright && python -m playwright install chromium
```

Los tres bloques en bruto quedan en `bruto/` y están excluidos de git: pesan unos 20 MB y se
regeneran en un par de minutos.

---

## Qué técnica usa cada bloque

| Bloque | Script | Técnica | Qué se ve |
|---|---|---|---|
| 1 · La aplicación | `grabar_app.py` | Grabación nativa del navegador (Playwright) | Una ejecución **real y completa** del pipeline |
| 2 · Neo4j Browser | `grabar_neo4j.py` | Grabación nativa del navegador (Playwright) | Conexión y consulta **reales** contra el contenedor |
| 3 · Verificación | `grabar_verificacion.py` | Los comandos se **ejecutan de verdad** y su salida real se reproduce en una terminal renderizada | Salida auténtica de `docker compose ps`, `psql`, `mongosh` y `cqlsh` |

Los dos primeros bloques son grabación directa. El tercero es una **reproducción de salida
real**: los comandos se ejecutan contra los contenedores y lo que se ve es exactamente lo que
devolvieron, pero compuesto en una terminal dibujada en el navegador en lugar de capturado de
la pantalla.

### Por qué el bloque 3 no es una captura de pantalla

El entorno desde el que se automatizó la grabación puede leer el escritorio pero **no puede
abrir ventanas visibles en él**, así que no había ninguna consola real que capturar.

Si prefieres una captura de pantalla literal de una terminal, los scripts para hacerlo están
incluidos y **sí funcionan ejecutados por ti**, desde tu propia sesión de Windows:

```powershell
.\video\grabar_terminal.ps1
```

Abre una consola titulada `VERIFICACION BD2`, la fija al frente, corre
`verificacion_motores.ps1` dentro y graba **solo el rectángulo de esa ventana** con ffmpeg —
nada más del escritorio entra en el video. El resultado queda en
`bruto/bloque_c_terminal.mp4`; para usarlo, cambia la extensión del tercer bloque en
`montar.py` de `.webm` a `.mp4` y vuelve a montar.

---

## Ajustes del montaje

`montar.py` aplica dos correcciones, ambas documentadas en el propio script:

- **Recorta el arranque de cada bloque.** Playwright empieza a grabar al crear el contexto,
  antes de que la página pinte nada; Neo4j Browser además tarda unos 8 s en montarse.
- **Acelera el bloque 1 un 20 %.** Sin eso el total pasa de los 5 minutos que fija la guía.
  A 1.2× no se percibe y el video entra en 4:38.
