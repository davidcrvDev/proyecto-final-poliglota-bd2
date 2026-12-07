# Guion del video demostrativo — 4 minutos

La guía pide **3 a 5 minutos** mostrando el flujo completo de principio a fin: cargar un script
con errores, elegir el número de registros, ejecutar y verificar en los cuatro destinos.

Este guion dura **4 minutos** grabando sin cortes. No es para leerlo palabra por palabra: es
para no olvidar nada y no pasarse del tiempo.

---

## Antes de grabar — lista de 7 chequeos

1. `docker compose ps` → los **seis** servicios en `healthy`.
2. `.env` con la `GEMINI_API_KEY` puesta.
3. Navegador abierto en <http://localhost:8000>, el semáforo de la cabecera con los cinco
   motores en verde.
4. Pestañas ya abiertas y con sesión iniciada, para no perder tiempo: Neo4j Browser
   (<http://localhost:7474>, `neo4j`/`proyectobd2`), DBeaver conectado a `localhost:5433`,
   MongoDB Compass en `mongodb://localhost:27017`.
5. Una terminal lista con el comando de `cqlsh` escrito pero **sin enviar**.
6. Zoom del navegador al 110 % para que la consola de eventos se lea en el video.
7. Cuota de Gemini disponible (el pipeline gasta entre 7 y 10 peticiones).

---

## 0:00 – 0:25 · Qué es esto

> «Este es el proyecto final de Bases de Datos II: una aplicación web que orquesta un flujo de
> seis agentes sobre contenedores Docker. Recibe un script SQL, detecta si es MySQL o
> PostgreSQL, corrige sus errores, lo despliega en un motor real, lo puebla con la cantidad
> exacta de registros que yo le pida, y migra el esquema y los datos a los tres paradigmas
> NoSQL: documental en MongoDB, columnar en Cassandra y de grafos en Neo4j.»

**En pantalla:** la interfaz completa. Señalar el semáforo de la cabecera.

> «Arriba están los cinco motores, todos en verde, y el proveedor de IA que está respondiendo.
> Los seis contenedores se levantan con un solo `docker compose up`.»

---

## 0:25 – 1:00 · Cargar el script con errores

**Acción:** elegir `postgres_con_errores.sql` del desplegable de ejemplos.

> «Voy a cargar un script que tiene errores a propósito. Tres, para ser exactos: dos de
> sintaxis —una coma que falta y un paréntesis sin cerrar— y uno **semántico**: una llave
> foránea que apunta a una tabla que no existe en el script.»

> «Ese tercero es el interesante, porque está **perfectamente escrito**. Un parser lo acepta
> sin quejarse. Solo el motor de base de datos puede detectarlo.»

**Acción:** poner **5** en el campo de registros.

> «Le pido cinco registros por tabla. El campo solo acepta de 1 a 50, y eso se valida también
> del lado del servidor, no solo en el formulario.»

**Acción:** pulsar **Ejecutar flujo completo**.

---

## 1:00 – 1:50 · Fase 1, los dos verificadores *(lo más importante del video)*

**En pantalla:** la consola de eventos corriendo sola, la barra de progreso avanzando.

> «Fíjense en que la página no se congela: el pipeline corre en un hilo aparte y el navegador
> va recibiendo los eventos conforme ocurren.»

> «Primero detectó el dialecto: PostgreSQL, por puntaje. Y aquí hay un detalle: los patrones
> están **ponderados** —un `BIGSERIAL` vale más que un `UUID`— y se evalúan sobre el script
> **desnudo**, sin comentarios y con las cadenas vaciadas. Si no se hiciera, un comentario que
> mencione `AUTO_INCREMENT` sumaría puntos falsos a MySQL.»

> «Y noten esto: el script está roto, así que **no parsea en ningún dialecto**. El desempate por
> parseo queda neutralizado y aun así lo clasifica bien, solo con los patrones.»

**Señalar los dos verificadores en la consola:**

> «Verificador uno, `sqlglot`: encontró el error de sintaxis y disparó al agente, que lo
> corrigió. Verificador dos: ahora el DDL se ejecuta **de verdad** contra el contenedor de
> PostgreSQL. Aquí es donde cae el error semántico, el de la llave foránea. El error real del
> motor se le devuelve al agente y vuelve a intentar.»

> «La frase que resume el proyecto: `sqlglot` dice *esto está bien escrito*; PostgreSQL dice
> *esto se puede crear de verdad*. Y todo se deshace con `ROLLBACK`: la prueba no deja rastro.»

---

## 1:50 – 2:30 · Fases 2 y 3, el esquema y el conteo exacto

> «Fase dos: despliega el esquema y lee `information_schema`. El esquema no se adivina leyendo
> el texto del script, **se le pregunta al motor**: tablas, tipos, llaves primarias y foráneas
> reales.»

> «Fase tres, el poblado. Dos cosas que **no** se le dejan al prompt:»

**Señalar en la consola la línea del orden topológico.**

> «Uno: el orden de inserción lo calcula el código con el algoritmo de Kahn sobre las llaves
> foráneas reales. Padres antes que hijas, siempre.»

> «Dos: el conteo exacto. Después de insertar se hace un `SELECT COUNT(*)` y, si falta alguna
> fila, se vuelve a pedir **solo el déficit**. No se da por buena la palabra del agente.»

**Acción:** abrir la pestaña **Poblado** del visor de auditoría.

> «Aquí está la prueba: pedí cinco por tabla y hay cinco en cada una, y esa cifra sale de
> consultarle a la base, no de lo que dijo el modelo.»

---

## 2:30 – 3:15 · Fases 4, 5 y 6 — los tres paradigmas

**Acción:** abrir la pestaña **Modelado NoSQL**.

> «MongoDB: el agente decidió qué **embeber** y qué **referenciar**, y aquí está su
> justificación. No copió tabla por tabla, que sería traducir y no modelar.»

> «Cassandra: modelo desnormalizado orientado a consultas. Sin JOIN y sin llaves foráneas. Aquí
> se ve qué eligió como **partition key** y como **clustering key**, y qué consulta responde
> cada tabla.»

> «Neo4j: las entidades son nodos y las llaves foráneas son relaciones dirigidas. Y fíjense en
> esto —» *(si el script tiene tabla puente)* «— la tabla puente N:M **no** se convirtió en
> nodo, sino en una sola relación con sus propiedades. Eso es modelar un grafo, no copiar
> tablas.»

---

## 3:15 – 4:00 · Verificación en los cuatro destinos

> «Y ahora lo que de verdad importa: que esto no es lo que el agente dice que hizo, sino lo que
> las bases responden.»

**Acción rápida, una pestaña por motor:**

1. **DBeaver** → las tablas de `sandbox` con sus filas.
2. **MongoDB Compass** → la base `migracion_sandbox` con sus colecciones y documentos.
3. **Terminal** → `docker exec -it bd2_cassandra cqlsh -e "SELECT * FROM migracion_sandbox.<tabla> LIMIT 5;"`
4. **Neo4j Browser** → `MATCH (n)-[r]->(m) RETURN n, r, m` y mostrar el grafo dibujado.

> «Los cinco motores poblados a partir de un único script que llegó con errores. Todo
> reproducible con un `docker compose up`. Gracias.»

---

## Si el docente pregunta

**«¿Qué hace que esto sea un agente y no una llamada a una IA?»**
El lazo cerrado. El modelo propone y una herramienta determinista dispone: `sqlglot` revalida
cada corrección, el motor real revalida el DDL, el `SELECT COUNT(*)` revalida el poblado y el
conteo final revalida las tres migraciones. El modelo nunca tiene la última palabra.

**«¿Por qué dos verificadores y no uno?»**
Porque validan cosas distintas. `sqlglot` valida sintaxis sin conectarse a nada. El motor valida
semántica: que el tipo exista, que la tabla referenciada exista, que la longitud sea válida. Un
script puede pasar el primero y fallar el segundo — es justo el caso de
`postgres_con_errores.sql`.

**«¿Qué pasa si se acaba la cuota de Gemini en plena demostración?»**
Hay una cascada de proveedores en `agentes/llm.py`. Ante un 429 o un 404 rota primero de modelo
dentro de Gemini y después de proveedor. Todo el proyecto llama a una sola función, así que
añadir OpenRouter o Claude es escribir un método y una línea del `.env`.

**«¿Por qué en Neo4j el Cypher lo genera el código y no el modelo?»**
Porque los nodos son uno a uno con filas que **ya están verificadas** en el motor SQL. Pedirle
al modelo que reescriba esos datos solo añadiría una oportunidad de inventarlos. El criterio de
modelado sigue siendo suyo: él decide etiquetas, tipos de relación, sentido y qué tablas son
puentes.

**«¿Y si ejecuto el mismo script dos veces?»**
Funciona. `limpiar_esquema()` vacía el sandbox antes de cada despliegue, y la prueba del
verificador dos corre en un **esquema temporal aislado** — si corriera sobre `public`, la segunda
vez el motor diría «la tabla ya existe» y el agente intentaría corregir un script que está bien.

**«¿Dónde está la API key?»**
En el `.env`, que está en `.gitignore` y nunca se sube. En el código no hay ninguna clave.
`.env.example` es la plantilla, sin valores reales.

**«¿Por qué Django y no Tkinter?»**
Porque así la aplicación es el sexto servicio del `docker-compose`. Un compañero solo necesita
Docker: `docker compose up -d` y abrir el navegador. Sin instalar Python, ni `pip`, ni librerías
gráficas, y funciona igual en Windows, Mac y Linux.
