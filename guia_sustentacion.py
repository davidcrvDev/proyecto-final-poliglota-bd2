#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Genera la guia paso a paso para la sustentacion en vivo, en formato .docx

Es el documento que se lleva impreso o en una segunda pantalla el dia de la
sustentacion: que abrir antes, donde hacer clic cuando el docente entregue su
script, que decir en cada momento y que hacer si algo falla.

Uso:
    python guia_sustentacion.py
"""

import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm

RAIZ = Path(__file__).resolve().parent
DESTINO = RAIZ / "ENTREGA" / "Guia_sustentacion_en_vivo.docx"

AZUL = RGBColor(0x0F, 0x3C, 0x6E)
AZUL_CLARO = RGBColor(0x1A, 0x5F, 0xA8)
VERDE = RGBColor(0x1B, 0x6E, 0x44)
ROJO = RGBColor(0xA8, 0x2A, 0x2A)
GRIS = RGBColor(0x55, 0x60, 0x70)


# ---------------------------------------------------------------------------
def sombrear(celda, color: str) -> None:
    """Pinta el fondo de una celda. python-docx no lo expone directamente."""
    elemento = OxmlElement("w:shd")
    elemento.set(qn("w:fill"), color)
    celda._tc.get_or_add_tcPr().append(elemento)


def titulo(doc, texto: str, nivel: int = 1):
    h = doc.add_heading(texto, level=nivel)
    for r in h.runs:
        r.font.color.rgb = AZUL if nivel == 1 else AZUL_CLARO
    return h


def parrafo(doc, texto: str, negrita=False, color=None, tam=10.5, espacio=4):
    p = doc.add_paragraph()
    r = p.add_run(texto)
    r.bold = negrita
    r.font.size = Pt(tam)
    if color:
        r.font.color.rgb = color
    p.paragraph_format.space_after = Pt(espacio)
    return p


def codigo(doc, texto: str):
    """Bloque monoespaciado con fondo, para comandos que se copian tal cual."""
    tabla = doc.add_table(rows=1, cols=1)
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    celda = tabla.cell(0, 0)
    sombrear(celda, "F2F6FB")
    celda.text = ""
    for i, linea in enumerate(texto.strip().split("\n")):
        p = celda.paragraphs[0] if i == 0 else celda.add_paragraph()
        r = p.add_run(linea)
        r.font.name = "Consolas"
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(0x19, 0x42, 0x72)
        p.paragraph_format.space_after = Pt(0)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return tabla


def paso(doc, numero: str, accion: str, detalle: str = ""):
    p = doc.add_paragraph()
    r = p.add_run(f"{numero}  ")
    r.bold = True
    r.font.size = Pt(11)
    r.font.color.rgb = AZUL_CLARO
    r2 = p.add_run(accion)
    r2.bold = True
    r2.font.size = Pt(10.5)
    p.paragraph_format.space_after = Pt(2)
    if detalle:
        d = doc.add_paragraph()
        d.paragraph_format.left_indent = Cm(0.9)
        rd = d.add_run(detalle)
        rd.font.size = Pt(10)
        rd.font.color.rgb = GRIS
        d.paragraph_format.space_after = Pt(6)


def guion(doc, texto: str):
    """Lo que hay que decir en voz alta."""
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.9)
    r = p.add_run("🗣  " + texto)
    r.italic = True
    r.font.size = Pt(10.5)
    r.font.color.rgb = VERDE
    p.paragraph_format.space_after = Pt(8)


def aviso(doc, texto: str):
    tabla = doc.add_table(rows=1, cols=1)
    celda = tabla.cell(0, 0)
    sombrear(celda, "FDF3F3")
    celda.text = ""
    p = celda.paragraphs[0]
    r = p.add_run("⚠  " + texto)
    r.font.size = Pt(10)
    r.font.color.rgb = ROJO
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def tabla_simple(doc, cabeceras, filas, anchos=None):
    t = doc.add_table(rows=1, cols=len(cabeceras))
    t.style = "Table Grid"
    for i, c in enumerate(cabeceras):
        celda = t.rows[0].cells[i]
        sombrear(celda, "EAF2FB")
        celda.text = ""
        r = celda.paragraphs[0].add_run(c)
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = AZUL
    for fila in filas:
        celdas = t.add_row().cells
        for i, valor in enumerate(fila):
            celdas[i].text = ""
            r = celdas[i].paragraphs[0].add_run(str(valor))
            r.font.size = Pt(9.5)
    if anchos:
        for fila in t.rows:
            for i, a in enumerate(anchos):
                fila.cells[i].width = Cm(a)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


# ---------------------------------------------------------------------------
def construir() -> Document:
    doc = Document()

    estilo = doc.styles["Normal"]
    estilo.font.name = "Segoe UI"
    estilo.font.size = Pt(10.5)

    for seccion in doc.sections:
        seccion.top_margin = Cm(1.8)
        seccion.bottom_margin = Cm(1.6)
        seccion.left_margin = Cm(2.0)
        seccion.right_margin = Cm(2.0)

    # ---------------------------------------------------------------- portada
    t = doc.add_heading("Guía de sustentación en vivo", level=0)
    for r in t.runs:
        r.font.color.rgb = AZUL
    parrafo(doc, "Proyecto Final — Persistencia Políglota con Agentes de IA", True, AZUL_CLARO, 12)
    parrafo(doc, "Bases de Datos II · Politécnico Colombiano Jaime Isaza Cadavid", False, GRIS, 10)
    parrafo(doc, "Juan David Carvajal Osorno · Docente: Manolo Pájaro Borrás", False, GRIS, 10)

    parrafo(doc, "")
    parrafo(doc,
            "Este documento es para tenerlo abierto en una segunda pantalla o impreso durante "
            "la sustentación. Dice exactamente qué abrir antes, dónde hacer clic cuando el "
            "docente entregue su script, qué decir en cada momento y qué hacer si algo falla.",
            False, None, 10.5)

    parrafo(doc, "")
    parrafo(doc, "Lo que el docente va a evaluar, según la guía:", True)
    tabla_simple(doc,
                 ["#", "Criterio", "Dónde se demuestra"],
                 [["1", "Identifique correctamente el motor sin intervención manual",
                   "Pestaña Detección"],
                  ["2", "Corrija los errores y valide el esquema contra Docker",
                   "Consola de eventos · Fase 1"],
                  ["3", "Pueble la cantidad exacta de registros que solicite en el momento",
                   "Pestaña Poblado"],
                  ["4", "Muestre los datos migrados en MongoDB, Cassandra y Neo4j, "
                        "explicando las decisiones de modelado",
                   "Pestaña Modelado NoSQL + terminal + Neo4j Browser"]],
                 anchos=[1.0, 9.0, 6.5])

    doc.add_page_break()

    # ------------------------------------------------- 1. antes de empezar
    titulo(doc, "1 · Treinta minutos antes")
    parrafo(doc, "Haz esto ANTES de que empiece la sustentación. No lo dejes para el momento.")

    paso(doc, "1.1", "Abre Docker Desktop y espera a que arranque del todo.",
         "El icono de la ballena en la barra de tareas deja de moverse cuando está listo.")

    paso(doc, "1.2", "Abre una terminal en la carpeta del proyecto y levanta todo.")
    codigo(doc, "cd C:\\Users\\USUARIO\\proyecto-final-BD2\ndocker compose up -d")

    paso(doc, "1.3", "Comprueba que los seis servicios digan healthy.",
         "Cassandra tarda entre 40 y 90 segundos la primera vez. Repite el comando hasta "
         "que los seis lo digan.")
    codigo(doc, "docker compose ps")

    paso(doc, "1.4", "Abre el navegador en http://localhost:8000",
         "Arriba a la derecha tienen que estar los cinco motores en VERDE. Si alguno sale en "
         "rojo, espera unos segundos y recarga: puede que ese contenedor aún esté arrancando.")

    paso(doc, "1.5", "Deja abiertas estas pestañas, listas para no perder tiempo:")
    tabla_simple(doc,
                 ["Pestaña", "Dirección", "Usuario / clave"],
                 [["La aplicación", "http://localhost:8000", "—"],
                  ["Neo4j Browser", "http://localhost:7474", "neo4j / proyectobd2"],
                  ["Una terminal", "en la carpeta del proyecto", "—"]],
                 anchos=[4.0, 7.0, 5.0])

    paso(doc, "1.6", "Haz una prueba en seco con uno de tus ejemplos.",
         "Carga ejemplos_sql/postgres_con_errores.sql, pon 3 registros y ejecuta. Si funciona, "
         "el sistema está listo. Así además dejas la cuota de Gemini ya «calentada».")

    aviso(doc, "Si la prueba en seco falla, NO improvises en vivo: mira la sección 6 de este "
               "documento antes de que llegue el docente.")

    # ------------------------------------------- 2. cuando entrega el archivo
    doc.add_page_break()
    titulo(doc, "2 · Cuando el docente te entregue el script")

    paso(doc, "2.1", "Guarda el archivo en una carpeta que encuentres rápido.",
         "Recomendado: el Escritorio, o la carpeta Descargas. No hace falta meterlo en el "
         "proyecto: la aplicación lo lee desde donde esté.")

    paso(doc, "2.2", "En la aplicación, haz clic en el botón «Cargar archivo .sql».",
         "Está arriba a la izquierda, en el bloque «1 · SCRIPT SQL». Se abre el explorador de "
         "Windows: busca el archivo del docente y dale Abrir.")

    paso(doc, "2.3", "Comprueba que el script apareció en el cuadro de texto.",
         "Debajo del botón verás «Cargado: <nombre del archivo>» y el contenido en el área "
         "gris. Si no aparece, vuelve a cargarlo.")

    guion(doc, "«Cargo el script que me acaba de entregar. No lo he abierto ni lo he mirado "
               "antes: el sistema lo recibe tal cual.»")

    paso(doc, "2.4", "Pregúntale cuántos registros quiere por tabla.")
    guion(doc, "«¿Cuántos registros sintéticos quiere que genere por tabla? El sistema acepta "
               "de 1 a 50.»")

    paso(doc, "2.5", "Escribe ese número en «Registros sintéticos por tabla».",
         "El campo está en el bloque «2 · PARÁMETROS». Borra el 5 que viene por defecto y "
         "escribe el número que te diga. Si pone uno fuera de rango, el propio campo avisa en "
         "rojo y el servidor también lo rechaza.")

    paso(doc, "2.6", "Deja «Motor de origen» en «Detección automática».",
         "ESTO ES IMPORTANTE. No lo toques. El criterio 1 que evalúa el docente es justamente "
         "que el motor se identifique SIN intervención manual.")

    aviso(doc, "No toques el desplegable de «Motor de origen». Si lo fuerzas, pierdes el "
               "primer criterio de evaluación.")

    paso(doc, "2.7", "Haz clic en «▶ Ejecutar flujo completo (6 fases)».",
         "El botón azul grande. A partir de aquí no toques nada más: deja que corra.")

    # ----------------------------------------- 3. que decir mientras corre
    doc.add_page_break()
    titulo(doc, "3 · Qué decir mientras corre")
    parrafo(doc, "El flujo tarda entre dos y cuatro minutos. La consola va escribiendo sola. "
                 "Ve comentando lo que aparece; no leas la pantalla en silencio.")

    titulo(doc, "Fase 1 — Detección y corrección", 2)
    guion(doc, "«Lo primero es detectar el dialecto. Los patrones están ponderados, y se "
               "evalúan sobre el script desnudo: sin comentarios y con las cadenas vaciadas, "
               "para que una palabra clave dentro de un comentario no sume puntos falsos.»")
    guion(doc, "«Aquí entran los dos verificadores. Primero sqlglot comprueba que esté bien "
               "escrito. Después el motor real comprueba que se pueda crear de verdad: el DDL "
               "se ejecuta contra el contenedor y la prueba se deshace sin dejar rastro.»")
    parrafo(doc, "Si el docente sembró un error semántico (una FK a una tabla que no existe, "
                 "un tipo inválido), lo verás caer en el verificador 2 y al agente corrigiéndolo. "
                 "Señálalo: es el momento más fuerte de la demostración.", False, GRIS, 10)

    titulo(doc, "Fase 2 — Materialización e inspección", 2)
    guion(doc, "«El esquema no se adivina leyendo el script: se le pregunta al motor. Esto "
               "sale de information_schema — tablas, tipos, llaves primarias y foráneas reales.»")

    titulo(doc, "Fase 3 — Poblado", 2)
    guion(doc, "«El orden de inserción lo calcula el código con el algoritmo de Kahn sobre las "
               "llaves foráneas: padres antes que hijas. Y después de insertar se hace un "
               "SELECT COUNT; si falta alguna fila, se vuelve a pedir solo el déficit.»")

    titulo(doc, "Fases 4, 5 y 6 — Las tres migraciones", 2)
    guion(doc, "«Ahora los tres agentes NoSQL. Cada uno decide su propio modelo, y al terminar "
               "se cuenta consultando a cada motor, no creyendo lo que el agente dijo que hizo.»")

    # --------------------------------------------- 4. que mostrar al final
    doc.add_page_break()
    titulo(doc, "4 · Qué mostrar cuando termine")
    parrafo(doc, "Cuando la barra llegue al 100 % y diga «Completado», recorre las pestañas "
                 "del visor en este orden. Una pestaña por criterio.")

    paso(doc, "4.1", "Pestaña «Detección»  →  criterio 1",
         "Muestra el puntaje y la tabla de patrones con su peso.")
    guion(doc, "«Identificó el motor solo. Aquí está el puntaje y cada patrón que encontró con "
               "su peso. No hubo ninguna intervención manual.»")

    paso(doc, "4.2", "Pestaña «SQL original / corregido»  →  criterio 2",
         "Las dos columnas, lado a lado.")
    guion(doc, "«A la izquierda el script como lo entregó, a la derecha el que quedó después "
               "de pasar los dos verificadores. Se puede descargar desde aquí.»")

    paso(doc, "4.3", "Pestaña «Esquema (PK / FK)»",
         "Tablas, llaves primarias y foráneas leídas del catálogo del motor.")

    paso(doc, "4.4", "Pestaña «Poblado»  →  criterio 3",
         "La columna «Resultado» debe decir EXACTO en todas las filas.")
    guion(doc, "«Pidió N registros por tabla y hay N en cada una. Esa cifra no la dice el "
               "agente: sale de un SELECT COUNT contra la base.»")

    paso(doc, "4.5", "Pestaña «Modelado NoSQL»  →  criterio 4",
         "Aquí está la justificación que escribió cada agente.")
    guion(doc, "«Cada agente explica su decisión. MongoDB dice qué embebió y por qué. "
               "Cassandra, qué eligió como clave de partición y qué consulta responde. Neo4j, "
               "qué etiquetas y qué relaciones creó.»")

    # ------------------------------------------- 5. verificacion en motores
    doc.add_page_break()
    titulo(doc, "5 · Verificación en los motores")
    parrafo(doc, "El criterio 4 pide MOSTRAR los datos migrados. Copia y pega estos comandos "
                 "en la terminal, uno por uno.")

    titulo(doc, "MongoDB", 2)
    codigo(doc, 'docker exec bd2_mongo mongosh migracion_sandbox --quiet --eval '
                '"db.getCollectionNames()"')
    codigo(doc, 'docker exec bd2_mongo mongosh migracion_sandbox --quiet --eval '
                '"const c = db.getCollectionNames()[0]; printjson(db[c].findOne());"')
    guion(doc, "«Este documento prueba la decisión: el agente embebió la entidad hija dentro "
               "de la padre en vez de hacer dos colecciones.»")

    titulo(doc, "Cassandra", 2)
    codigo(doc, 'docker exec bd2_cassandra cqlsh -e "USE migracion_sandbox; DESCRIBE TABLES;"')
    parrafo(doc, "Y para ver datos de una de esas tablas (cambia <tabla> por una de las que "
                 "acaba de listar):", False, GRIS, 10)
    codigo(doc, 'docker exec bd2_cassandra cqlsh -e '
                '"SELECT * FROM migracion_sandbox.<tabla> LIMIT 5;"')
    guion(doc, "«Fíjese en que los datos del padre se repiten en cada fila. Es a propósito: en "
               "Cassandra no hay JOIN, así que se desnormaliza para que cada consulta se "
               "resuelva en una sola lectura.»")

    titulo(doc, "Neo4j", 2)
    parrafo(doc, "Cambia a la pestaña de Neo4j Browser (http://localhost:7474), escribe esto "
                 "en el editor y pulsa Ctrl + Enter:", False, GRIS, 10)
    codigo(doc, "MATCH (n)-[r]->(m) RETURN n, r, m")
    guion(doc, "«Cada entidad es un nodo con su etiqueta, y cada llave foránea se convirtió en "
               "una relación dirigida. Si hubiera una tabla puente de muchos a muchos, el "
               "agente la convertiría en una sola relación, no en un nodo.»")

    titulo(doc, "El motor SQL de origen", 2)
    parrafo(doc, "Según lo que haya detectado, usa uno de los dos:", False, GRIS, 10)
    codigo(doc, 'docker exec bd2_postgres psql -U admin -d sandbox -c "\\dt"')
    codigo(doc, 'docker exec bd2_mysql mysql -uroot -psecret sandbox -e "SHOW TABLES;"')

    # --------------------------------------------------- 6. si algo falla
    doc.add_page_break()
    titulo(doc, "6 · Si algo falla")
    parrafo(doc, "Nada de esto es grave. Lo importante es saber qué decir.")

    tabla_simple(doc,
                 ["Qué pasa", "Qué haces", "Qué dices"],
                 [["Un motor sale en rojo en el semáforo",
                   "docker compose up -d y recarga la página",
                   "«Ese contenedor aún está arrancando, dame un segundo»"],
                  ["Se acabó la cuota de Gemini",
                   "Nada: el sistema rota solo de modelo y de proveedor",
                   "«La cascada de proveedores bajó al siguiente modelo sola, sin que el "
                   "pipeline se enterara»"],
                  ["Una fase falla a mitad",
                   "Abre «Ejecutar fases sueltas», marca desde la que falló y relanza",
                   "«Puedo relanzar solo esa fase sin repetir todo»"],
                  ["El agente no logra corregir el script",
                   "Muestra la consola con el error exacto del motor",
                   "«El verificador lo rechazó tres veces y el sistema prefiere parar antes "
                   "que inventarse una corrección»"],
                  ["Se cae la conexión a internet",
                   "Explica la capa determinista",
                   "«Sin red, el sistema sigue detectando el dialecto, validando la sintaxis "
                   "y formateando: lo que se pierde es solo la corrección automática»"]],
                 anchos=[5.0, 5.5, 6.0])

    # ------------------------------------------- 7. preguntas probables
    doc.add_page_break()
    titulo(doc, "7 · Preguntas que te puede hacer")

    preguntas = [
        ("¿Cuántos agentes tiene?",
         "Seis fases, cinco agentes, un solo modelo. La fase 2 no llama al modelo: despliega "
         "el DDL y lee information_schema. Y van en secuencia, no en paralelo: cada fase "
         "necesita lo que produjo la anterior."),
        ("¿Qué lo hace un agente y no una simple llamada a una IA?",
         "El lazo cerrado. El modelo propone y una herramienta determinista dispone: sqlglot "
         "revalida cada corrección, el motor real revalida el DDL, el SELECT COUNT revalida el "
         "poblado y el conteo final revalida las tres migraciones. El modelo nunca tiene la "
         "última palabra."),
        ("¿Por qué dos verificadores y no uno?",
         "Validan cosas distintas. sqlglot valida sintaxis sin conectarse a nada. El motor "
         "valida semántica: que el tipo exista, que la tabla referenciada exista. Un script "
         "puede pasar el primero y fallar el segundo."),
        ("¿Y la prueba contra el motor no deja basura?",
         "No. En PostgreSQL corre dentro de un esquema temporal que el ROLLBACK elimina entero. "
         "En MySQL no se puede usar rollback porque su DDL hace commit implícito, así que se "
         "usa una base temporal que se borra al terminar."),
        ("¿Los datos en NoSQL los inventa el modelo?",
         "En MongoDB y Cassandra el agente produce los documentos y los INSERT, sí, pero a "
         "partir de los registros reales leídos del motor SQL. En Neo4j no: ahí el código "
         "construye el grafo directamente desde esas filas. En los tres casos, al terminar se "
         "cuenta consultando a cada motor."),
        ("¿Funciona si ejecuto el mismo script dos veces?",
         "Sí. El sandbox se vacía antes de cada despliegue, y la prueba del segundo verificador "
         "corre aislada. Si corriera sobre el esquema público, la segunda vez el motor diría "
         "«la tabla ya existe» y el agente intentaría corregir algo que está bien."),
        ("¿Dónde está la API key?",
         "En el archivo .env, que está en .gitignore y nunca se sube. En el código no hay "
         "ninguna clave; .env.example es la plantilla, sin valores reales."),
        ("¿Por qué Django y no Tkinter?",
         "Porque así la aplicación es el sexto servicio del docker-compose. Un compañero solo "
         "necesita Docker: un comando y abrir el navegador. Sin instalar Python ni librerías "
         "gráficas, y funciona igual en Windows, Mac y Linux."),
        ("¿Y si el script que le doy no tiene errores?",
         "Funciona igual. La corrección solo se dispara si hace falta: un script válido pasa "
         "los dos verificadores de largo y sigue a la fase 2."),
    ]
    for p, r in preguntas:
        parrafo(doc, "«" + p + "»", True, AZUL_CLARO, 10.5, 2)
        d = doc.add_paragraph()
        d.paragraph_format.left_indent = Cm(0.6)
        rd = d.add_run(r)
        rd.font.size = Pt(10)
        d.paragraph_format.space_after = Pt(9)

    # ---------------------------------------------------------- cierre
    doc.add_page_break()
    titulo(doc, "8 · Resumen en una página")
    parrafo(doc, "Si solo te llevas una hoja, que sea esta.", False, GRIS, 10)

    tabla_simple(doc,
                 ["Momento", "Qué haces"],
                 [["30 min antes", "Docker Desktop · docker compose up -d · los 6 en healthy · "
                                   "localhost:8000 con los 5 motores en verde · prueba en seco"],
                  ["Te dan el script", "Cargar archivo .sql → elegirlo → comprobar que se ve"],
                  ["Antes de ejecutar", "Preguntar cuántos registros · escribirlo · "
                                        "DEJAR «Detección automática»"],
                  ["Ejecutar", "▶ Ejecutar flujo completo (6 fases) y no tocar nada más"],
                  ["Mientras corre", "Comentar fase por fase: detección ponderada, los dos "
                                     "verificadores, orden topológico, conteo exacto"],
                  ["Al terminar", "Recorrer las pestañas: Detección → SQL → Esquema → "
                                  "Poblado → Modelado NoSQL"],
                  ["Verificar", "mongosh · cqlsh · Neo4j Browser · psql o mysql"],
                  ["Cerrar", "«Los cuatro destinos verificados, consultando a cada motor»"]],
                 anchos=[4.0, 12.5])

    parrafo(doc, "")
    parrafo(doc, "Y la frase que resume el proyecto, por si te la preguntan de otra forma:",
            False, GRIS, 10)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("«El modelo propone. La herramienta dispone.»")
    r.bold = True
    r.italic = True
    r.font.size = Pt(13)
    r.font.color.rgb = AZUL

    return doc


def main() -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    doc = construir()
    doc.save(str(DESTINO))
    kb = DESTINO.stat().st_size / 1024
    print(f"Guia generada: {DESTINO}  ({kb:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
