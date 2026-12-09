# Guion de voz — sincronizado con el video

**Archivo:** `video/final/demostracion_proyecto_final_BD2.mp4`
**Duración:** 4 min 30 s · 1280×720 · 30 fps · sin audio

El video ya está grabado y **lleva rótulos en pantalla** (abajo a la izquierda) que marcan cada
sección. Úsalos como señal para entrar: no hace falta cronómetro, basta con que empieces a
hablar cuando aparezca el rótulo indicado.

Los tiempos están medidos sobre el archivo final. Hay margen de sobra: el texto completo son
unas 600 palabras, que a ritmo normal son ~4 minutos sobre 4:30 de video.

> **Consejo de grabación:** lee una vez el guion completo en voz alta antes de grabar, y deja
> medio segundo de silencio entre bloques. Si te adelantas, calla y espera al siguiente rótulo;
> los silencios no se notan, los atropellos sí.

---

## BLOQUE 1 — La aplicación (0:00 – 2:25)

### 0:00 – 0:12 · *rótulo: «Proyecto Final · Persistencia Políglota con Agentes de IA»*

> «Este es el proyecto final de Bases de Datos II. Es una aplicación web que orquesta un flujo
> de seis agentes sobre contenedores Docker. Arriba se ve el semáforo: los cinco motores
> —PostgreSQL, MySQL, MongoDB, Cassandra y Neo4j— están corriendo y respondiendo. A la derecha,
> el modelo de inteligencia artificial que está atendiendo en este momento.»

### 0:12 – 0:24 · *rótulo: «Cargamos un script que trae errores a propósito»*

> «Cargo un script que tiene errores sembrados. Tres, para ser exactos: dos de sintaxis
> —una coma que falta y un paréntesis sin cerrar— y uno **semántico**: una llave foránea que
> apunta a una tabla que no existe en el script.»

### 0:24 – 0:30 · *rótulo: «Dos errores de sintaxis y uno SEMÁNTICO…»*

> «Ese tercero es el interesante, porque está perfectamente escrito. Un parser lo acepta sin
> quejarse. Solo un motor de base de datos puede detectarlo.»

### 0:30 – 0:40 · *rótulo: «Lanzamos el flujo completo: seis agentes en secuencia»*

> «Pido cinco registros por tabla —el campo solo acepta de uno a cincuenta, y eso se valida
> también en el servidor, no solo en el formulario— y lanzo el flujo completo.»

### 0:40 – 0:52 · *rótulo: «FASE 1 · Detección del dialecto y los dos verificadores»*

> «Fíjense en que la página no se congela: el pipeline corre en un hilo aparte y el navegador
> va recibiendo los eventos conforme ocurren. Lo primero es detectar el dialecto. Los patrones
> están **ponderados** y se evalúan sobre el script desnudo, sin comentarios y con las cadenas
> vaciadas, para que una palabra clave dentro de un comentario no sume puntos falsos.»

### 0:52 – 1:04 · *rótulo: «sqlglot dice "está bien escrito"…»*

> «Y aquí está la idea central del proyecto. El primer verificador es `sqlglot`: encuentra el
> error de sintaxis y dispara al agente, que lo corrige. El segundo verificador es el motor
> real: el DDL se ejecuta de verdad contra el contenedor, dentro de una transacción que después
> se deshace con ROLLBACK. Ahí es donde cae el error semántico.»

### 1:04 – 1:18 · *rótulo: «FASE 2 · El esquema se LEE de information_schema»*

> «Fase dos: se despliega el esquema y se consulta `information_schema`. El esquema no se
> adivina leyendo el texto del script; **se le pregunta al motor**: tablas, tipos, llaves
> primarias y foráneas reales.»

### 1:18 – 1:30 · *rótulo: «FASE 3 · Orden topológico… y conteo EXACTO verificado»*

> «Fase tres, el poblado. Dos cosas que no se le dejan al prompt. Una: el orden de inserción lo
> calcula el código con el algoritmo de Kahn sobre las llaves foráneas reales. Dos: después de
> insertar se hace un SELECT COUNT, y si falta alguna fila se vuelve a pedir solo el déficit.»

### 1:30 – 1:42 · *rótulo: «Pipeline completado…»*

> «Las fases cuatro, cinco y seis migran a MongoDB, Cassandra y Neo4j. Pipeline completado: los
> cinco motores quedaron poblados a partir de un único script que llegó roto.»

### 1:42 – 1:55 · *rótulo: «Patrones PONDERADOS y el puntaje…»*

> «Ahora el visor de auditoría. Aquí está el puntaje con el que decidió el motor, y los patrones
> que encontró con su peso. Noten que el script no parsea en ningún dialecto, así que el
> desempate queda neutralizado y aun así lo clasifica bien, solo con los patrones léxicos.»

### 1:55 – 2:05 · *rótulo: «El script original frente al corregido por el agente»*

> «El script original frente al corregido. Desde aquí se puede descargar.»

### 2:05 – 2:15 · *rótulo: «Tablas, llaves primarias y foráneas verificadas en el motor real»*

> «Las tablas con sus llaves primarias y foráneas, sus tipos y qué columnas genera el motor
> solo. Todo leído del catálogo.»

### 2:15 – 2:25 · *rótulos: «Conteo EXACTO…» y «La justificación de modelado…»*

> «Pedí cinco por tabla y hay cinco en cada una, y esa cifra sale de consultarle a la base.
> Y aquí, la justificación de modelado que entregó cada agente NoSQL.»

---

## BLOQUE 2 — Neo4j Browser (2:25 – 3:32)

### 2:25 – 2:52 · *rótulo: «Nos conectamos a la instancia que corre en Docker»*

> «Pasamos a verificar fuera de la aplicación. Esto es Neo4j Browser, conectándose a la
> instancia que corre en Docker.»

### 2:52 – 3:06 · *rótulo: «MATCH (n)-[r]->(m) RETURN n, r, m»*

> «Pido el grafo completo.»

### 3:06 – 3:20 · *rótulo: «Cada entidad del modelo relacional es un nodo con su etiqueta»*

> «Quince nodos y diez relaciones. Cada entidad del modelo relacional se convirtió en un nodo
> con su etiqueta: Dueño, Mascota e HistorialCita.»

### 3:20 – 3:32 · *rótulo: «Y cada llave foránea es una relación dirigida…»*

> «Y cada llave foránea es una relación dirigida. El mismo dato que está en PostgreSQL, ahora
> navegable como grafo. Si el esquema tuviera una tabla puente de muchos a muchos, el agente la
> convertiría en una sola relación, no en un nodo.»

---

## BLOQUE 3 — Verificación en los motores (3:32 – 4:30)

> Este bloque es una **terminal real**, grabada de la pantalla. Lo que marca las secciones aquí
> no es un rótulo flotante sino el encabezado en cian que imprime la propia consola.

### 3:32 – 3:46 · *en pantalla: `=== Los seis servicios en Docker ===`*

> «Por último, la verificación consultando directamente a cada motor, desde la terminal. Los
> seis servicios en Docker, todos saludables.»

### 3:46 – 4:02 · *en pantalla: `=== PostgreSQL - el origen relacional ===`*

> «PostgreSQL, el origen: las tres tablas que creó el script ya corregido, y sus filas reales.»

### 4:02 – 4:18 · *en pantalla: `=== MongoDB - modelo documental ===`*

> «MongoDB. Y este documento es la prueba de la decisión de modelado: el agente embebió las
> mascotas dentro del dueño, y dentro de cada mascota, su historial de citas. No copió tabla por
> tabla, que sería traducir en vez de modelar.»

### 4:18 – 4:30 · *en pantalla: `=== Apache Cassandra - modelo columnar ===`*

> «Y Cassandra, con sus tablas orientadas a consultas y los datos desnormalizados: aquí se ve el
> nombre del dueño repetido a propósito junto a cada mascota, porque en Cassandra no hay JOIN.
> Los cuatro destinos verificados. Todo esto se levanta con un solo `docker compose up`.
> Gracias.»

---

## Cómo se grabó este video

Transparencia para que sepas qué estás entregando:

Los tres bloques son grabación real. Ninguno está simulado.

| Bloque | Técnica | Qué se ve |
|---|---|---|
| 1 · La aplicación | Grabación nativa del navegador con Playwright | Una ejecución **real y completa** del pipeline, con sus seis fases |
| 2 · Neo4j Browser | Grabación nativa del navegador con Playwright | Conexión y consulta **reales** contra el contenedor de Neo4j |
| 3 · Verificación | **Captura de pantalla** de una consola de Windows Terminal | Ejecución en vivo de `docker compose ps`, `psql`, `mongosh` y `cqlsh` |

En el bloque 3 se graba **únicamente el rectángulo de esa ventana**, no el escritorio: ninguna
otra cosa de la pantalla entra en el video.

Para regrabarlo todo desde cero:

```bash
python video/grabar_app.py      # bloque 1 · la aplicación
python video/grabar_neo4j.py    # bloque 2 · Neo4j Browser
.\video\grabar_terminal.ps1     # bloque 3 · terminal real (PowerShell)
python video/montar.py          # une los tres y produce el MP4 final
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
