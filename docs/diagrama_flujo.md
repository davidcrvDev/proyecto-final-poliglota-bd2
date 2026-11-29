# Diagrama de flujo — Ciclo del agente corrector

> Para mostrar en la sustentación. GitHub renderiza estos diagramas automáticamente:
> basta con abrir este archivo en el repositorio y compartir pantalla.

## 1. Flujo general del programa

```mermaid
flowchart TD
    A[Inicio] --> B{¿Hay argumentos<br/>en la línea de comandos?}
    B -->|No| C[capturar_sql_por_teclado<br/>centinela FIN]
    B -->|Sí| D[revisar_y_corregir_script<br/>lee el archivo .sql]
    C --> E[procesar_sql]
    D --> E

    E --> F[detectar_dialecto]
    F --> G[validar_sql]
    G --> H{¿Sintaxis<br/>válida?}

    H -->|Sí| I[formatear_sql<br/>pretty + transpilación]
    H -->|No| J[corregir_con_ia<br/>AGENTE]

    J --> K{¿Logró<br/>corregirlo?}
    K -->|Sí| I
    K -->|No| L[Informa el motivo<br/>y termina]

    I --> M[Guardar resultado<br/>e imprimir en pantalla]

    style J fill:#ffe0b2,stroke:#e65100,stroke-width:3px
    style F fill:#e1f5fe,stroke:#01579b
    style G fill:#e1f5fe,stroke:#01579b
    style I fill:#e1f5fe,stroke:#01579b
```

Azul = capa determinista (`sqlglot`). Naranja = capa de agente (Gemini).

---

## 2. Detección del dialecto — dos señales independientes

```mermaid
flowchart LR
    A[Script SQL<br/>aunque esté roto] --> B[Señal 1:<br/>patrones léxicos<br/>regex]
    A --> C[Señal 2:<br/>intento de parseo<br/>en ambos dialectos]

    B --> D["backticks, AUTO_INCREMENT,<br/>ENGINE=, UNSIGNED...<br/>+1 punto a MySQL c/u"]
    B --> E["SERIAL, ::cast, ILIKE,<br/>JSONB, ON CONFLICT...<br/>+1 punto a PostgreSQL c/u"]

    C --> F{"¿Parsea en uno<br/>y falla en el otro?"}
    F -->|Sí| G[+2 puntos<br/>al que sí parsea]
    F -->|No| H[Sin desempate]

    D --> I[Suma de puntos]
    E --> I
    G --> I
    H --> I
    I --> J{"¿Quién tiene<br/>más puntos?"}
    J --> K[Dialecto detectado<br/>empate = MySQL]
```

**Por qué dos señales:** un script con errores de sintaxis **no parsea en ningún
dialecto**, así que la señal 2 queda neutralizada y solo los patrones léxicos pueden
identificarlo. Es exactamente el caso de `mysql_con_errores.sql`, que se detecta como
MySQL con 6 puntos a 0 pese a que `valido_mysql` y `valido_postgres` son ambos `False`.

---

## 3. El lazo del agente — lo que hay que explicar

```mermaid
flowchart TD
    A[ParseError de sqlglot<br/>mensaje + línea + columna] --> B[Construir el prompt:<br/>rol de DBA + dialecto +<br/>ERROR EXACTO + script]
    B --> C[Gemini<br/>genera una corrección]
    C --> D[limpiar_bloques_markdown<br/>quita las comillas ```sql]
    D --> E[validar_sql<br/>REVALIDACIÓN con sqlglot]
    E --> F{"¿Válido<br/>ahora?"}
    F -->|Sí| G[formatear_sql<br/>y devolver con éxito]
    F -->|No, e intentos < 3| H[Realimentar el NUEVO error<br/>sql_actual = candidato]
    H --> B
    F -->|No, agotó 3 intentos| I[Devolver fallo<br/>con el último error]

    style C fill:#ffe0b2,stroke:#e65100,stroke-width:3px
    style E fill:#c8e6c9,stroke:#1b5e20,stroke-width:3px
```

### La idea en una frase

> **El modelo propone, la herramienta determinista dispone.**

La respuesta de Gemini **nunca** se acepta sin verificar. Cada propuesta vuelve a pasar
por `sqlglot`, y si falla, el nuevo error se le devuelve al modelo para que reintente.
Ese lazo cerrado `generar → verificar → realimentar → reintentar` es lo que convierte el
programa en un **agente**, y no en una simple llamada a una IA.

---
---

# PARTE II — Pipeline poliglota hacia NoSQL

## 4. Los dos agentes encadenados

```mermaid
flowchart LR
    A[script.sql<br/>con errores] --> B["AGENTE I<br/>sql_reviewer_docker.py"]
    B --> C[script_corregido.sql]
    C --> D["AGENTE II<br/>sql_to_nosql_agent.py"]
    D --> E[(PostgreSQL<br/>o MySQL)]
    D --> F[(MongoDB)]
    D --> G[(Cassandra)]

    style B fill:#ffe0b2,stroke:#e65100,stroke-width:3px
    style D fill:#ffe0b2,stroke:#e65100,stroke-width:3px
    style E fill:#e1f5fe,stroke:#01579b
    style F fill:#c8e6c9,stroke:#1b5e20
    style G fill:#c8e6c9,stroke:#1b5e20
```

La salida de un agente es la entrada del siguiente, y **cada eslabón verifica contra
un sistema real** antes de pasar el testigo.

---

## 5. Dos verificadores, no uno

El aporte conceptual de la parte II: el lazo del agente ya no se cierra contra un
parser, sino contra **la base de datos misma**.

```mermaid
flowchart TD
    A[script.sql] --> B["VERIFICADOR 1<br/>sqlglot: ¿está bien escrito?"]
    B -->|error de sintaxis| C[Gemini corrige]
    C --> B
    B -->|sintaxis OK| D["VERIFICADOR 2<br/>el motor real: ¿se puede crear?"]
    D -->|rechazado por el motor| E[Gemini corrige<br/>con el error del MOTOR]
    E --> D
    D -->|creado sin errores| F[script_corregido.sql]

    style B fill:#e1f5fe,stroke:#01579b,stroke-width:3px
    style D fill:#c8e6c9,stroke:#1b5e20,stroke-width:3px
    style C fill:#ffe0b2,stroke:#e65100
    style E fill:#ffe0b2,stroke:#e65100
```

> `sqlglot` dice **«esto está bien escrito»**.
> PostgreSQL dice **«esto se puede crear de verdad»**.

La validación de la parte I es **sintáctica**. Un script puede parsear perfecto y aun
así ser rechazado por el motor: un tipo que no existe, una FK que apunta a una tabla
inexistente, una longitud inválida. Solo el motor sabe eso.

Cómo se deshace la prueba sin dejar basura:

| Motor | Técnica | Por qué |
|---|---|---|
| PostgreSQL | `ROLLBACK` | Su DDL **sí** es transaccional |
| MySQL | base temporal `validacion_tmp` que se elimina | Su DDL hace *commit* implícito |

---

## 6. Las tres fases del segundo agente

```mermaid
flowchart TD
    A[script_corregido.sql] --> B["FASE 1a · limpiar_esquema<br/>deja el sandbox vacío"]
    B --> C["FASE 1b · ejecutar_esquema_sql<br/>crea las tablas en el motor"]
    C --> D["FASE 1c · inspeccionar_esquema<br/>LEE information_schema"]
    D --> E{"¿Hay tablas?"}
    E -->|no| F[Aborta: nada que migrar]
    E -->|sí| G["FASE 2 · poblar_tablas_con_ia<br/>INSERTs padre → hija"]
    G --> H["extraer_datos_reales<br/>relee lo insertado"]
    H --> I["FASE 3A · migrar_a_mongodb<br/>embebe relaciones 1:N"]
    H --> J["FASE 3B · migrar_a_cassandra<br/>desnormaliza, sin JOINs"]
    I --> K["resumen_final<br/>CUENTA en los 3 motores"]
    J --> K

    style D fill:#e1f5fe,stroke:#01579b,stroke-width:3px
    style G fill:#ffe0b2,stroke:#e65100,stroke-width:3px
    style I fill:#ffe0b2,stroke:#e65100,stroke-width:3px
    style J fill:#ffe0b2,stroke:#e65100,stroke-width:3px
    style K fill:#c8e6c9,stroke:#1b5e20,stroke-width:3px
```

### Lo que hace confiable a cada fase

| Fase | La trampa fácil | Lo que hace este agente |
|---|---|---|
| **1** | Adivinar el esquema leyendo el texto del script | **Pregunta al catálogo** del motor (`information_schema`): tablas, columnas, tipos y FKs reales |
| **2** | Insertar en cualquier orden y violar las FKs | El prompt exige **tablas padre primero, hijas después**, y luego **relee** lo que quedó insertado |
| **3A** | Copiar cada tabla a una colección (una traducción ingenua) | **Embebe** las relaciones 1:N dentro del documento padre, como se modela de verdad en MongoDB |
| **3B** | Llevar el modelo relacional tal cual a CQL | **Desnormaliza**: sin JOINs ni FKs, con *partition key* y *clustering columns* pensadas para consultas |
| **Final** | Creer lo que el agente dice que hizo | **Vuelve a consultar los tres motores** e imprime cuántas filas, documentos y registros quedaron |

### La idea de la parte II en una frase

> **Verificación real, no supuesta.**

En la parte I el verificador era un parser. En la parte II son tres motores de base de
datos respondiendo consultas. El agente nunca afirma nada que no pueda comprobar.
