# Guion para la sustentación en video

**Duración objetivo:** 8 a 10 minutos.
**Lo que se evalúa:** que el programa funcione **y** que usted explique **cómo funciona
internamente**. La explicación pesa más que la demo.

### Antes de grabar — lista de 8 chequeos

1. Terminal abierta en `C:\Users\USUARIO\taller-agenteBD2`.
2. Letra de la terminal grande (en Windows Terminal: `Ctrl` + rueda del ratón).
3. Archivo `.env` con la API Key ya configurada (**no lo muestre en pantalla**).
4. `python sql_reviewer.py ejemplos\mysql_con_errores.sql` probado una vez, para
   confirmar que hay internet y cuota disponible.
5. Abiertos: la **presentación** (`docs/presentacion_sustentacion.pdf`) y, en el
   editor, `sql_reviewer.py` y `sql_to_nosql_agent.py`.
6. Cierre Slack, WhatsApp y notificaciones.
7. **Parte II:** Docker Desktop abierto y `docker compose up -d` ya ejecutado.
8. **Parte II:** `docker compose ps` mostrando los 4 contenedores en `healthy`.
   Cassandra tarda entre 40 y 60 segundos: no empiece a grabar antes.

---

## Minuto 0:00 – 0:45 · Presentación

> «Buenas, soy **[su nombre]**, del grupo conformado por **[integrantes]**, para el
> taller sobre agentes de la asignatura Base de Datos.
>
> Lo que construimos es un **revisor y corrector de scripts SQL**. Recibe un script,
> detecta automáticamente si es MySQL o PostgreSQL, valida su sintaxis, y si encuentra
> errores los corrige usando un agente apoyado en la API de Gemini. Además puede
> convertir un script de un motor al otro.
>
> La idea central, y es lo que quiero explicar hoy, es que esto **no es simplemente
> mandarle el código a una IA**. Hay dos capas: una determinista con la librería
> `sqlglot`, y una capa de agente. Y la capa determinista es la que manda.»

---

## Minuto 0:45 – 2:00 · El diagrama (abra `docs/diagrama_flujo.md`)

Muestre el **diagrama 1** y recórralo con el cursor:

> «El programa puede recibir el SQL de dos formas: **capturado por teclado**, que es el
> modo por defecto, o desde un archivo `.sql`. Ambas entradas caen en la misma función
> `procesar_sql`.
>
> De ahí el flujo es siempre el mismo: **detectar dialecto**, **validar sintaxis**, y
> ahí se bifurca. Si el script es válido, se formatea y, si uno lo pidió, se transpila
> al otro motor. Si **no** es válido, entra el agente corrector —la caja naranja—.
>
> Lo azul es `sqlglot`, puro determinismo. Lo naranja es el modelo. Fíjense que el
> agente, cuando termina, **vuelve a entrar al flujo azul**. Nunca se sale del control
> de la herramienta.»

---

## Minuto 2:00 – 3:30 · Demo 1: detección de dialecto

```powershell
python sql_reviewer.py ejemplos\mysql_valido.sql
```

Señale la línea del dialecto detectado:

> «Detectó MySQL con **10 puntos contra 0**. Esa puntuación sale de combinar **dos
> señales independientes**.
>
> La primera son **patrones léxicos**: expresiones regulares que buscan rasgos
> exclusivos de cada motor. Aquí encontró backticks, `AUTO_INCREMENT`, `ENGINE=InnoDB`,
> `UNSIGNED`, `DATETIME`, `IFNULL`, `LIMIT` con offset y coma. Cada uno suma un punto.
>
> La segunda señal es más fuerte: el programa **intenta parsear el script con los dos
> dialectos**. Vean que dice `valido_mysql: True` y `valido_postgres: False`. Como
> parsea en uno y falla en el otro, el ganador se lleva **2 puntos extra**. No es una
> suposición sobre el texto: es el parser diciendo "esto sí lo entiendo".»

Ahora el mismo archivo, pero convertido:

```powershell
python sql_reviewer.py ejemplos\mysql_valido.sql postgres
```

> «Mismo script, ahora transpilado a PostgreSQL. Los backticks pasaron a comillas
> dobles y el `DATETIME` de MySQL se volvió `TIMESTAMP`.
>
> Y esto es importante: **no es un reemplazo de texto**. `sqlglot` construye un **AST**,
> un árbol de sintaxis abstracta, lo recorre, y lo vuelve a escribir con las reglas del
> motor destino. Por eso entiende equivalencias que un buscar-y-reemplazar jamás
> pillaría, como que el `LIMIT 0, 10` de MySQL equivale a `LIMIT 10 OFFSET 0`.»

---

## Minuto 3:30 – 6:00 · Demo 2: el agente *(la parte importante)*

Primero muestre el archivo roto:

```powershell
type ejemplos\mysql_con_errores.sql
```

> «Este script tiene tres errores sembrados a propósito: falta una coma entre dos
> columnas, falta cerrar el paréntesis del `DECIMAL`, y `WHERE` está mal escrito como
> `WHRE`.»

Ejecútelo:

```powershell
python sql_reviewer.py ejemplos\mysql_con_errores.sql
```

**Pause en la línea del dialecto** y diga:

> «Primero, algo que vale la pena notar: **detectó MySQL con 6 a 0 aunque el script no
> parsea en ningún dialecto** —vean que `valido_mysql` y `valido_postgres` son los dos
> `False`—. Como la prueba de parseo queda neutralizada, **los patrones léxicos son los
> que salvan la detección**. Por eso están las dos señales y no solo una.»

**Pause en la línea del error** y diga:

> «Y aquí está la clave de todo. `sqlglot` no dice "hay un error": dice **qué** error,
> en **qué línea** y en **qué columna**, y hasta subraya el fragmento.
>
> Ese mensaje **no se descarta**. Se le entrega al modelo dentro del prompt.»

Ahora abra `sql_reviewer.py` en la función `corregir_con_ia` y muestre el prompt:

> «Miren el prompt: le damos un rol —"eres un DBA experto en MySQL"—, le decimos que
> mantenga la lógica intacta, que devuelva únicamente SQL... y le pasamos **el error
> exacto del parser**. El modelo no está adivinando qué está mal: tiene la evidencia.»

Baje a la validación y marque el ciclo `for`:

> «Y esto es lo que hace que sea un **agente** y no un chatbot. Son cuatro cosas:
>
> **Uno:** la respuesta pasa por `limpiar_bloques_markdown`, porque los modelos tienden
> a envolver el código en bloques con triple comilla y eso rompería al parser.
>
> **Dos**, y es lo más importante: la respuesta del modelo **se vuelve a validar con
> `sqlglot`**. Nunca se acepta por la cara. La última palabra la tiene el parser, no el
> modelo.
>
> **Tres:** si el resultado sigue fallando, se toma **el nuevo error** y se le devuelve
> al modelo. Reintenta hasta tres veces, y cada intento parte del mejor candidato
> anterior, no del original.
>
> **Cuatro:** si agota los tres intentos, falla de forma honesta y lo reporta.
>
> Ese lazo cerrado —generar, verificar con una herramienta, realimentar el error,
> reintentar— es la definición práctica de un agente. **El modelo propone, la
> herramienta determinista dispone.**»

Muestre el resultado corregido en pantalla.

---

## Minuto 6:00 – 7:30 · Demo 3: captura por teclado *(requisito de la entrega)*

```powershell
python sql_reviewer.py
```

Escriba o pegue, por ejemplo:

```sql
SELECT id, nombre FROM `usuarios` WHERE activo = 1 LIMIT 0, 5;
```

Luego escriba `FIN`, Enter, y al preguntar el dialecto escriba `postgres`.

> «Este es el modo por defecto: **captura del script por teclado**. Se termina
> escribiendo `FIN` en una línea.
>
> Usamos una palabra centinela en vez del fin de archivo —`Ctrl+Z` en Windows— porque
> es más claro y no se rompe al pegar un bloque con varios saltos de línea.
>
> Vean que detectó MySQL por los backticks y el `LIMIT` con coma, y al convertirlo a
> PostgreSQL ese `LIMIT 0, 5` se volvió `LIMIT 5 OFFSET 0`. El resultado también queda
> guardado en `salida/script_corregido.sql`.»

---

## Minuto 7:30 – 8:30 · Degradación sin API Key

```powershell
$env:GEMINI_API_KEY=""
python sql_reviewer.py ejemplos\postgres_valido.sql
python sql_reviewer.py ejemplos\postgres_con_errores.sql
```

> «Una última cosa que pedía el taller: **sin API Key el programa sigue siendo útil**.
>
> Con un script válido hace todo su trabajo: detecta PostgreSQL —aquí 8 a 0 por el
> `BIGSERIAL`, el `JSONB`, el `TIMESTAMPTZ`, el `ILIKE`, el `ON CONFLICT`, el
> `RETURNING`— y lo formatea.
>
> Con un script roto detecta el dialecto, **reporta el error exacto**, y al llegar al
> agente informa con claridad que no hay clave configurada, en vez de reventar. Eso se
> maneja con la bandera `GENAI_DISPONIBLE`, que se activa en un `try/except ImportError`
> al inicio del archivo, más la verificación de la variable de entorno.»

Restaure la clave antes de seguir: `$env:GEMINI_API_KEY="su_clave"`.

---

## Minuto 8:30 – 9:30 · Cierre

> «Para cerrar, lo esencial del taller en tres ideas:
>
> **Primera:** combinar un LLM con una herramienta determinista es mucho más confiable
> que usar cualquiera de los dos por separado. `sqlglot` solo detecta errores pero no
> los arregla; el modelo solo propone pero puede equivocarse. Juntos, uno propone y el
> otro verifica.
>
> **Segunda:** un agente se define por el **lazo de realimentación**, no por usar una
> IA. Lo que hace agente a este programa es que el resultado del modelo se verifica y,
> si falla, el error vuelve a entrar como entrada.
>
> **Tercera**, y es honestidad sobre los límites: la validación es **sintáctica, no
> semántica**. `sqlglot` no se conecta a ninguna base de datos, así que no verifica que
> las tablas existan ni que los tipos tengan sentido. Y la transpilación de DDL es
> aproximada: al pasar de MySQL a PostgreSQL arrastra cláusulas como `ENGINE=InnoDB`
> que no existen en el destino. Para DML —`SELECT`, `INSERT`, `UPDATE`— sí es confiable.
>
> Muchas gracias.»

---

## Si el docente pregunta

**«¿Por qué esto es un agente y no una llamada a una IA?»**
Por el lazo cerrado: la salida del modelo se verifica con una herramienta externa
(`sqlglot`) y, si falla, el error se realimenta como nueva entrada hasta 3 veces. Un
chatbot responde una vez y se acabó; este programa itera hasta que un verificador
independiente aprueba el resultado.

**«¿Qué es un AST?»**
Árbol de sintaxis abstracta: la representación estructurada del código. `sqlglot` lee el
texto del SQL y construye un árbol donde cada nodo es una construcción del lenguaje
(un `SELECT`, una columna, una condición). Transpilar es recorrer ese árbol y volver a
escribirlo con las reglas de otro motor.

**«¿Por qué dos métodos para detectar el dialecto?»**
Porque se complementan justo donde el otro falla. La prueba de parseo es la señal fuerte,
pero **se cae cuando el script tiene errores** (no parsea en ninguno). Ahí los patrones
léxicos son lo único que queda. Se ve en `mysql_con_errores.sql`: 6 a 0 con ambos
`valido_*` en `False`.

**«¿Qué pasa si el modelo devuelve algo peor?»**
No importa, porque no se acepta: `validar_sql` lo rechaza y el ciclo reintenta con el
nuevo error. Si tras 3 intentos no hay un script válido, el programa falla
explícitamente y muestra el último error en lugar de entregar algo roto.

**«¿Por qué `max_reintentos = 3`?»**
Es un tope de seguridad: cada intento cuesta una llamada a la API. En la práctica los
errores de sintaxis típicos se resuelven en el primero; el límite evita un ciclo infinito
y un gasto innecesario si el script está irrecuperablemente dañado.

**«¿Se puede cambiar de modelo?»**
Sí, está en la constante `MODELO_GEMINI` al inicio del archivo. La lógica del agente es
independiente del modelo: lo que sostiene la calidad es el verificador, no el proveedor.

**«¿Por qué no usó el `gemini-2.5-flash` del enunciado?»**
Porque Google ya lo retiró para cuentas nuevas: al llamarlo, la API responde
`404 — This model is no longer available to new users`. Lo verificamos listando los
modelos disponibles para nuestra clave y usamos `gemini-3.6-flash`, que sí responde.
Es un cambio de una línea precisamente porque el agente no depende del modelo.

**«¿Y si se cae la API en mitad de la corrección?»**
Está contemplado. Durante las pruebas nos respondió un `503` por saturación del modelo.
El manejo de excepciones no aborta: registra el fallo, consume un reintento y vuelve a
intentar, porque esos errores son temporales. Solo si se agotan los tres intentos
reporta el fallo.

---
---

# PARTE II — Pipeline poliglota hacia NoSQL

Continúa el mismo video. Añade entre 6 y 7 minutos.

---

## Minuto 9:30 – 10:30 · Qué añade la parte II

Muestre el diagrama de los dos agentes encadenados (diapositiva de la parte II).

> «Hasta aquí teníamos un agente que corrige SQL. La segunda parte del taller
> engancha un **segundo agente** que toma ese script ya corregido y lo lleva hasta
> una arquitectura poliglota completa.
>
> Lo despliega en un motor SQL real, verifica el esquema contra el catálogo de la
> base de datos, lo puebla con datos coherentes respetando las llaves foráneas, y
> con esos datos reales modela y puebla **MongoDB** y **Apache Cassandra**.
>
> Todo corre en Docker: cuatro contenedores.»

```powershell
docker compose ps
```

> «PostgreSQL en el 5433, MySQL en el 3307, MongoDB en el 27017 y Cassandra en el
> 9042. Los cuatro en estado *healthy*. Cassandra es la lenta: tarda casi un minuto
> en aceptar conexiones.»

---

## Minuto 10:30 – 11:45 · Dos verificadores, no uno *(el concepto clave)*

Muestre la diapositiva de los dos verificadores.

> «Y aquí está el salto conceptual de la segunda parte.
>
> En la primera parte, el verificador del lazo del agente era `sqlglot`, un parser.
> Pero un parser solo valida **sintaxis**. Un script puede estar perfectamente
> escrito y aun así ser rechazado por el motor: un tipo de dato que no existe, una
> llave foránea que apunta a una tabla inexistente, una longitud inválida.
>
> Así que en la parte II metimos un **segundo verificador**, que es la base de datos
> misma:
>
> **`sqlglot` dice "esto está bien escrito". PostgreSQL dice "esto se puede crear de
> verdad".**»

```powershell
python sql_reviewer_docker.py ejemplos\mysql_valido.sql postgres
```

> «Fíjense en la salida: Verificador 1, sqlglot. Verificador 2, el motor real.
>
> Y si el motor lo rechaza, el error **del motor** se le devuelve a Gemini para que
> corrija, y se vuelve a intentar. Es el mismo lazo de la parte I, pero ahora
> realimentado con un error mucho más fuerte.
>
> Un detalle de implementación que vale la pena: para probar sin ensuciar la base,
> en PostgreSQL ejecutamos dentro de una transacción y hacemos `ROLLBACK`, porque su
> DDL **sí** es transaccional. En MySQL eso no sirve, porque el DDL hace *commit*
> implícito, así que usamos una base temporal que borramos al terminar.»

---

## Minuto 11:45 – 13:15 · Fase 1 — el esquema no se supone, se consulta

```powershell
python sql_to_nosql_agent.py ejemplos\mysql_valido_corregido.sql postgres 8
```

Deje correr y vaya narrando. Al aparecer la línea de la Fase 1:

> «Primero limpia el sandbox, para que el pipeline sea repetible. Luego ejecuta el
> DDL y, lo importante, **lee el esquema desde `information_schema`**.
>
> Esto es una decisión de diseño, no un detalle. Lo fácil habría sido adivinar las
> tablas leyendo el texto del script con expresiones regulares. En vez de eso, le
> **preguntamos al catálogo del propio motor**: qué tablas quedaron, con qué
> columnas, de qué tipos y con qué llaves foráneas.
>
> El agente trabaja con el esquema **exacto que quedó creado**, no con el que él
> cree que creó.»

---

## Minuto 13:15 – 14:15 · Fase 2 — poblar sin romper la integridad

> «Ahora Gemini genera los `INSERT`. Y el prompt tiene una regla que es la que
> evita el desastre: **insertar primero las tablas padre y después las hijas**.
>
> Si insertara en cualquier orden, la primera fila hija con una llave foránea
> apuntando a un padre que todavía no existe haría fallar toda la transacción.
>
> Y fíjense que después de insertar, el programa **vuelve a leer** los registros
> desde la base. No le pasa a MongoDB lo que el modelo *dijo* que insertó: le pasa
> lo que la base de datos *tiene*.»

---

## Minuto 14:15 – 15:45 · Fase 3 — modelar en cada paradigma, no traducir

> «Y aquí viene lo que diferencia esto de una migración ingenua.
>
> Lo fácil sería copiar cada tabla a una colección y cada tabla a una tabla CQL. Eso
> no es migrar: es calcar un modelo relacional en motores que no son relacionales.
>
> **En MongoDB** el prompt le pide que **embeba** las relaciones uno-a-muchos dentro
> del documento padre cuando tenga sentido semántico. Un pedido con sus ítems
> adentro, que es como se modela de verdad en Mongo.
>
> **En Cassandra** le pide lo contrario: **desnormalizar**. Sin JOINs y sin llaves
> foráneas, porque Cassandra no los soporta, y definiendo una *partition key* y unas
> *clustering columns* pensadas para las consultas que uno espera hacer.
>
> Son dos paradigmas distintos y el agente modela para cada uno, no traduce.»

---

## Minuto 15:45 – 16:30 · Verificación final y cierre

Muestre el bloque `VERIFICACIÓN FINAL` de la salida.

> «Y para terminar, el programa **vuelve a consultar los tres motores** y cuenta:
> cuántas filas quedaron en cada tabla SQL, cuántos documentos en cada colección de
> Mongo, cuántos registros en cada tabla de Cassandra.
>
> Eso es lo que cierra la idea de todo el taller: **la evidencia no es lo que el
> agente dice que hizo, es lo que la base de datos responde cuando se le pregunta.**
>
> En la parte I el verificador era un parser. En la parte II son tres motores de
> base de datos. Y en ambos casos el principio es el mismo: el modelo propone, la
> herramienta verifica.
>
> Muchas gracias.»

---

## Si el docente pregunta — Parte II

**«¿Por qué leer `information_schema` en vez de parsear el script?»**
Porque el script dice lo que se *pidió* crear; `information_schema` dice lo que
*quedó* creado. El motor puede normalizar tipos, aplicar valores por defecto o
rechazar parte del DDL. Solo el catálogo refleja la realidad.

**«¿Por qué MongoDB embebe y Cassandra desnormaliza? ¿No es lo mismo?»**
No. Embeber es **anidar** un subdocumento dentro del padre, y aprovecha que Mongo lee
un documento completo de una vez. Desnormalizar en Cassandra es **duplicar** datos en
varias tablas, una por patrón de consulta, porque Cassandra no hace JOINs y solo
consulta eficientemente por la *partition key*.

**«¿Qué pasa si se ejecuta dos veces?»**
Funciona. `limpiar_esquema()` vacía el sandbox SQL, Mongo hace `drop()` de cada
colección y Cassandra usa `CREATE TABLE IF NOT EXISTS` con inserciones que
sobrescriben por clave primaria. Sin eso, la segunda corrida fallaría con
*«relation already exists»*.

**«¿Por qué `multi=True` no aparece en el código, si el enunciado lo usaba?»**
Porque ese parámetro **fue eliminado** en `mysql-connector-python` 9.0 y nosotros
tenemos la 26. Lo reemplazamos por una función propia, `dividir_sentencias()`, que
parte el script por `;` ignorando los que están dentro de cadenas, comentarios o
bloques `$$`. La misma función reemplaza el `split(";")` del CQL, que se rompía con
cualquier texto que tuviera un punto y coma.

**«¿Es seguro apuntar esto a una base de datos?»**
No, y es deliberado: es un **sandbox desechable**. `limpiar_esquema()` borra el
esquema completo en cada ejecución. Está pensado para los contenedores que crea
nuestro `docker-compose.yml`, nunca para una base real.
