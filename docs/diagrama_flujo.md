# Diagramas del flujo multi-agente

> Para mostrar en la sustentación. GitHub renderiza estos diagramas
> automáticamente: basta con abrir este archivo en el repositorio y compartir pantalla.

---

## 1. Arquitectura por capas

```mermaid
flowchart TB
    subgraph C1["CAPA 1 · PRESENTACIÓN · ui/"]
        V["views.py<br/>endpoints HTTP"]
        E["ejecuciones.py<br/>hilos de fondo"]
        W["index.html + app.js<br/>consola y visor de auditoría"]
    end

    subgraph C2["CAPA 2 · AGENTES · agentes/"]
        O["orquestador.py<br/>las 6 fases"]
        L["llm.py<br/>cascada de proveedores"]
        A1["revisor.py"]
        A2["verificador.py"]
        A3["poblador.py"]
        A4["migrador_mongo.py"]
        A5["migrador_cassandra.py"]
        A6["migrador_neo4j.py"]
    end

    subgraph C3["CAPA 3 · DATOS · db/"]
        CX["conexiones.py"]
        CA["catalogo.py"]
        ST["sqltools.py"]
    end

    W --> V --> E --> O
    O --> A1 & A2 & A3 & A4 & A5 & A6
    A1 & A3 & A4 & A5 & A6 --> L
    A1 & A2 & A3 --> ST
    A2 & A3 --> CX
    A3 & A4 & A5 & A6 --> CA
    CA --> CX

    style C1 fill:#1a2440,stroke:#4da3ff
    style C2 fill:#2a2140,stroke:#b490ff
    style C3 fill:#14301f,stroke:#3fcf8e
```

Las dependencias solo apuntan **hacia abajo**. La interfaz nunca abre una conexión y la capa de
datos nunca llama a un modelo.

---

## 2. Las seis fases

```mermaid
flowchart TD
    S["script.sql<br/>cargado en la interfaz"] --> F1

    F1["FASE 1 · Detección y corrección<br/>desnudar → patrones ponderados →<br/>sqlglot → motor real con ROLLBACK"]
    F1 --> F2["FASE 2 · Materialización<br/>desplegar DDL y leer<br/>information_schema"]
    F2 --> F3["FASE 3 · Poblado sintético<br/>orden topológico +<br/>conteo EXACTO verificado"]
    F3 --> F4["FASE 4 · MongoDB<br/>embebido vs referenciado"]
    F3 --> F5["FASE 5 · Cassandra<br/>desnormalizado query-driven"]
    F3 --> F6["FASE 6 · Neo4j<br/>nodos, relaciones y puentes N:M"]
    F4 & F5 & F6 --> VF["VERIFICACIÓN FINAL<br/>se cuenta consultando<br/>a los cinco motores"]

    style F1 fill:#ffe0b2,stroke:#e65100,color:#000
    style F3 fill:#ffe0b2,stroke:#e65100,color:#000
    style VF fill:#c8e6c9,stroke:#1b5e20,color:#000
```

---

## 3. Fase 1 — la detección, paso a paso

```mermaid
flowchart LR
    A["Script SQL<br/>aunque esté roto"] --> D["desnudar_sql()<br/>quita comentarios y<br/>vacía las cadenas"]
    D --> B["Señal 1<br/>patrones PONDERADOS"]
    A --> C["Señal 2<br/>parseo en ambos dialectos"]

    B --> B1["peso 3 · exclusivos<br/>AUTO_INCREMENT, ::cast, JSONB…"]
    B --> B2["peso 2 · característicos<br/>UNSIGNED, RETURNING…"]
    B --> B3["peso 1 · indicios débiles<br/>UUID, COLLATE utf8…"]

    C --> C1{"¿parsea en uno<br/>y falla en el otro?"}
    C1 -->|sí| C2["+4 al que sí parsea"]
    C1 -->|no| C3["sin desempate"]

    B1 & B2 & B3 & C2 & C3 --> P["suma de puntos"]
    P --> R["dialecto detectado<br/>empate = MySQL"]

    style D fill:#c8e6c9,stroke:#1b5e20,color:#000
```

**Por qué se desnuda primero:** sin eso, un comentario que diga
`-- aquí iría un AUTO_INCREMENT`, o un `INSERT` que guarde el texto
`'el cliente pidió ENGINE=InnoDB'`, sumarían puntos falsos a MySQL. Los backticks **no** se
tocan: son identificadores, no literales.

**Por qué dos señales:** un script con errores **no parsea en ningún dialecto**, así que la
señal 2 queda neutralizada y solo los patrones léxicos pueden identificarlo. Es exactamente el
caso de `mysql_con_errores.sql`, que se detecta como MySQL 19 a 0 pese a no parsear en ninguno.

---

## 4. Los dos verificadores

```mermaid
flowchart TD
    A["script.sql"] --> B["VERIFICADOR 1 · sqlglot<br/>¿está bien escrito?"]
    B -->|error de sintaxis| C["el agente corrige"]
    C --> B
    B -->|sintaxis OK| D["VERIFICADOR 2 · el motor real<br/>¿se puede crear de verdad?"]
    D -->|rechazado por el motor| E["el agente corrige<br/>con el error del MOTOR"]
    E --> D
    D -->|creado sin errores| F["script corregido"]

    style B fill:#e1f5fe,stroke:#01579b,color:#000
    style D fill:#c8e6c9,stroke:#1b5e20,color:#000
    style C fill:#ffe0b2,stroke:#e65100,color:#000
    style E fill:#ffe0b2,stroke:#e65100,color:#000
```

> `sqlglot` dice **«esto está bien escrito»**.
> PostgreSQL dice **«esto se puede crear de verdad»**.

| Motor | Cómo se deshace la prueba | Por qué |
|---|---|---|
| PostgreSQL | esquema temporal + `ROLLBACK` | Su DDL **sí** es transaccional |
| MySQL | base temporal `validacion_tmp` que se elimina | Su DDL hace *commit* implícito |

La prueba de PostgreSQL corre dentro de un **esquema temporal propio**, no sobre `public`. Sin
eso, en la segunda corrida del mismo script el motor respondería *«relation already exists»* por
las tablas de la corrida anterior, y el agente "corregiría" algo que no estaba roto.

---

## 5. Fase 3 — el conteo exacto

```mermaid
flowchart TD
    A["esquema verificado"] --> B["orden_topologico()<br/>algoritmo de Kahn<br/>sobre las FK reales"]
    B --> C["para cada tabla,<br/>en ese orden"]
    C --> D["leer los valores de llave<br/>que los PADRES ya tienen"]
    D --> E["el agente genera N INSERT<br/>eligiendo entre esos valores"]
    E --> F["ejecutar uno a uno,<br/>cada uno en su transacción"]
    F --> G["SELECT COUNT(*)"]
    G --> H{"¿son exactamente N?"}
    H -->|sí| I["siguiente tabla"]
    H -->|no| J["pedir SOLO el déficit,<br/>realimentando el error del motor"]
    J --> E

    style B fill:#c8e6c9,stroke:#1b5e20,color:#000
    style G fill:#c8e6c9,stroke:#1b5e20,color:#000
    style E fill:#ffe0b2,stroke:#e65100,color:#000
```

Tres decisiones y su motivo:

| Decisión | Por qué |
|---|---|
| El orden lo calcula el **código**, no el prompt | Pedírselo al modelo funciona *casi* siempre, y «casi siempre» no es un criterio de corrección |
| Se le entregan los valores de llave **reales** de los padres | El modelo elige entre identificadores que existen; no los inventa |
| Los `INSERT` van **uno a uno** | Si una fila choca con un `UNIQUE`, las demás sí entran. Con un lote todo-o-nada, un choque tiraría las 20 filas buenas y el conteo nunca convergería |

---

## 6. Fase 6 — el reparto en Neo4j

```mermaid
flowchart LR
    subgraph AG["EL AGENTE decide el MODELO"]
        A1["qué etiqueta lleva<br/>cada entidad"]
        A2["cómo se llama cada relación<br/>y hacia dónde apunta"]
        A3["qué tablas son<br/>PUENTES N:M"]
    end

    subgraph CO["EL CÓDIGO construye el GRAFO"]
        C1["MERGE de nodos con<br/>los datos reales"]
        C2["relaciones desde las FK<br/>verificadas"]
        C3["los puentes se vuelven<br/>una relación, no un nodo"]
    end

    AG --> CO --> V["contar nodos y relaciones<br/>preguntándole a Neo4j"]

    style AG fill:#ffe0b2,stroke:#e65100,color:#000
    style CO fill:#e1f5fe,stroke:#01579b,color:#000
    style V fill:#c8e6c9,stroke:#1b5e20,color:#000
```

Los nodos son 1:1 con filas ya verificadas en el motor SQL. Pedirle al modelo que reescriba esos
datos dentro de sentencias Cypher solo añadiría una oportunidad de inventarlos. El **criterio de
modelado** —que es lo que la rúbrica califica— sigue siendo del agente; la **fidelidad de los
datos** la garantiza el código.

Ejemplo real con `mysql_valido.sql`:

```
clientes, productos, pedidos   →  nodos :Cliente, :Producto, :Pedido
pedidos.cliente_id             →  (Pedido)-[:REALIZADO_POR]->(Cliente)
pedido_producto (tabla puente) →  (Pedido)-[:CONTIENE {cantidad, precio}]->(Producto)
```

La tabla puente **no** se convierte en nodo.

---

## 7. La cascada de proveedores de IA

```mermaid
flowchart TD
    P["llm.generar(prompt)"] --> G["Gemini<br/>gemini-3.5-flash"]
    G -->|429 · 404 · 503| G2["rotar de MODELO<br/>flash-lite, 3.6-flash"]
    G2 -->|todos agotados| O["rotar de PROVEEDOR<br/>OpenRouter"]
    O -->|no configurado| AN["Anthropic"]
    G -->|responde| R["respuesta"]
    G2 -->|responde| R
    O -->|responde| R
    AN -->|responde| R

    style P fill:#e1f5fe,stroke:#01579b,color:#000
    style R fill:#c8e6c9,stroke:#1b5e20,color:#000
```

La capa gratuita de Gemini permite 20 peticiones por modelo y día; el pipeline completo consume
entre 7 y 10. Quedarse sin cuota a mitad de una sustentación sería fatal, y por eso la rotación
es automática. Todo el proyecto llama a **una sola función**, así que añadir un proveedor no
cambia ningún otro archivo.

---

## 8. Cuando el modelo no devuelve JSON

```mermaid
flowchart LR
    A["prompt pidiendo JSON"] --> B["llm.generar()"]
    B --> C["extraer_json()<br/>bloque markdown → texto crudo →<br/>entre llaves → sin comas colgantes"]
    C -->|parsea| D["diseño validado"]
    C -->|no parsea| E["realimentar el error concreto<br/>y exigir solo el objeto JSON"]
    E --> B

    style C fill:#c8e6c9,stroke:#1b5e20,color:#000
    style E fill:#ffe0b2,stroke:#e65100,color:#000
```

Mismo principio que en todo el proyecto: **el modelo propone, una comprobación determinista
dispone**, y si falla se le devuelve el error para que reintente.

---

## La idea del proyecto en una frase

> **Verificación real, no supuesta.**

En cada fase hay una herramienta determinista o un motor de base de datos teniendo la última
palabra. El agente nunca afirma nada que no se pueda comprobar: al final el programa vuelve a
consultar los cinco motores e imprime lo que cada uno responde.
