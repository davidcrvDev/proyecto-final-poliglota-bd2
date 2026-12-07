# Proyecto Final — Persistencia Políglota con Agentes de IA

**Asignatura:** Bases de Datos II
**Institución:** Politécnico Colombiano Jaime Isaza Cadavid
**Docente:** Manolo Pájaro Borrás

Aplicación web que orquesta un **flujo multi-agente sobre contenedores Docker**. Recibe un
script SQL (MySQL o PostgreSQL), detecta su dialecto, valida y corrige sus errores, despliega
el esquema en un motor real, lo puebla con la cantidad exacta de registros que pida el usuario
y migra automáticamente esquema y datos hacia **tres paradigmas NoSQL**: documental (MongoDB),
columnar (Apache Cassandra) y de grafos (Neo4j).

---

## 1. Puesta en marcha

### Opción A — Solo Docker (recomendada, y la que deberían usar sus compañeros)

No hace falta tener Python, ni `pip`, ni instalar ninguna librería. Solo Docker.

```bash
git clone https://github.com/davidcrvDev/proyecto-final-poliglota-bd2.git
cd proyecto-final-poliglota-bd2

copy .env.example .env      # Windows
cp   .env.example .env      # Linux / macOS
# Edite .env y pegue su GEMINI_API_KEY

docker compose up -d --build
```

Espere a que los seis servicios aparezcan como `healthy`:

```bash
docker compose ps
```

> **Cassandra tarda entre 40 y 90 segundos** en aceptar conexiones la primera vez. El servicio
> `app` está configurado con `depends_on: service_healthy`, así que no arranca antes de tiempo.

Abra **<http://localhost:8000>**.

### Opción B — Desarrollo local (la app fuera del contenedor)

Útil para depurar. Los motores siguen en Docker.

```bash
docker compose up -d postgres_validador mysql_validador mongo_destino cassandra_destino neo4j_destino
pip install -r requirements.txt
python manage.py runserver
```

Los valores por defecto de `db/conexiones.py` ya apuntan a `127.0.0.1` con los puertos
publicados al host, así que no hay que cambiar nada.

### La API Key

Clave gratuita en <https://aistudio.google.com/apikey>. Va en el `.env`, que está excluido por
`.gitignore` y **nunca** se sube al repositorio:

```
GEMINI_API_KEY=AIza...su_clave_real
```

Sin clave, la aplicación arranca igual y la **capa determinista** sigue funcionando (detección
de dialecto, validación, formateo y transpilación). Lo que no puede hacer es corregir ni poblar,
porque eso es trabajo de los agentes.

---

## 2. Qué hay dentro

| Servicio | Motor | Puerto en el host | Para qué se usa |
|---|---|---|---|
| `app` | Django 5 | **8000** | Interfaz web |
| `postgres_validador` | PostgreSQL 16 | 5433 | Motor SQL de origen |
| `mysql_validador` | MySQL 8 | 3307 | Motor SQL de origen |
| `mongo_destino` | MongoDB 7 | 27017 | Destino documental |
| `cassandra_destino` | Cassandra 4.1 | 9042 | Destino columnar |
| `neo4j_destino` | Neo4j 5 | 7474 / 7687 | Destino de grafos |

---

## 3. Arquitectura por capas

La guía exige separar interfaz, agentes y conexiones. El proyecto está organizado así:

```
proyecto-final-poliglota-bd2/
├── manage.py                     punto de entrada de Django
├── docker-compose.yml            los 6 servicios
├── Dockerfile                    imagen de la app
│
├── config/                       proyecto Django (settings, urls, wsgi)
│
├── ui/                     ◀──── CAPA 1 · PRESENTACIÓN
│   ├── views.py                  endpoints; no sabe nada de SQL ni de IA
│   ├── ejecuciones.py            registro de corridas en hilos de fondo
│   ├── templates/ui/index.html
│   └── static/ui/                estilos.css · app.js
│
├── agentes/                ◀──── CAPA 2 · LÓGICA DE LOS AGENTES
│   ├── llm.py                    cascada de proveedores de IA
│   ├── revisor.py                agente 1 · detección y corrección sintáctica
│   ├── verificador.py            el motor real como segundo verificador
│   ├── poblador.py               agente 2 · poblado con conteo exacto
│   ├── migrador_mongo.py         agente 3 · diseño documental
│   ├── migrador_cassandra.py     agente 4 · diseño columnar
│   ├── migrador_neo4j.py         agente 5 · diseño de grafos
│   └── orquestador.py            las 6 fases en secuencia
│
├── db/                     ◀──── CAPA 3 · ACCESO A DATOS
│   ├── conexiones.py             conexiones a los 5 motores, todo desde .env
│   ├── catalogo.py               information_schema + orden topológico
│   └── sqltools.py               utilidades de texto SQL
│
├── ejemplos_sql/                 batería de scripts de prueba
├── pruebas/                      pruebas de la capa determinista
├── docs/                         diagramas, guion e informe
└── cli.py                        el mismo pipeline por terminal (para depurar)
```

Una dependencia solo puede apuntar hacia abajo: `ui/` → `agentes/` → `db/`. La interfaz nunca
abre una conexión y la capa de datos nunca llama a un modelo.

---

## 4. Las seis fases del flujo

### Fase 1 · Detección estricta y corrección SQL

Tres cosas, en este orden:

1. **Desnudar el script.** `desnudar_sql()` elimina los comentarios y vacía el contenido de las
   cadenas. Sin esto, un comentario que diga `-- aquí iría un AUTO_INCREMENT` o un `INSERT` que
   guarde el texto `'el cliente pidió ENGINE=InnoDB'` sumarían puntos falsos a MySQL. Los
   backticks **no** se tocan: son identificadores, no literales.

2. **Patrones ponderados.** No todas las señales valen lo mismo:

   | Peso | Significado | Ejemplos |
   |---|---|---|
   | **3** | exclusivo del motor | `AUTO_INCREMENT`, backticks, `BIGSERIAL`, `::cast`, `ILIKE`, `JSONB`, `ON CONFLICT` |
   | **2** | muy característico | `UNSIGNED`, `IFNULL()`, `DATETIME`, `RETURNING`, bloques `$$` |
   | **1** | indicio débil | `COLLATE utf8…`, `UUID` |

   A eso se suma un **desempate por parseo** que vale 4: se intenta parsear con `sqlglot` en
   ambos dialectos y, si entiende uno y falla en el otro, el ganador se lleva los puntos. Es la
   señal más fuerte porque no es una suposición sobre el texto, es el parser diciendo *«esto sí
   lo entiendo»*. Cuando el script está roto no parsea en ninguno, el desempate se neutraliza y
   deciden solo los patrones: por eso el sistema acierta el motor incluso con scripts inválidos.

3. **Los dos verificadores.**

   > `sqlglot` dice **«esto está bien escrito»**.
   > PostgreSQL dice **«esto se puede crear de verdad»**.

   La validación de `sqlglot` es **sintáctica**. Un script puede parsear perfecto y aun así ser
   rechazado por el motor: un tipo que no existe, una FK que apunta a una tabla inexistente, una
   longitud inválida. Por eso el DDL se ejecuta **de verdad** contra el contenedor y el error
   real del motor se le realimenta al agente.

   | Motor | Cómo se deshace la prueba | Por qué |
   |---|---|---|
   | PostgreSQL | `ROLLBACK` | Su DDL **sí** es transaccional |
   | MySQL | base temporal `validacion_tmp` que se elimina | Su DDL hace *commit* implícito |

### Fase 2 · Materialización e inspección de relaciones

El DDL corregido se despliega en el sandbox y el esquema **se le pregunta al motor**, no se
deduce del texto: `information_schema` devuelve tablas, columnas, tipos, nulabilidad, columnas
autogeneradas, llaves primarias, restricciones `UNIQUE` y llaves foráneas.

La consulta de FK de PostgreSQL pasa por `referential_constraints` y empareja por
`ordinal_position`, para que una FK compuesta no produzca un producto cartesiano — que es el
error clásico al unir `key_column_usage` con `constraint_column_usage` a secas.

### Fase 3 · Poblado sintético con integridad referencial

Dos exigencias de la rúbrica se resuelven aquí, y **ninguna se deja en manos del prompt**:

- **Orden topológico.** Lo calcula `orden_topologico()` con el algoritmo de Kahn sobre las FK
  reales. Las autorreferencias (`empleado.jefe_id → empleado.id`) se ignoran como arista; un
  ciclo real no pierde tablas, se anexan al final.
- **Cantidad exacta.** Las tablas se pueblan **una por una** en ese orden. Después de cada lote
  se hace `SELECT COUNT(*)` y, si falta, se vuelve a pedir **solo el déficit**. No se da por
  buena la palabra del agente.

Además, a cada tabla hija se le entregan los valores de llave que **sus padres ya tienen en la
base**. El modelo no inventa identificadores: elige entre los que existen de verdad.

Los `INSERT` se ejecutan **uno a uno**, cada uno en su transacción. Es deliberado: si una fila
choca con un `UNIQUE`, las demás sí entran. Con un lote todo-o-nada, un único choque tiraría las
20 filas buenas y el conteo exacto nunca convergería.

### Fase 4 · MongoDB — documental

El agente decide qué **embeber** y qué **referenciar** a partir de las relaciones reales:
relaciones 1:N fuertes van embebidas como subdocumento; entidades independientes y relaciones
N:M van en colecciones separadas con referencia por identificador. Devuelve además la
**justificación** de cada decisión, que la interfaz muestra en el visor de auditoría.

### Fase 5 · Cassandra — columnar

En Cassandra no se modela por entidades sino por **consultas**. Sin `JOIN` y sin llaves foráneas:
los datos se desnormalizan a propósito. El agente entrega el CQL y, por separado, qué eligió como
**partition key** y como **clustering key** y qué consulta responde cada tabla.

### Fase 6 · Neo4j — grafos

Reparto deliberado de responsabilidades:

- **El agente decide el modelo**: qué etiqueta lleva cada entidad, cómo se llama cada relación,
  en qué sentido apunta, y cuáles tablas son realmente **tablas puente N:M** que no merecen ser
  nodos sino relaciones.
- **El código construye el Cypher** con los datos reales, parametrizado.

Los nodos son 1:1 con filas ya verificadas en el motor SQL; pedirle al modelo que reescriba esos
datos dentro de sentencias Cypher solo añadiría una oportunidad de inventarlos. El criterio de
modelado —que es lo que la rúbrica califica— sigue siendo del agente; la fidelidad de los datos
la garantiza el código.

### Verificación final

El programa **vuelve a consultar los cinco motores** e imprime cuántas filas, documentos, filas
CQL, nodos y relaciones quedaron realmente. La evidencia no es lo que el agente dice que hizo,
sino lo que la base de datos responde.

---

## 5. La cascada de proveedores de IA

La capa gratuita de Gemini permite 20 peticiones por modelo y por día. Quedarse sin cuota a
mitad de una sustentación sería fatal, así que `agentes/llm.py` implementa una cascada:

```
LLM_PROVIDERS=gemini                  # solo Gemini (por defecto)
LLM_PROVIDERS=gemini,openrouter       # si Gemini falla, baja a OpenRouter
LLM_PROVIDERS=gemini,anthropic        # si Gemini falla, baja a Claude
```

Ante un `429`, `404`, `503` o una cuota agotada, rota primero de **modelo** dentro del mismo
proveedor y después de **proveedor**, sin abortar el pipeline. La interfaz muestra en vivo cuál
está respondiendo.

Todo el proyecto llama a una sola función —`llm.generar(prompt)`—, así que añadir un proveedor
nuevo es escribir su método `_invocar()` y añadirlo a `LLM_PROVIDERS`. **Ningún otro archivo
cambia.** `ProveedorOpenRouter` y `ProveedorAnthropic` están declarados con las instrucciones
exactas en su docstring; solo falta el cuerpo.

---

## 6. Scripts de prueba incluidos

| Archivo | Tablas | Qué demuestra |
|---|---|---|
| `ejemplos_sql/mysql_valido.sql` | 4 | Detección por patrones de MySQL. Incluye **tabla puente N:M** (`pedido_producto`), ideal para ver a Neo4j convertirla en relación y a Mongo embeber el detalle |
| `ejemplos_sql/postgres_valido.sql` | 4 | Detección por patrones de PostgreSQL (`BIGSERIAL`, `JSONB`, `TIMESTAMPTZ`) |
| `ejemplos_sql/mysql_con_errores.sql` | 3 | 3 errores de **sintaxis**: dispara el verificador 1 y el agente corrector |
| `ejemplos_sql/postgres_con_errores.sql` | 3 | 2 errores de sintaxis **+ 1 semántico** (FK a una tabla que no existe): obliga a entrar al **verificador 2**, el motor real |

Todos declaran PK y FK, como exige la guía.

---

## 7. Cómo verificar la evidencia en cada motor

```bash
# PostgreSQL
docker exec -it bd2_postgres psql -U admin -d sandbox -c "\dt"

# MySQL
docker exec -it bd2_mysql mysql -uroot -psecret sandbox -e "SHOW TABLES;"

# MongoDB
docker exec -it bd2_mongo mongosh migracion_sandbox --eval "db.getCollectionNames()"

# Cassandra
docker exec -it bd2_cassandra cqlsh -e "DESCRIBE KEYSPACE migracion_sandbox;"
```

**Neo4j Browser:** <http://localhost:7474> (usuario `neo4j`, contraseña `proyectobd2`).
Para ver el grafo completo:

```cypher
MATCH (n)-[r]->(m) RETURN n, r, m
```

**DBeaver:** `localhost:5433` (PostgreSQL, `admin`/`secret`) o `localhost:3307`
(MySQL, `root`/`secret`), base `sandbox`.

---

## 8. Pruebas

```bash
python -m unittest discover -s pruebas -t . -v
```

Cubren la **capa determinista**, que debe funcionar siempre, sin red ni API key: el desnudado
del SQL, la detección ponderada de dialecto, la división de sentencias, el orden topológico, la
validación del rango 1–50 y que los scripts de ejemplo cumplen lo que exige la guía.

---

## 9. Decisiones que se apartan de lo obvio, y por qué

1. **`cursor.execute(sql, multi=True)` no existe.** El parámetro `multi` fue **eliminado** en
   `mysql-connector-python` 9.0. Se reemplazó por `dividir_sentencias()`, que parte el script
   por `;` ignorando los que aparecen dentro de cadenas, comentarios o bloques `$$`. La misma
   función sustituye al `split(";")` ingenuo del CQL, que se rompía con cualquier texto que
   contuviera un punto y coma.

2. **`gemini-2.5-flash` fue retirado** por Google para cuentas nuevas (responde 404). Se usa el
   flash vigente, configurable desde el `.env`.

3. **Repetibilidad.** `limpiar_esquema()` vacía la base `sandbox` antes de cada despliegue. Sin
   esto, la segunda ejecución falla con *«relation already exists»* — y en una sustentación en
   vivo no hay segunda oportunidad.

4. **Django sin base de datos.** `DATABASES` va vacío y se omiten `sessions`, `auth` y `admin`.
   Los cinco motores se manejan con sus drivers nativos desde `db/`, porque el objetivo
   académico es trabajar cada paradigma con su propio lenguaje. No hay migraciones que correr ni
   `sqlite3` que aparezca de la nada.

5. **El pipeline corre en un hilo.** Tarda minutos; dentro de la petición HTTP el navegador
   quedaría colgado. La vista devuelve un id de corrida y el navegador consulta
   `/api/estado/<id>/?desde=N` cada segundo, recibiendo solo los eventos nuevos.

---

## 10. Limitaciones conocidas

- Los contenedores son un **sandbox desechable**. `limpiar_esquema()` borra todo el esquema
  `public` de la base `sandbox` en cada ejecución: **no apunte este programa a una base real.**
- Las credenciales de los motores viven en el `.env` y son de laboratorio. La única credencial
  que la guía prohíbe exponer —`GEMINI_API_KEY`— nunca toca el código ni el repositorio.
- **El modelado NoSQL lo propone el agente y puede variar entre ejecuciones.** Lo que no varía
  es que el resultado se inserta de verdad y se cuenta al final consultando a cada motor.
- La transpilación de DDL entre dialectos es aproximada: `sqlglot` es confiable para DML y
  arrastra cláusulas sin equivalente (`ENGINE=InnoDB`) al convertir DDL.
- El registro de ejecuciones vive en memoria del proceso: al reiniciar la app se pierde el
  historial de corridas. Es deliberado — es una herramienta de laboratorio de un solo usuario.
