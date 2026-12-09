# Guion de voz — Presentación de sustentación

**Video:** `video/final/presentacion_proyecto_final_BD2.mp4` · 2 min 1 s · sin audio

> Se genera con `python video/guion.py` desde la misma tabla que produce los subtítulos, así que **nunca pueden desincronizarse**.

## Cómo grabar

1. **`presentacion_TELEPROMPTER.mp4`** — el mismo video con el guion escrito abajo. Lo reproduces, lees lo que aparece, y ya está sincronizado.

2. **`guion_presentacion.srt`** — subtítulos para cargar sobre el video limpio.

3. **`python video/locutar.py --pieza presentacion`** — graba tu voz sincronizada con la imagen; luego `python video/poner_voz.py --pieza presentacion` la pega.

Son **236 palabras** en 13 intervenciones, a 135 palabras por minuto. Ritmo tranquilo.

---

## El guion

| # | Entra | Sale | Qué decir |
|---|---|---|---|
| 1 | **0:01.50** | 0:08.60 | Buenas. Este es el proyecto final de Bases de Datos Dos: persistencia políglota con agentes de inteligencia artificial. |
| 2 | **0:09.00** | 0:16.60 | Cinco motores conviviendo. PostgreSQL y MySQL como origen relacional, y MongoDB, Cassandra y Neo4j como destinos. |
| 3 | **0:19.00** | 0:27.80 | La aplicación recibe un script SQL, con errores o sin ellos, y lo lleva hasta los tres paradigmas NoSQL. |
| 4 | **0:28.30** | 0:38.30 | Son seis fases en secuencia. Cinco llevan agente. La segunda no: ahí el código despliega el esquema y lo lee del catálogo del motor. |
| 5 | **0:38.80** | 0:45.80 | Y no son seis modelos distintos: es uno solo, invocado en cinco momentos con prompts distintos. |
| 6 | **0:48.20** | 0:56.80 | Esta es la idea que sostiene todo el proyecto. El modelo propone, pero nunca tiene la última palabra. |
| 7 | **0:57.30** | 1:06.30 | Primero sqlglot comprueba que esté bien escrito. Después el motor real comprueba que se pueda crear de verdad. |
| 8 | **1:06.80** | 1:12.00 | Y la prueba no deja rastro: PostgreSQL con rollback, MySQL con una base temporal. |
| 9 | **1:14.20** | 1:22.80 | El mismo dato se puede pensar de tres formas, y cada agente decide cuál le conviene. |
| 10 | **1:23.30** | 1:32.30 | En Mongo la mascota vive dentro del dueño. En Cassandra el dueño se repite a propósito, porque ahí no hay JOIN. |
| 11 | **1:32.80** | 1:38.20 | Y en Neo4j la llave foránea deja de ser una columna: pasa a ser la relación. |
| 12 | **1:40.40** | 1:49.40 | El resultado: seis servicios en Docker, el conteo exacto de registros verificado contra el motor, y cuarenta y nueve pruebas en verde. |
| 13 | **1:49.90** | 1:59.60 | Y todo se levanta con un solo comando. Sin instalar Python ni nada más: solo Docker. Muchas gracias. |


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
