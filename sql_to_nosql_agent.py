#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Taller sobre Agentes - PARTE II
Politecnico Colombiano Jaime Isaza Cadavid
Docente: Manolo Pajaro Borras

Segundo agente del taller. Toma el script SQL ya corregido por el agente de la
parte I (sql_reviewer.py) y ejecuta un pipeline poliglota completo:

  FASE 1  Despliega el esquema en PostgreSQL o MySQL (contenedores Docker) y
          verifica tablas, columnas y llaves foraneas REALES leyendolas del
          catalogo del motor (information_schema). No supone nada: consulta.

  FASE 2  Genera con Gemini sentencias INSERT realistas respetando el orden
          padre -> hija para no violar la integridad referencial, las ejecuta
          y vuelve a leer los registros ya insertados.

  FASE 3  A partir de esos datos reales modela y puebla automaticamente:
            3A  MongoDB   - diseno documental, embebiendo relaciones 1:N.
            3B  Cassandra - modelo desnormalizado orientado a consultas (CQL).

Cada fase alimenta a la siguiente con hechos verificados contra el motor, no
con suposiciones sobre el texto del script. Esa es la diferencia entre un
pipeline de agentes y una cadena de prompts.

Uso:
    python sql_to_nosql_agent.py <archivo_corregido.sql> <postgres|mysql> [registros]

Ejemplo:
    python sql_to_nosql_agent.py ejemplos/mysql_valido_corregido.sql postgres 8
"""

import json
import os
import re
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

import mysql.connector
import psycopg2
from cassandra.cluster import Cluster
from google import genai
from pymongo import MongoClient

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

Dialecto = Literal["postgres", "mysql"]

# El enunciado proponia "gemini-2.5-flash", retirado por Google para cuentas
# nuevas (responde 404). Se usa el mismo modelo que el agente de la parte I.
MODELO_GEMINI = "gemini-3.5-flash"

# La capa gratuita de Gemini permite 20 peticiones por modelo y por dia. Si el
# modelo principal se agota (429) o deja de estar disponible (404), el agente
# rota al siguiente en vez de abortar el pipeline a mitad de camino.
MODELOS_ALTERNATIVOS = ["gemini-3.1-flash-lite", "gemini-3.6-flash"]

_modelo_activo = MODELO_GEMINI


def generar(client: genai.Client, prompt: str) -> str:
    """
    Pide una respuesta a Gemini tolerando el agotamiento de cuota.

    Recorre el modelo principal y sus alternativas; el primero que responde
    queda fijado como modelo activo para las llamadas siguientes.
    """
    global _modelo_activo

    candidatos = [_modelo_activo] + [
        m for m in [MODELO_GEMINI] + MODELOS_ALTERNATIVOS if m != _modelo_activo
    ]
    ultimo_error = None

    for modelo in candidatos:
        try:
            respuesta = client.models.generate_content(model=modelo, contents=prompt)
        except Exception as e:
            texto = str(e)
            ultimo_error = texto
            if "429" in texto or "RESOURCE_EXHAUSTED" in texto or "404" in texto:
                print(f"  [Gemini] '{modelo}' no disponible (cuota o modelo retirado). Rotando...")
                continue
            raise
        if modelo != _modelo_activo:
            print(f"  [Gemini] Usando el modelo '{modelo}'.")
            _modelo_activo = modelo
        return respuesta.text or ""

    raise RuntimeError(
        f"Ningun modelo de Gemini respondio. Ultimo error: {ultimo_error}"
    )

CONFIG_SQL = {
    "postgres": {
        "host": "127.0.0.1",
        "port": 5433,
        "user": "admin",
        "password": "secret",
        "dbname": "sandbox",
    },
    "mysql": {
        "host": "127.0.0.1",
        "port": 3307,
        "user": "root",
        "password": "secret",
        "database": "sandbox",
    },
}

MONGO_URI = "mongodb://127.0.0.1:27017/"
MONGO_DB_NAME = "migracion_sandbox"
CASSANDRA_HOSTS = ["127.0.0.1"]
CASSANDRA_KEYSPACE = "migracion_sandbox"


# =========================================================================
# UTILIDADES
# =========================================================================
def serializar_valor(valor: Any) -> Any:
    """Convierte tipos SQL (Decimal, date, datetime) a tipos compatibles con JSON/Mongo."""
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, (bytes, bytearray)):
        return valor.decode("utf-8", errors="replace")
    return valor


def extraer_json(texto: str) -> Any:
    """Extrae un bloque JSON limpio desde la respuesta de Gemini."""
    match = re.search(r"```(?:json)?\s*(.*?)```", texto, re.IGNORECASE | re.DOTALL)
    crudo = match.group(1).strip() if match else texto.strip()
    return json.loads(crudo)


def extraer_bloque_codigo(texto: str, lenguaje: str) -> str:
    match = re.search(rf"```(?:{lenguaje})?\s*(.*?)```", texto, re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else texto.strip()


def dividir_sentencias(script: str) -> List[str]:
    """
    Divide un script en sentencias por ';', ignorando los ';' que aparezcan
    dentro de cadenas, comentarios o bloques dollar-quoted de PostgreSQL.

    Hace falta porque el parametro 'multi=True' de cursor.execute() fue
    ELIMINADO en mysql-connector-python 9.0, y porque partir el CQL con un
    split(';') ingenuo rompe cualquier texto que contenga un punto y coma.
    """
    sentencias: List[str] = []
    actual: List[str] = []
    i, n = 0, len(script)
    comilla = None       # ' o "
    dollar = None        # etiqueta $$ o $tag$
    comentario = None    # "linea" o "bloque"

    while i < n:
        c = script[i]
        par = script[i:i + 2]

        if comentario == "linea":
            if c == "\n":
                comentario = None
            actual.append(c)
            i += 1
            continue

        if comentario == "bloque":
            if par == "*/":
                actual.append("*/")
                i += 2
                comentario = None
            else:
                actual.append(c)
                i += 1
            continue

        if dollar:
            if script.startswith(dollar, i):
                actual.append(dollar)
                i += len(dollar)
                dollar = None
            else:
                actual.append(c)
                i += 1
            continue

        if comilla:
            actual.append(c)
            if c == comilla:
                if i + 1 < n and script[i + 1] == comilla:   # comilla escapada ''
                    actual.append(script[i + 1])
                    i += 2
                    continue
                comilla = None
            i += 1
            continue

        if par == "--":
            comentario = "linea"
            actual.append(c)
            i += 1
            continue
        if par == "/*":
            comentario = "bloque"
            actual.append(c)
            i += 1
            continue
        if c in ("'", '"'):
            comilla = c
            actual.append(c)
            i += 1
            continue

        etiqueta = re.match(r"\$[A-Za-z_]\w*\$|\$\$", script[i:])
        if etiqueta:
            dollar = etiqueta.group(0)
            actual.append(dollar)
            i += len(dollar)
            continue

        if c == ";":
            texto = "".join(actual).strip()
            if texto:
                sentencias.append(texto)
            actual = []
            i += 1
            continue

        actual.append(c)
        i += 1

    resto = "".join(actual).strip()
    if resto:
        sentencias.append(resto)
    return sentencias


def ejecutar_drenando(cur, sentencia: str) -> None:
    """
    Ejecuta una sentencia consumiendo cualquier resultado que devuelva.

    mysql-connector lanza "Unread result found" al cerrar el cursor si una
    sentencia produjo un result set que nadie leyo (le pasa, por ejemplo, a
    USE y a algunas sentencias administrativas).
    """
    cur.execute(sentencia)
    while True:
        try:
            if getattr(cur, "with_rows", False):
                cur.fetchall()
        except Exception:
            pass
        try:
            if not cur.nextset():
                break
        except Exception:
            break


def conectar_sql(dialecto: Dialecto):
    if dialecto == "postgres":
        return psycopg2.connect(**CONFIG_SQL["postgres"])
    return mysql.connector.connect(**CONFIG_SQL["mysql"])


def citar(tabla: str, dialecto: Dialecto) -> str:
    """Cita un identificador segun el motor, por si el nombre es una palabra reservada."""
    return f'"{tabla}"' if dialecto == "postgres" else f"`{tabla}`"


# =========================================================================
# FASE 1: EJECUTAR DDL Y VERIFICAR TABLAS Y RELACIONES (INFORMATION_SCHEMA)
# =========================================================================
def limpiar_esquema(dialecto: Dialecto) -> None:
    """
    Deja la base de datos sandbox vacia para que el pipeline sea repetible.

    Solo se aplica sobre la base 'sandbox' de los contenedores desechables que
    crea docker-compose.yml. Sin esto, la segunda ejecucion falla con
    'relation already exists'.
    """
    conn = conectar_sql(dialecto)
    try:
        if dialecto == "postgres":
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS public CASCADE;")
                cur.execute("CREATE SCHEMA public;")
        else:
            cur = conn.cursor()
            ejecutar_drenando(cur, "SET FOREIGN_KEY_CHECKS = 0;")
            cur.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = %s;",
                (CONFIG_SQL["mysql"]["database"],),
            )
            for (tabla,) in cur.fetchall():
                ejecutar_drenando(cur, f"DROP TABLE IF EXISTS `{tabla}`;")
            ejecutar_drenando(cur, "SET FOREIGN_KEY_CHECKS = 1;")
            conn.commit()
            cur.close()
        print(f"[Fase 1] Sandbox de {dialecto.upper()} limpiado (ejecucion repetible).")
    finally:
        conn.close()


def ejecutar_esquema_sql(sql: str, dialecto: Dialecto) -> None:
    """Despliega el DDL corregido por el agente de la parte I en el motor real."""
    conn = conectar_sql(dialecto)
    try:
        if dialecto == "postgres":
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute(sql)
        else:
            cur = conn.cursor()
            for sentencia in dividir_sentencias(sql):
                ejecutar_drenando(cur, sentencia)
            conn.commit()
            cur.close()
        print(f"[Fase 1] Esquema SQL ejecutado correctamente en {dialecto.upper()}.")
    finally:
        conn.close()


def inspeccionar_esquema(dialecto: Dialecto) -> Dict[str, Any]:
    """Lee tablas, columnas, tipos y llaves foraneas reales desde information_schema."""
    conn = conectar_sql(dialecto)
    esquema: Dict[str, Any] = {"tablas": {}, "relaciones": []}

    try:
        cur = conn.cursor()
        if dialecto == "postgres":
            # Columnas. Se consulta tambien is_identity y column_default para saber
            # que columnas las genera el motor y no deben recibir valor en el INSERT.
            cur.execute("""
                SELECT table_name, column_name, data_type, is_nullable,
                       is_identity, column_default
                FROM information_schema.columns
                WHERE table_schema = 'public'
                ORDER BY table_name, ordinal_position;
            """)
            for tabla, col, tipo, nullable, identidad, por_defecto in cur.fetchall():
                autogenerada = identidad == "YES" or (por_defecto or "").startswith("nextval")
                esquema["tablas"].setdefault(tabla, []).append({
                    "columna": col, "tipo": tipo, "nullable": nullable,
                    "autogenerada": autogenerada,
                })

            # Relaciones (Foreign Keys)
            cur.execute("""
                SELECT
                    tc.table_name AS tabla_hija,
                    kcu.column_name AS columna_fk,
                    ccu.table_name AS tabla_padre,
                    ccu.column_name AS columna_pk
                FROM information_schema.table_constraints AS tc
                JOIN information_schema.key_column_usage AS kcu
                    ON tc.constraint_name = kcu.constraint_name
                JOIN information_schema.constraint_column_usage AS ccu
                    ON ccu.constraint_name = tc.constraint_name
                WHERE tc.constraint_type = 'FOREIGN KEY'
                  AND tc.table_schema = 'public';
            """)
        else:
            db = CONFIG_SQL["mysql"]["database"]
            cur.execute("""
                SELECT table_name, column_name, data_type, is_nullable, extra
                FROM information_schema.columns
                WHERE table_schema = %s
                ORDER BY table_name, ordinal_position;
            """, (db,))
            for tabla, col, tipo, nullable, extra in cur.fetchall():
                autogenerada = "auto_increment" in (extra or "").lower()
                esquema["tablas"].setdefault(tabla, []).append({
                    "columna": col, "tipo": tipo, "nullable": nullable,
                    "autogenerada": autogenerada,
                })

            cur.execute("""
                SELECT
                    table_name AS tabla_hija,
                    column_name AS columna_fk,
                    referenced_table_name AS tabla_padre,
                    referenced_column_name AS columna_pk
                FROM information_schema.key_column_usage
                WHERE table_schema = %s
                  AND referenced_table_name IS NOT NULL;
            """, (db,))

        for hija, col_fk, padre, col_pk in cur.fetchall():
            esquema["relaciones"].append({
                "tabla_hija": hija,
                "columna_fk": col_fk,
                "tabla_padre": padre,
                "columna_pk": col_pk,
            })
        cur.close()
    finally:
        conn.close()

    print(
        f"[Fase 1] Verificadas {len(esquema['tablas'])} tablas y "
        f"{len(esquema['relaciones'])} relaciones (FKs)."
    )
    return esquema


# =========================================================================
# FASE 2: ALIMENTAR LAS TABLAS CON REGISTROS REALISTAS RESPETANDO FKs
# =========================================================================
def _intentar_insertar(sql_inserts: str, dialecto: Dialecto) -> Tuple[bool, Optional[str], int]:
    """Ejecuta un lote de INSERT en una transaccion. Devuelve (exito, error, n_sentencias)."""
    sentencias = dividir_sentencias(sql_inserts)
    conn = conectar_sql(dialecto)
    try:
        conn.autocommit = False
        cur = conn.cursor()
        for sentencia in sentencias:
            ejecutar_drenando(cur, sentencia)
        conn.commit()
        cur.close()
        return True, None, len(sentencias)
    except Exception as e:
        conn.rollback()
        return False, str(e).strip(), len(sentencias)
    finally:
        conn.close()


def poblar_tablas_con_ia(
    client: genai.Client,
    esquema: Dict[str, Any],
    dialecto: Dialecto,
    registros_por_tabla: int = 5,
    max_reintentos: int = 3,
) -> None:
    """
    Genera e inserta datos sinteticos coherentes.

    Aplica el mismo lazo de agente de la parte I, pero con el MOTOR como
    verificador: si el lote de INSERT es rechazado, el error real de la base de
    datos se le realimenta al modelo para que lo corrija y se reintenta. Todo el
    lote va en una transaccion, asi que un fallo no deja datos a medias.
    """
    base_prompt = f"""Eres un ingeniero de datos experto en {dialecto.upper()}.
Con base en el siguiente esquema real (tablas, columnas y llaves foraneas), genera sentencias INSERT validas para insertar {registros_por_tabla} registros realistas por cada tabla.

REGLAS ESTRICTAS:
1. Inserta PRIMERO las tablas padre y DESPUES las tablas hija para respetar todas las Foreign Keys.
2. Usa valores coherentes con cada tipo de dato y no violes restricciones UNIQUE o NOT NULL.
3. NUNCA des un valor a las columnas marcadas con "autogenerada": true. Son columnas IDENTITY o AUTO_INCREMENT y el motor las asigna solo. Omitelas de la lista de columnas del INSERT.
4. Para referenciar una fila padre desde una tabla hija, no inventes el id: usa una subconsulta sobre una columna UNICA del padre, por ejemplo (SELECT id FROM padre WHERE correo = 'x@y.com').
5. Devuelve UNICAMENTE las sentencias SQL INSERT validas para {dialecto.upper()}, sin explicaciones.

Esquema verificado:
{json.dumps(esquema, indent=2, ensure_ascii=False)}
"""

    prompt = base_prompt
    ultimo_error: Optional[str] = None

    for intento in range(1, max_reintentos + 1):
        sql_inserts = extraer_bloque_codigo(generar(client, prompt), "sql")

        exito, error, n = _intentar_insertar(sql_inserts, dialecto)
        if exito:
            print(
                f"[Fase 2] {n} sentencias INSERT ejecutadas correctamente "
                f"en {dialecto.upper()}."
                + (f" (corregido en el intento {intento})" if intento > 1 else "")
            )
            return

        ultimo_error = error
        print(f"  [Fase 2 · intento {intento}/{max_reintentos}] El motor rechazo el lote: {error}")
        prompt = f"""{base_prompt}

El intento anterior fue RECHAZADO por {dialecto.upper()} con este error exacto:
{error}

Script rechazado:
```sql
{sql_inserts}
```

Corrige la causa concreta de ese error y devuelve de nuevo UNICAMENTE las sentencias INSERT."""

    raise RuntimeError(
        f"No fue posible insertar datos sinteticos tras {max_reintentos} intentos. "
        f"Ultimo error: {ultimo_error}"
    )


def extraer_datos_reales(
    esquema: Dict[str, Any], dialecto: Dialecto
) -> Dict[str, List[Dict[str, Any]]]:
    """Lee todos los registros insertados en el motor SQL para enviarlos a NoSQL."""
    conn = conectar_sql(dialecto)
    datos: Dict[str, List[Dict[str, Any]]] = {}
    try:
        cur = conn.cursor()
        for tabla in esquema["tablas"]:
            cur.execute(f"SELECT * FROM {citar(tabla, dialecto)};")
            columnas = [desc[0] for desc in cur.description]
            filas = [
                {col: serializar_valor(val) for col, val in zip(columnas, fila)}
                for fila in cur.fetchall()
            ]
            datos[tabla] = filas
        cur.close()
    finally:
        conn.close()

    total = sum(len(f) for f in datos.values())
    print(f"[Fase 2] Extraidos {total} registros reales desde {dialecto.upper()}.")
    return datos


# =========================================================================
# FASE 3A: CREAR COLECCIONES Y DOCUMENTOS EN MONGODB
# =========================================================================
def migrar_a_mongodb(
    client: genai.Client,
    esquema: Dict[str, Any],
    datos_sql: Dict[str, List[Dict[str, Any]]],
) -> None:
    prompt = f"""Eres un arquitecto experto en MongoDB.
Transforma el siguiente esquema relacional y sus registros reales en un diseno documental optimo para MongoDB.
- Embebe relaciones 1:N pequenas dentro del documento padre cuando tenga sentido semantico (por ejemplo, detalle de items dentro de un pedido).
- Manten colecciones separadas cuando sean entidades principales independientes.

Devuelve UNICAMENTE un JSON valido con esta estructura exacta:
{{
  "nombre_coleccion_1": [ {{ ...documento... }}, {{ ... }} ],
  "nombre_coleccion_2": [ {{ ...documento... }} ]
}}

Esquema y relaciones:
{json.dumps(esquema, indent=2, ensure_ascii=False)}

Registros reales:
{json.dumps(datos_sql, indent=2, ensure_ascii=False)}
"""
    colecciones: Dict[str, List[Dict[str, Any]]] = extraer_json(generar(client, prompt) or "{}")

    mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000)
    db = mongo[MONGO_DB_NAME]
    try:
        for nombre_col, documentos in colecciones.items():
            db[nombre_col].drop()  # Limpia ejecuciones previas en el sandbox
            if documentos:
                db[nombre_col].insert_many(documentos)
            print(f"  [MongoDB] Coleccion '{nombre_col}' creada con {len(documentos)} documentos.")
    finally:
        mongo.close()


# ==============================================================================
# FASE 3B: CREAR KEYSPACE, TABLAS DESNORMALIZADAS E INSERTS EN CASSANDRA
# ==============================================================================
def migrar_a_cassandra(
    client: genai.Client,
    esquema: Dict[str, Any],
    datos_sql: Dict[str, List[Dict[str, Any]]],
) -> None:
    prompt = f"""Eres un arquitecto experto en Apache Cassandra (CQL 3).
A partir del siguiente esquema relacional y sus datos reales, disena un modelo desnormalizado orientado a consultas para Cassandra dentro del keyspace '{CASSANDRA_KEYSPACE}'.

REGLAS ESTRICTAS DE CQL:
1. NO uses JOINs ni FOREIGN KEY (Cassandra no los soporta).
2. Usa tipos validos de CQL: text, int, bigint, double, decimal, boolean, timestamp, uuid.
3. Define PRIMARY KEY con Partition Key y Clustering Columns adecuadas para consultas comunes.
4. Genera primero las sentencias CREATE TABLE IF NOT EXISTS y luego las sentencias INSERT INTO con los registros reales.
5. NO incluyas CREATE KEYSPACE ni USE; cada sentencia debe llevar el prefijo '{CASSANDRA_KEYSPACE}.nombre_tabla' y terminar en punto y coma (;).
6. Devuelve UNICAMENTE el script CQL puro, sin explicaciones.

Esquema y relaciones:
{json.dumps(esquema, indent=2, ensure_ascii=False)}

Registros reales:
{json.dumps(datos_sql, indent=2, ensure_ascii=False)}
"""
    script_cql = extraer_bloque_codigo(generar(client, prompt), "cql")

    cluster = Cluster(CASSANDRA_HOSTS)
    session = cluster.connect()
    try:
        session.execute(f"""
            CREATE KEYSPACE IF NOT EXISTS {CASSANDRA_KEYSPACE}
            WITH replication = {{'class': 'SimpleStrategy', 'replication_factor': 1}};
        """)

        sentencias = dividir_sentencias(script_cql)
        creadas, insertadas, fallidas = 0, 0, 0
        for stmt in sentencias:
            try:
                session.execute(stmt)
            except Exception as e:
                fallidas += 1
                print(f"  [Cassandra] Sentencia rechazada: {str(e)[:120]}")
                continue
            if stmt.upper().startswith("CREATE TABLE"):
                creadas += 1
            elif stmt.upper().startswith("INSERT"):
                insertadas += 1

        print(
            f"  [Cassandra] Keyspace '{CASSANDRA_KEYSPACE}': "
            f"{creadas} tablas CQL creadas y {insertadas} registros insertados."
            + (f" {fallidas} sentencias rechazadas." if fallidas else "")
        )
    finally:
        cluster.shutdown()


# =========================================================================
# VERIFICACION FINAL: CONTAR LO QUE QUEDO REALMENTE EN CADA MOTOR
# =========================================================================
def resumen_final(dialecto: Dialecto) -> None:
    """Cuenta lo que quedo en los tres motores consultandolos, no asumiendo."""
    print("-" * 70)
    print("VERIFICACION FINAL (consultando cada motor)")
    print("-" * 70)

    conn = conectar_sql(dialecto)
    try:
        cur = conn.cursor()
        if dialecto == "postgres":
            cur.execute("""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                ORDER BY table_name;
            """)
        else:
            cur.execute("""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = %s AND table_type = 'BASE TABLE'
                ORDER BY table_name;
            """, (CONFIG_SQL["mysql"]["database"],))
        for (tabla,) in cur.fetchall():
            cur.execute(f"SELECT COUNT(*) FROM {citar(tabla, dialecto)};")
            print(f"  [{dialecto.upper():8s}] tabla {tabla}: {cur.fetchone()[0]} filas")
        cur.close()
    finally:
        conn.close()

    mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000)
    try:
        db = mongo[MONGO_DB_NAME]
        for nombre in sorted(db.list_collection_names()):
            print(f"  [MongoDB ] coleccion {nombre}: {db[nombre].count_documents({})} documentos")
    finally:
        mongo.close()

    cluster = Cluster(CASSANDRA_HOSTS)
    session = cluster.connect()
    try:
        filas = session.execute(
            "SELECT table_name FROM system_schema.tables WHERE keyspace_name = %s;",
            (CASSANDRA_KEYSPACE,),
        )
        for fila in sorted(f.table_name for f in filas):
            total = session.execute(
                f"SELECT COUNT(*) FROM {CASSANDRA_KEYSPACE}.{fila};"
            ).one()[0]
            print(f"  [Cassandra] tabla {fila}: {total} filas")
    finally:
        cluster.shutdown()


# =========================================================================
# ORQUESTADOR PRINCIPAL
# =========================================================================
def ejecutar_pipeline_completo(
    ruta_sql_corregido: str, dialecto: Dialecto, registros: int = 5
) -> None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Error: configura la variable de entorno GEMINI_API_KEY (o el archivo .env).")
        sys.exit(1)

    archivo = Path(ruta_sql_corregido)
    if not archivo.exists():
        print(f"Error: no se encontro el archivo '{ruta_sql_corregido}'.")
        sys.exit(1)

    client = genai.Client(api_key=api_key)
    sql = archivo.read_text(encoding="utf-8")

    print("=" * 70)
    print(f"PIPELINE POLIGLOTA  ·  origen: {archivo.name}  ·  motor: {dialecto.upper()}")
    print("=" * 70)

    # 1. Crear tablas en SQL y verificar metadatos + relaciones
    limpiar_esquema(dialecto)
    ejecutar_esquema_sql(sql, dialecto)
    esquema = inspeccionar_esquema(dialecto)

    if not esquema["tablas"]:
        print("Error: el script no creo ninguna tabla; no hay nada que migrar.")
        sys.exit(1)

    # 2. Alimentar tablas relacionales con datos sinteticos coherentes
    poblar_tablas_con_ia(client, esquema, dialecto, registros_por_tabla=registros)
    datos_sql = extraer_datos_reales(esquema, dialecto)

    # 3. Construir y poblar colecciones en MongoDB y tablas en Cassandra
    print("[Fase 3] Generando modelos NoSQL en MongoDB y Cassandra...")
    migrar_a_mongodb(client, esquema, datos_sql)
    migrar_a_cassandra(client, esquema, datos_sql)

    resumen_final(dialecto)
    print("Pipeline completado exitosamente.")


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    if len(sys.argv) < 3 or sys.argv[2].lower() not in ("postgres", "mysql"):
        print("Uso: python sql_to_nosql_agent.py <archivo_corregido.sql> <postgres|mysql> [num_registros]")
        sys.exit(1)

    archivo_sql = sys.argv[1]
    motor: Dialecto = sys.argv[2].lower()  # type: ignore[assignment]
    cantidad = int(sys.argv[3]) if len(sys.argv) >= 4 else 5

    ejecutar_pipeline_completo(archivo_sql, motor, registros=cantidad)
