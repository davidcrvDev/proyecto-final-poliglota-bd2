# Guion de voz — cronometrado al segundo

**Video:** `video/final/demostracion_proyecto_final_BD2.mp4` · 4 min 31 s · 1280×720 · sin audio

> Este archivo se genera con `python video/guion.py` desde la misma tabla que produce los subtítulos, así que **nunca pueden desincronizarse**. Los tiempos salen de medir los cambios de rótulo fotograma a fotograma, no de estimarlos.

## La forma cómoda de grabar

No intentes seguir un cronómetro. Tienes dos ayudas:

1. **`video/final/demostracion_TELEPROMPTER.mp4`** — el mismo video con el guion escrito en una barra inferior. Lo reproduces, lees lo que aparece, y ya está sincronizado. Es un archivo de trabajo, no el entregable.

2. **`docs/guion_video.srt`** — subtítulos para cargar sobre el video original en VLC o en el Reproductor de Windows, si prefieres ver la imagen limpia.

Son **482 palabras** repartidas en 19 intervenciones, a 116 palabras por minuto: un ritmo tranquilo, con pausas entre bloque y bloque. No hay que correr.

---

## El guion

| # | Entra | Sale | Qué decir |
|---|---|---|---|
| 1 | **0:02.00** | 0:10.80 | Este es el proyecto final de Bases de Datos Dos: una aplicación web que orquesta un flujo de seis agentes sobre contenedores Docker. |
| 2 | **0:11.00** | 0:18.60 | Arriba, el semáforo: los cinco motores corriendo. Cargo un script que trae tres errores sembrados a propósito. |
| 3 | **0:19.00** | 0:26.80 | Dos de sintaxis, y uno semántico: una llave foránea que apunta a una tabla que no existe. Pido cinco registros por tabla. |
| 4 | **0:27.20** | 0:43.20 | Fase uno. Lo primero es detectar el dialecto. Los patrones están ponderados, y se evalúan sobre el script desnudo: sin comentarios y con las cadenas vaciadas, para que una palabra clave dentro de un comentario no sume puntos falsos. |
| 5 | **0:43.60** | 0:51.60 | Y fíjense en que la página no se congela: el pipeline corre en un hilo aparte y los eventos van llegando conforme ocurren. |
| 6 | **0:52.00** | 1:13.20 | Aquí está la idea central. El primer verificador es sqlglot: encuentra el error de sintaxis y dispara al agente. El segundo verificador es el motor real: el DDL se ejecuta de verdad contra el contenedor, dentro de una transacción que después se deshace con rollback. Ahí cae el error semántico. |
| 7 | **1:13.60** | 1:31.20 | Fase dos: el esquema no se adivina leyendo el script, se le pregunta al motor. Fase tres: el orden de inserción lo calcula el código con el algoritmo de Kahn, y el conteo se verifica con un SELECT COUNT. Pipeline completado. |
| 8 | **1:31.80** | 1:44.00 | Este es el visor de auditoría. El puntaje con el que decidió el motor, y cada patrón con su peso. El script no parsea en ningún dialecto y aun así lo clasifica bien. |
| 9 | **1:44.50** | 1:57.00 | El script original frente al corregido por el agente, con su enlace de descarga. Y las tablas con sus llaves primarias y foráneas, leídas del catálogo del motor. |
| 10 | **1:57.50** | 2:09.80 | Pedí cinco registros por tabla y hay cinco en cada una. Esa cifra no la dice el agente: sale de consultarle a la base. |
| 11 | **2:10.20** | 2:24.00 | Y aquí la justificación de modelado de los tres agentes NoSQL: qué embebió Mongo, qué claves de partición eligió Cassandra, y cómo armó el grafo Neo4j. |
| 12 | **2:29.00** | 2:49.50 | Ahora verificamos fuera de la aplicación. Esto es Neo4j Browser, conectándose a la instancia que corre en Docker. |
| 13 | **2:52.80** | 3:04.20 | Pido el grafo completo con un MATCH de todos los nodos y relaciones. |
| 14 | **3:05.00** | 3:21.50 | Quince nodos y diez relaciones. Cada entidad del modelo relacional se convirtió en un nodo con su etiqueta: Dueño, Mascota e Historial de citas. |
| 15 | **3:22.20** | 3:31.50 | Y cada llave foránea, en una relación dirigida. El mismo dato que está en PostgreSQL, ahora navegable como grafo. |
| 16 | **3:33.00** | 3:43.00 | Por último, la verificación desde la terminal. Los seis servicios en Docker, todos saludables. |
| 17 | **3:43.80** | 4:03.50 | PostgreSQL, el origen: las tres tablas que creó el script ya corregido, y sus filas reales, con nombres y ciudades coherentes. |
| 18 | **4:04.20** | 4:16.50 | MongoDB. Y este documento prueba la decisión de modelado: el agente embebió las mascotas dentro del dueño, y dentro de cada mascota, su historial de citas. |
| 19 | **4:17.20** | 4:29.50 | Y Cassandra, desnormalizado: el dueño se repite junto a cada mascota, porque aquí no hay JOIN. Los cuatro destinos verificados. Gracias. |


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
.\video\grabar_terminal.ps1     # bloque 3 · terminal real (PowerShell)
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
