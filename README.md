# Taller sobre Agentes — De un script SQL a una arquitectura poliglota

**Asignatura:** Base de Datos
**Institución:** Politécnico Colombiano Jaime Isaza Cadavid
**Docente:** Manolo Pájaro Borrás

Proyecto en dos partes, encadenadas en un solo pipeline de agentes:

- **Parte I — `sql_reviewer.py`.** Detecta el dialecto de un script SQL (MySQL o
  PostgreSQL), valida su sintaxis, lo formatea, lo convierte entre dialectos y
  —cuando encuentra errores reales— los **corrige automáticamente mediante un
  agente** apoyado en la API de Gemini.
- **Parte II — `sql_to_nosql_agent.py`.** Toma ese script ya corregido, lo
  **despliega en un motor SQL real** sobre Docker, **verifica el esquema contra
  `information_schema`**, lo **puebla con datos coherentes** respetando la
  integridad referencial y, a partir de esos datos reales, **modela y puebla
  MongoDB y Apache Cassandra**.

> ¿Busca solo la parte II? Vaya a la **sección 7**.

---

## 1. Qué hace

| Capa | Herramienta | Responsabilidad |
|---|---|---|
| **Determinista** | `sqlglot` | Detectar dialecto, validar sintaxis, formatear, transpilar MySQL ↔ PostgreSQL |
| **Agente** | API de Gemini | Reparar errores de sintaxis reales y **revalidar** cada intento con `sqlglot` |

La capa determinista funciona **siempre**. La capa de agente es opcional: si no hay
`GEMINI_API_KEY` configurada, el programa igual detecta el dialecto, reporta el error
exacto de sintaxis y formatea o convierte los scripts válidos.

---

## 2. Instalación

```bash
pip install -r requirements.txt
```

Instala `sqlglot`, `google-genai` y `python-dotenv`.

### Configurar la API Key (opcional, para la autocorrección)

Obtenga una clave gratuita en <https://aistudio.google.com/apikey> y use **cualquiera**
de estas dos formas:

**Opción A — archivo `.env`** (recomendada, persiste entre sesiones):

```bash
copy .env.example .env      # Windows
cp .env.example .env        # Linux / macOS
```

Y edite el archivo reemplazando el valor:

```
GEMINI_API_KEY=AIza...su_clave_real
```

**Opción B — variable de entorno** (solo para la terminal actual):

```powershell
# Windows (PowerShell)
$env:GEMINI_API_KEY="tu_api_key_aqui"
```

```bash
# Linux / macOS
export GEMINI_API_KEY="tu_api_key_aqui"
```

> El archivo `.env` está excluido por `.gitignore` y **nunca** se sube al repositorio.

### Sobre el modelo

El enunciado del taller proponía `gemini-2.5-flash`, pero Google **ya lo retiró para las
cuentas nuevas**: la API responde `404 — This model is no longer available to new users`.
El programa usa `gemini-3.6-flash`, verificado como funcional. Si su clave no tiene
acceso a ese modelo, cambie la constante `MODELO_GEMINI` al inicio de `sql_reviewer.py`
(alternativas comprobadas: `gemini-3.5-flash`, `gemini-3.1-flash-lite`).

Para ver qué modelos admite su clave:

```bash
python -c "from google import genai; [print(m.name) for m in genai.Client().models.list()]"
```

---

## 3. Uso

### Modo 1 — Captura del script por teclado *(modo por defecto)*

```bash
python sql_reviewer.py
```

El programa pide que escriba o pegue el script SQL. Para terminar, escriba una línea
que diga únicamente `FIN` y pulse Enter. Luego pregunta, también por teclado, si desea
convertir el resultado a otro dialecto (Enter para conservar el detectado).

El resultado se guarda en `salida/script_corregido.sql`.

> Se usa la palabra centinela `FIN` en lugar del fin de archivo (`Ctrl+Z` en Windows,
> `Ctrl+D` en Linux) porque es más claro de usar y no se rompe al pegar un bloque de
> texto con varios saltos de línea.

### Modo 2 — Desde un archivo `.sql`

```bash
python sql_reviewer.py ejemplos/mysql_valido.sql
python sql_reviewer.py ejemplos/mysql_valido.sql postgres    # además transpila
```

El resultado se guarda junto al original como `<nombre>_corregido.sql`.

---

## 4. Cómo funciona internamente

### 4.1 Detección del dialecto — `detectar_dialecto()`

Combina **dos señales independientes**, lo cual es clave porque un script con errores
no se puede parsear y aun así hay que saber de qué motor es:

1. **Heurística léxica.** Dos listas de expresiones regulares con rasgos exclusivos de
   cada motor. Funcionan aunque el SQL esté roto, porque solo miran el texto:

   | MySQL | PostgreSQL |
   |---|---|
   | `` `identificadores` `` con backticks | `SERIAL` / `BIGSERIAL` |
   | `AUTO_INCREMENT` | operador de cast `::tipo` |
   | `ENGINE=InnoDB` | `ILIKE` |
   | `DEFAULT CHARSET` | `RETURNING` |
   | `UNSIGNED` | `JSONB`, `BYTEA`, `TIMESTAMPTZ`, `UUID` |
   | `TINYINT`, `LONGTEXT`, `DATETIME` | `ON CONFLICT` |
   | `IFNULL(...)` | `CREATE EXTENSION` |
   | `LIMIT offset, count` | bloques `$$ ... $$` |

   Cada patrón encontrado suma **1 punto** a su dialecto.

2. **Prueba de parseo.** Se intenta parsear el script con `sqlglot` bajo **ambos**
   dialectos. Si parsea en uno y falla en el otro, el ganador recibe **2 puntos** extra.
   Es un desempate fuerte: no es una suposición sobre el texto, es el parser diciendo
   "esto sí lo entiendo".

Gana el puntaje más alto. En caso de empate se asume MySQL.

### 4.2 Validación — `validar_sql()`

Llama a `sqlglot.parse(sql, read=dialecto)` dentro de un `try/except ParseError`.
`sqlglot` construye un **AST** (árbol de sintaxis abstracta) a partir del texto; si no
puede, lanza `ParseError` con el **mensaje, la línea y la columna exactos** del fallo.
Ese mensaje no se descarta: es justamente lo que después se le entrega al modelo.

### 4.3 Formateo y transpilación — `formatear_sql()`

`sqlglot.transpile(sql, read=origen, write=destino, pretty=True)` recorre el AST y lo
vuelve a escribir en el dialecto destino. Por eso un `LIMIT 0, 5` de MySQL se convierte
en `LIMIT 5 OFFSET 0` de PostgreSQL, y los backticks en comillas dobles: no es un
reemplazo de texto, es una **reescritura del árbol**.

### 4.4 El agente corrector — `corregir_con_ia()`

Aquí está el núcleo del taller. El ciclo es:

```
error del parser  ->  prompt a Gemini  ->  respuesta  ->  limpiar bloques markdown
                                                            |
                      <-- realimentar el NUEVO error --  validar con sqlglot
                                                            |
                                                      ¿válido? -> devolver formateado
```

Cuatro detalles que lo convierten en un **agente** y no en una simple llamada a una IA:

1. **El prompt incluye el error exacto del parser**, no solo el script. El modelo
   recibe evidencia concreta de qué falló y dónde.
2. **La respuesta del modelo no se acepta nunca por la cara.** Se vuelve a validar con
   `sqlglot`. La última palabra la tiene el parser, no el modelo.
3. **Si sigue fallando, se realimenta el nuevo error y se reintenta** (hasta 3 veces).
   Cada iteración parte del mejor intento anterior, no del original. El mismo ciclo
   absorbe los fallos temporales de la API (por ejemplo un `503` por saturación del
   modelo): consumen un reintento en lugar de abortar la ejecución.
4. **`limpiar_bloques_markdown()`** extrae el SQL de los bloques ` ```sql ` que los
   modelos tienden a añadir, porque esa envoltura rompería al parser.

Ese lazo cerrado *modelo → herramienta de verificación → modelo* es la definición
práctica de un agente: el LLM propone, la herramienta determinista dispone.

### 4.5 Degradación sin API Key

`corregir_con_ia()` revisa `GENAI_DISPONIBLE` (import exitoso de `google-genai`) y la
presencia de `GEMINI_API_KEY`. Si falta cualquiera de los dos, retorna sin intentar la
llamada y el programa informa el motivo, conservando intacta toda la capa determinista.

---

## 5. Casos de prueba incluidos

| Archivo | Escenario | Resultado esperado |
|---|---|---|
| `ejemplos/mysql_valido.sql` | MySQL correcto | Detecta MYSQL (10 a 0), formatea |
| `ejemplos/postgres_valido.sql` | PostgreSQL correcto | Detecta POSTGRES (0 a 8), formatea |
| `ejemplos/mysql_con_errores.sql` | MySQL con 3 errores | Detecta MYSQL (6 a 0) pese a no parsear, **dispara el agente** |
| `ejemplos/postgres_con_errores.sql` | PostgreSQL con 3 errores | Detecta POSTGRES (0 a 3) pese a no parsear, **dispara el agente** |

Los errores sembrados son: coma faltante entre columnas, paréntesis sin cerrar en el
tipo `DECIMAL`/`NUMERIC`, y una palabra reservada mal escrita (`WHRE` / `VALUE`).

---

## 6. Limitaciones conocidas

Vale la pena conocerlas porque son propias de la herramienta, no del programa:

- **La transpilación de DDL no es perfecta.** Al convertir MySQL → PostgreSQL,
  `sqlglot` arrastra cláusulas que no existen en el destino (`ENGINE=InnoDB`,
  `DEFAULT CHARACTER SET`) y traduce `INT UNSIGNED` como `UINT`, que PostgreSQL no
  reconoce. La transpilación es confiable para DML (`SELECT`, `INSERT`, `UPDATE`) y
  aproximada para DDL.
- **`sqlglot` es permisivo.** Cuando no soporta del todo una sentencia, en lugar de
  fallar la conserva como texto opaco (`Command`). Esos avisos se silencian en el
  programa para no ensuciar la salida, pero los `ParseError` reales sí se muestran.
- **La validación es sintáctica, no semántica.** `sqlglot` no se conecta a ninguna base
  de datos: no verifica que las tablas existan ni que los tipos sean coherentes.

---

## 7. Parte II — Pipeline poliglota hacia NoSQL

La segunda parte del taller encadena un **segundo agente** que toma el script ya
corregido y lo lleva hasta MongoDB y Cassandra pasando por un motor SQL real.

### 7.1 Levantar el entorno

`docker-compose.yml` define cuatro contenedores: dos motores SQL de origen y dos
motores NoSQL de destino.

```bash
docker compose up -d
docker compose ps
```

| Contenedor | Motor | Puerto en el host |
|---|---|---|
| `pg_validador` | PostgreSQL 16 | `5433` |
| `mysql_validador` | MySQL 8.0 | `3307` |
| `mongo_destino` | MongoDB 7 | `27017` |
| `cassandra_destino` | Cassandra 4.1 | `9042` |

> **Cassandra tarda entre 40 y 60 segundos** en aceptar conexiones después de
> arrancar. Espere a que `docker compose ps` la muestre como `healthy`.

Para apagar: `docker compose down` (conserva datos) o `docker compose down -v`
(borra también los volúmenes).

### 7.2 El flujo completo, encadenando los dos agentes

```bash
# 1. Agente I + verificación contra el motor real
python sql_reviewer_docker.py ejemplos/mysql_valido.sql postgres

# 2. Agente II: despliegue, poblado y migración a NoSQL
python sql_to_nosql_agent.py ejemplos/mysql_valido_corregido.sql postgres 8
```

El último argumento es cuántos registros se generan por tabla.

### 7.3 `sql_reviewer_docker.py` — el motor como segundo verificador

Esta es la pieza que une las dos partes, y conceptualmente es lo más interesante
que aporta la parte II:

> `sqlglot` dice *«esto está bien escrito»*.
> PostgreSQL dice *«esto se puede crear de verdad»*.

La validación de la parte I es **sintáctica**. Un script puede parsear perfecto y
aun así ser rechazado por el motor: un tipo que no existe, una FK que apunta a una
tabla inexistente, una longitud inválida. Aquí el verificador del lazo del agente
deja de ser un parser y pasa a ser **la propia base de datos**:

```
ejecutar en el motor  →  error real del motor  →  Gemini corrige  →  volver a ejecutar
```

Cómo se deshacen los cambios de la prueba:

- **PostgreSQL:** el DDL es transaccional, basta con `ROLLBACK`.
- **MySQL:** el DDL hace *commit* implícito, así que se usa una base de datos
  temporal (`validacion_tmp`) que se elimina al terminar.

### 7.4 `sql_to_nosql_agent.py` — las tres fases

| Fase | Qué hace | Por qué es confiable |
|---|---|---|
| **1** | Despliega el DDL y lee tablas, columnas y FKs desde `information_schema` | No supone el esquema leyendo el texto: **lo consulta al catálogo del motor** |
| **2** | Gemini genera `INSERT`s realistas; se ejecutan y se vuelven a leer | El prompt exige orden padre → hija para no violar la integridad referencial |
| **3A** | Modela y puebla **MongoDB** | Embebe relaciones 1:N dentro del documento padre; no copia tabla por tabla |
| **3B** | Modela y puebla **Cassandra** | Desnormaliza, elimina JOINs y define *partition key* y *clustering columns* |

Al terminar, el programa **vuelve a consultar los tres motores** e imprime cuántas
filas, documentos y registros quedaron realmente en cada uno. La evidencia no es lo
que el agente dice que hizo, sino lo que la base de datos responde.

### 7.5 Decisiones que se apartan del enunciado, y por qué

Tres cosas del código del enunciado no funcionan tal cual en un entorno actual:

1. **`cursor.execute(sql, multi=True)`** — el parámetro `multi` fue **eliminado**
   en `mysql-connector-python` 9.0. Se reemplazó por la función
   `dividir_sentencias()`, que parte el script por `;` ignorando los que aparecen
   dentro de cadenas, comentarios o bloques `$$`. La misma función reemplaza el
   `split(";")` ingenuo que el enunciado usaba para el CQL de Cassandra, que se
   rompía con cualquier texto que contuviera un punto y coma.
2. **`gemini-2.5-flash`** — retirado por Google para cuentas nuevas (404).
3. **Repetibilidad** — el enunciado no limpia el esquema, así que la segunda
   ejecución falla con *«relation already exists»*. Se añadió `limpiar_esquema()`,
   que vacía la base `sandbox` de los contenedores desechables antes de desplegar.

### 7.6 Limitaciones de la parte II

- Los contenedores son un **sandbox desechable**. `limpiar_esquema()` borra todo el
  esquema `public` de la base `sandbox` en cada ejecución: no apunte este programa
  a una base de datos real.
- Las credenciales de `docker-compose.yml` (`admin/secret`, `root/secret`) son de
  laboratorio y están en texto plano a propósito; no sirven para nada fuera de este
  entorno local.
- El modelado NoSQL lo propone el modelo y puede variar entre ejecuciones. Lo que
  **no** varía es que el resultado se inserta de verdad y se cuenta al final.

---

## 8. Estructura del proyecto

```
taller-agenteBD2/
├── sql_reviewer.py              # PARTE I  · revisor y corrector con sqlglot + Gemini
├── sql_reviewer_docker.py       # PARTE II · añade el motor real como 2.º verificador
├── sql_to_nosql_agent.py        # PARTE II · pipeline SQL -> MongoDB + Cassandra
├── docker-compose.yml           # PARTE II · PostgreSQL, MySQL, MongoDB y Cassandra
├── requirements.txt
├── .env.example                 # Plantilla de configuración (sin claves reales)
├── .gitignore
├── INTEGRANTES.md
├── ejemplos/
│   ├── mysql_valido.sql
│   ├── postgres_valido.sql
│   ├── mysql_con_errores.sql
│   └── postgres_con_errores.sql
├── docs/
│   ├── diagrama_flujo.md        # Diagramas de ambos agentes
│   ├── guion_video.md           # Guion para la sustentación oral
│   ├── presentacion_sustentacion.pptx
│   └── presentacion_sustentacion.pdf
└── salida/                      # Resultados generados (ignorado por git)
```
