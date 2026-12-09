#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Las dos piezas de video del proyecto y su guion de voz.

Aqui vive UNA sola tabla de tiempos por pieza. De ella salen los subtitulos, el
guion en markdown, el teleprompter y la pagina de grabacion, asi que es
imposible que se desincronicen entre si.

  demo          la demostracion del sistema funcionando (4:30)
  presentacion  las cinco diapositivas de sustentacion (2:01)

Los tiempos no estan estimados: en la demo se midieron fotograma a fotograma
con cronometrar.py, y en la presentacion salen del propio montaje, que imprime
cuando se ve entera cada lamina.
"""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FINAL = RAIZ / "video" / "final"
DOCS = RAIZ / "docs"


# ---------------------------------------------------------------------------
# PIEZA 1 · la demostracion del sistema
# ---------------------------------------------------------------------------
GUION_DEMO = [
    (2.0, 10.8,
     "Este es el proyecto final de Bases de Datos Dos: una aplicación web que "
     "orquesta un flujo de seis agentes sobre contenedores Docker."),

    (11.0, 18.6,
     "Arriba, el semáforo: los cinco motores corriendo. Cargo un script que "
     "trae tres errores sembrados a propósito."),

    (19.0, 26.8,
     "Dos de sintaxis, y uno semántico: una llave foránea que apunta a una "
     "tabla que no existe. Pido cinco registros por tabla."),

    (27.2, 43.2,
     "Fase uno. Lo primero es detectar el dialecto. Los patrones están "
     "ponderados, y se evalúan sobre el script desnudo: sin comentarios y con "
     "las cadenas vaciadas, para que una palabra clave dentro de un comentario "
     "no sume puntos falsos."),

    (43.6, 51.6,
     "Y fíjense en que la página no se congela: el pipeline corre en un hilo "
     "aparte y los eventos van llegando conforme ocurren."),

    (52.0, 73.2,
     "Aquí está la idea central. El primer verificador es sqlglot: encuentra el "
     "error de sintaxis y dispara al agente. El segundo verificador es el motor "
     "real: el DDL se ejecuta de verdad contra el contenedor, dentro de una "
     "transacción que después se deshace con rollback. Ahí cae el error "
     "semántico."),

    (73.6, 91.2,
     "Fase dos: el esquema no se adivina leyendo el script, se le pregunta al "
     "motor. Fase tres: el orden de inserción lo calcula el código con el "
     "algoritmo de Kahn, y el conteo se verifica con un SELECT COUNT. "
     "Pipeline completado."),

    (91.8, 104.0,
     "Este es el visor de auditoría. El puntaje con el que decidió el motor, y "
     "cada patrón con su peso. El script no parsea en ningún dialecto y aun así "
     "lo clasifica bien."),

    (104.5, 117.0,
     "El script original frente al corregido por el agente, con su enlace de "
     "descarga. Y las tablas con sus llaves primarias y foráneas, leídas del "
     "catálogo del motor."),

    (117.5, 129.8,
     "Pedí cinco registros por tabla y hay cinco en cada una. Esa cifra no la "
     "dice el agente: sale de consultarle a la base."),

    (130.2, 144.0,
     "Y aquí la justificación de modelado de los tres agentes NoSQL: qué embebió "
     "Mongo, qué claves de partición eligió Cassandra, y cómo armó el grafo "
     "Neo4j."),

    (149.0, 169.5,
     "Ahora verificamos fuera de la aplicación. Esto es Neo4j Browser, "
     "conectándose a la instancia que corre en Docker."),

    (172.8, 184.2,
     "Pido el grafo completo con un MATCH de todos los nodos y relaciones."),

    (185.0, 201.5,
     "Quince nodos y diez relaciones. Cada entidad del modelo relacional se "
     "convirtió en un nodo con su etiqueta: Dueño, Mascota e Historial de "
     "citas."),

    (202.2, 211.5,
     "Y cada llave foránea, en una relación dirigida. El mismo dato que está en "
     "PostgreSQL, ahora navegable como grafo."),

    (213.0, 223.0,
     "Por último, la verificación desde la terminal. Los seis servicios en "
     "Docker, todos saludables."),

    (223.8, 243.5,
     "PostgreSQL, el origen: las tres tablas que creó el script ya corregido, y "
     "sus filas reales, con nombres y ciudades coherentes."),

    (244.2, 256.5,
     "MongoDB. Y este documento prueba la decisión de modelado: el agente "
     "embebió las mascotas dentro del dueño, y dentro de cada mascota, su "
     "historial de citas."),

    (257.2, 269.5,
     "Y Cassandra, desnormalizado: el dueño se repite junto a cada mascota, "
     "porque aquí no hay JOIN. Los cuatro destinos verificados. Gracias."),
]


# ---------------------------------------------------------------------------
# PIEZA 2 · la presentacion de cinco diapositivas
# ---------------------------------------------------------------------------
# Ventanas en las que cada lamina se ve ENTERA, segun imprime
# presentacion_video.py:
#   1 · 0.0–17.2    2 · 18.0–46.4   3 · 47.2–72.6
#   4 · 73.4–98.8   5 · 99.6–120.8
GUION_PRESENTACION = [
    # --- lamina 1 ---
    (1.5, 8.6,
     "Buenas. Este es el proyecto final de Bases de Datos Dos: persistencia "
     "políglota con agentes de inteligencia artificial."),
    (9.0, 16.6,
     "Cinco motores conviviendo. PostgreSQL y MySQL como origen relacional, y "
     "MongoDB, Cassandra y Neo4j como destinos."),

    # --- lamina 2 ---
    (19.0, 27.8,
     "La aplicación recibe un script SQL, con errores o sin ellos, y lo lleva "
     "hasta los tres paradigmas NoSQL."),
    (28.3, 38.3,
     "Son seis fases en secuencia. Cinco llevan agente. La segunda no: ahí el "
     "código despliega el esquema y lo lee del catálogo del motor."),
    (38.8, 45.8,
     "Y no son seis modelos distintos: es uno solo, invocado en cinco momentos "
     "con prompts distintos."),

    # --- lamina 3 ---
    (48.2, 56.8,
     "Esta es la idea que sostiene todo el proyecto. El modelo propone, pero "
     "nunca tiene la última palabra."),
    (57.3, 66.3,
     "Primero sqlglot comprueba que esté bien escrito. Después el motor real "
     "comprueba que se pueda crear de verdad."),
    (66.8, 72.0,
     "Y la prueba no deja rastro: PostgreSQL con rollback, MySQL con una base "
     "temporal."),

    # --- lamina 4 ---
    (74.2, 82.8,
     "El mismo dato se puede pensar de tres formas, y cada agente decide cuál "
     "le conviene."),
    (83.3, 92.3,
     "En Mongo la mascota vive dentro del dueño. En Cassandra el dueño se "
     "repite a propósito, porque ahí no hay JOIN."),
    (92.8, 98.2,
     "Y en Neo4j la llave foránea deja de ser una columna: pasa a ser la "
     "relación."),

    # --- lamina 5 ---
    (100.4, 109.4,
     "El resultado: seis servicios en Docker, el conteo exacto de registros "
     "verificado contra el motor, y cuarenta y nueve pruebas en verde."),
    (109.9, 119.6,
     "Y todo se levanta con un solo comando. Sin instalar Python ni nada más: "
     "solo Docker. Muchas gracias."),
]


# ---------------------------------------------------------------------------
PIEZAS = {
    "demo": {
        "titulo": "Demostración del sistema",
        "video": FINAL / "demostracion_proyecto_final_BD2.mp4",
        "teleprompter": FINAL / "demostracion_TELEPROMPTER.mp4",
        "con_voz": FINAL / "demostracion_CON_VOZ.mp4",
        "srt": DOCS / "guion_video.srt",
        "markdown": DOCS / "guion_video.md",
        "guion": GUION_DEMO,
    },
    "presentacion": {
        "titulo": "Presentación de sustentación",
        "video": FINAL / "presentacion_proyecto_final_BD2.mp4",
        "teleprompter": FINAL / "presentacion_TELEPROMPTER.mp4",
        "con_voz": FINAL / "presentacion_CON_VOZ.mp4",
        "srt": DOCS / "guion_presentacion.srt",
        "markdown": DOCS / "guion_presentacion.md",
        "guion": GUION_PRESENTACION,
    },
}


def obtener(nombre: str) -> dict:
    if nombre not in PIEZAS:
        raise SystemExit(
            f"Pieza desconocida: {nombre}. Opciones: {', '.join(PIEZAS)}"
        )
    return PIEZAS[nombre]
