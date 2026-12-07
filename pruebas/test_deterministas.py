#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Pruebas de la CAPA DETERMINISTA.

Son las piezas que deben funcionar SIEMPRE: sin red, sin API key y sin
contenedores levantados. Si algo de aqui falla, nada del resto es confiable.

    python -m unittest discover -s pruebas -v
"""

import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from agentes.orquestador import RangoInvalido, validar_cantidad          # noqa: E402
from agentes.revisor import detectar_dialecto, formatear_sql, validar_sql  # noqa: E402
from db.catalogo import orden_topologico                                  # noqa: E402
from db.sqltools import desnudar_sql, dividir_sentencias                   # noqa: E402

EJEMPLOS = RAIZ / "ejemplos_sql"


def leer(nombre: str) -> str:
    return (EJEMPLOS / nombre).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
class TestDesnudarSQL(unittest.TestCase):
    """Defecto corregido #1: limpiar comentarios y literales antes de puntuar."""

    def test_elimina_comentario_de_linea(self):
        limpio = desnudar_sql("SELECT 1; -- aqui iria un AUTO_INCREMENT\nSELECT 2;")
        self.assertNotIn("AUTO_INCREMENT", limpio)
        self.assertIn("SELECT 1", limpio)
        self.assertIn("SELECT 2", limpio)

    def test_elimina_comentario_de_bloque(self):
        limpio = desnudar_sql("SELECT 1; /* ENGINE=InnoDB y ::cast */ SELECT 2;")
        self.assertNotIn("ENGINE", limpio)
        self.assertNotIn("::", limpio)

    def test_vacia_literales_pero_conserva_comillas(self):
        limpio = desnudar_sql("INSERT INTO t VALUES ('el cliente pidio ENGINE=InnoDB');")
        self.assertNotIn("ENGINE", limpio)
        self.assertIn("''", limpio)

    def test_conserva_backticks_porque_son_identificadores(self):
        limpio = desnudar_sql("SELECT `nombre` FROM `clientes`;")
        self.assertIn("`nombre`", limpio)

    def test_comilla_escapada_no_rompe_el_recorrido(self):
        limpio = desnudar_sql("SELECT 'o''brien', 1 AS x; SELECT 2;")
        self.assertIn("SELECT 2", limpio)


# ---------------------------------------------------------------------------
class TestDeteccionDialecto(unittest.TestCase):
    """Criterio de la rubrica: 'distincion precisa entre MySQL y PostgreSQL'."""

    def test_los_cuatro_ejemplos_se_clasifican_bien(self):
        casos = [
            ("mysql_valido.sql", "mysql"),
            ("mysql_con_errores.sql", "mysql"),
            ("postgres_valido.sql", "postgres"),
            ("postgres_con_errores.sql", "postgres"),
        ]
        for archivo, esperado in casos:
            with self.subTest(archivo=archivo):
                dialecto, detalles = detectar_dialecto(leer(archivo))
                self.assertEqual(
                    dialecto, esperado,
                    f"{archivo}: se detecto {dialecto} "
                    f"(MySQL {detalles['puntos_mysql']} vs PG {detalles['puntos_postgres']})",
                )

    def test_detecta_aunque_el_script_no_parsee(self):
        """Un script roto no parsea en ningun dialecto: deciden los patrones."""
        _, detalles = detectar_dialecto(leer("mysql_con_errores.sql"))
        self.assertFalse(detalles["valido_mysql"])
        self.assertFalse(detalles["valido_postgres"])
        self.assertGreater(detalles["puntos_mysql"], detalles["puntos_postgres"])

    def test_un_comentario_no_falsea_el_puntaje(self):
        """El caso que motivo el defecto #1."""
        sql = (
            "-- ojo: la version MySQL usaba AUTO_INCREMENT, ENGINE=InnoDB\n"
            "-- y tipos TINYINT con DEFAULT CHARSET utf8mb4\n"
            "CREATE TABLE t (id BIGSERIAL PRIMARY KEY, datos JSONB NOT NULL);"
        )
        dialecto, detalles = detectar_dialecto(sql)
        self.assertEqual(dialecto, "postgres")
        self.assertEqual(
            detalles["puntos_mysql"], 0,
            "Los patrones dentro de comentarios no deben sumar puntos.",
        )

    def test_los_patrones_estan_ponderados(self):
        """La guia pide 'patrones ponderados por motor', no todos valiendo 1."""
        _, detalles = detectar_dialecto(leer("postgres_valido.sql"))
        pesos = {p["peso"] for p in detalles["patrones_postgres"]}
        self.assertTrue(pesos, "Deberia haber encontrado patrones.")
        self.assertNotEqual(pesos, {1}, "Los pesos no pueden ser todos 1.")

    def test_el_detalle_trae_lo_que_exige_el_visor(self):
        _, detalles = detectar_dialecto(leer("mysql_valido.sql"))
        for clave in ("puntos_mysql", "puntos_postgres", "patrones_mysql",
                      "patrones_postgres", "desempate"):
            self.assertIn(clave, detalles)


# ---------------------------------------------------------------------------
class TestValidacionSintactica(unittest.TestCase):

    def test_los_validos_pasan(self):
        self.assertTrue(validar_sql(leer("mysql_valido.sql"), "mysql")[0])
        self.assertTrue(validar_sql(leer("postgres_valido.sql"), "postgres")[0])

    def test_los_rotos_fallan_con_mensaje(self):
        for archivo, dialecto in (("mysql_con_errores.sql", "mysql"),
                                  ("postgres_con_errores.sql", "postgres")):
            with self.subTest(archivo=archivo):
                ok, error = validar_sql(leer(archivo), dialecto)
                self.assertFalse(ok, f"{archivo} deberia tener errores de sintaxis.")
                self.assertTrue(error)

    def test_transpila_de_mysql_a_postgres(self):
        salida = formatear_sql("SELECT a FROM t LIMIT 0, 5;", "mysql", "postgres")
        self.assertIn("LIMIT", salida.upper())
        self.assertIn("OFFSET", salida.upper())


# ---------------------------------------------------------------------------
class TestDividirSentencias(unittest.TestCase):

    def test_ignora_punto_y_coma_dentro_de_cadenas(self):
        s = dividir_sentencias("INSERT INTO t VALUES ('uno; dos'); SELECT 1;")
        self.assertEqual(len(s), 2)

    def test_ignora_punto_y_coma_en_comentarios(self):
        s = dividir_sentencias("SELECT 1; -- esto; no cuenta\nSELECT 2;")
        self.assertEqual(len(s), 2)

    def test_respeta_bloques_dollar_quoted(self):
        s = dividir_sentencias("CREATE FUNCTION f() AS $$ BEGIN; END; $$; SELECT 1;")
        self.assertEqual(len(s), 2)


# ---------------------------------------------------------------------------
class TestOrdenTopologico(unittest.TestCase):
    """Defecto corregido #4: el orden lo calcula el codigo, no el prompt."""

    @staticmethod
    def _esquema(tablas, relaciones):
        return {
            "tablas": {t: [{"columna": "id", "tipo": "int",
                            "nullable": "NO", "autogenerada": True}] for t in tablas},
            "pk": {t: ["id"] for t in tablas},
            "unicos": {},
            "relaciones": relaciones,
        }

    def test_padres_antes_que_hijas(self):
        esquema = self._esquema(
            ["pedido_producto", "pedidos", "productos", "clientes"],
            [
                {"tabla_hija": "pedidos", "columna_fk": "cliente_id",
                 "tabla_padre": "clientes", "columna_pk": "id"},
                {"tabla_hija": "pedido_producto", "columna_fk": "pedido_id",
                 "tabla_padre": "pedidos", "columna_pk": "id"},
                {"tabla_hija": "pedido_producto", "columna_fk": "producto_id",
                 "tabla_padre": "productos", "columna_pk": "id"},
            ],
        )
        orden = orden_topologico(esquema)
        self.assertLess(orden.index("clientes"), orden.index("pedidos"))
        self.assertLess(orden.index("pedidos"), orden.index("pedido_producto"))
        self.assertLess(orden.index("productos"), orden.index("pedido_producto"))
        self.assertEqual(len(orden), 4)

    def test_autorreferencia_no_bloquea(self):
        esquema = self._esquema(
            ["empleados"],
            [{"tabla_hija": "empleados", "columna_fk": "jefe_id",
              "tabla_padre": "empleados", "columna_pk": "id"}],
        )
        self.assertEqual(orden_topologico(esquema), ["empleados"])

    def test_ciclo_no_pierde_tablas(self):
        esquema = self._esquema(
            ["a", "b"],
            [
                {"tabla_hija": "a", "columna_fk": "b_id", "tabla_padre": "b", "columna_pk": "id"},
                {"tabla_hija": "b", "columna_fk": "a_id", "tabla_padre": "a", "columna_pk": "id"},
            ],
        )
        self.assertEqual(sorted(orden_topologico(esquema)), ["a", "b"])

    def test_fk_compuesta_no_duplica_aristas(self):
        esquema = self._esquema(
            ["hija", "padre"],
            [
                {"tabla_hija": "hija", "columna_fk": "k1", "tabla_padre": "padre", "columna_pk": "k1"},
                {"tabla_hija": "hija", "columna_fk": "k2", "tabla_padre": "padre", "columna_pk": "k2"},
            ],
        )
        self.assertEqual(orden_topologico(esquema), ["padre", "hija"])


# ---------------------------------------------------------------------------
class TestRangoRegistros(unittest.TestCase):
    """Defecto corregido #5: el rango 1-50 se valida en la logica, no solo en el HTML."""

    def test_acepta_el_rango_valido(self):
        for v in (1, 5, 50, "25"):
            self.assertEqual(validar_cantidad(v), int(v))

    def test_rechaza_fuera_de_rango(self):
        for v in (0, -3, 51, 1000):
            with self.subTest(v=v):
                self.assertRaises(RangoInvalido, validar_cantidad, v)

    def test_rechaza_lo_que_no_es_entero(self):
        for v in ("abc", None, "", "3.5"):
            with self.subTest(v=v):
                self.assertRaises(RangoInvalido, validar_cantidad, v)


# ---------------------------------------------------------------------------
class TestExtraerJSON(unittest.TestCase):
    """
    Regresion de un bug real: la fase 5 se cayo con
    'Expecting value: line 1 column 1' porque el modelo envolvio el JSON.

    Un modelo devuelve JSON perfecto en una corrida y en la siguiente le
    antepone una frase. En una sustentacion en vivo eso no puede tumbar el
    pipeline.
    """

    def test_json_pelado(self):
        from db.sqltools import extraer_json
        self.assertEqual(extraer_json('{"a": 1}'), {"a": 1})

    def test_json_en_bloque_markdown(self):
        from db.sqltools import extraer_json
        self.assertEqual(extraer_json('```json\n{"a": 1}\n```'), {"a": 1})

    def test_json_con_prosa_alrededor(self):
        from db.sqltools import extraer_json
        texto = 'Claro, aqui tienes el diseno:\n{"a": 1, "b": [2,3]}\nEspero que sirva.'
        self.assertEqual(extraer_json(texto), {"a": 1, "b": [2, 3]})

    def test_json_con_coma_colgante(self):
        from db.sqltools import extraer_json
        self.assertEqual(extraer_json('{"a": 1, "b": [1, 2,], }'), {"a": 1, "b": [1, 2]})

    def test_respuesta_vacia_lanza_error_con_diagnostico(self):
        from db.sqltools import extraer_json
        with self.assertRaises(ValueError) as ctx:
            extraer_json("")
        self.assertIn("JSON valido", str(ctx.exception))

    def test_prosa_pura_lanza_error_con_extracto(self):
        from db.sqltools import extraer_json
        with self.assertRaises(ValueError) as ctx:
            extraer_json("Lo siento, no puedo ayudarte con eso.")
        self.assertIn("Lo siento", str(ctx.exception))


# ---------------------------------------------------------------------------
class TestValoresNeo4j(unittest.TestCase):
    """
    Regresion de un bug real encontrado en la primera corrida completa.

    La tabla 'duenos' tiene una columna JSONB. psycopg2 la devuelve como un
    dict de Python y Neo4j rechaza los mapas como propiedad, asi que los nodos
    :Dueno no se creaban (0 de 3) y, peor, el contador decia que si.
    """

    def test_dict_se_serializa_a_texto(self):
        from agentes.migrador_neo4j import _valor_neo4j

        salida = _valor_neo4j({"email": "a@b.com", "prefs": {"push": True}})
        self.assertIsInstance(salida, str)
        self.assertIn("a@b.com", salida)

    def test_lista_se_serializa_a_texto(self):
        from agentes.migrador_neo4j import _valor_neo4j

        self.assertIsInstance(_valor_neo4j([{"a": 1}, {"b": 2}]), str)

    def test_primitivos_pasan_intactos(self):
        from agentes.migrador_neo4j import _valor_neo4j

        for v in ("texto", 42, 3.5, True, None):
            self.assertEqual(_valor_neo4j(v), v)

    def test_los_props_no_dejan_ningun_dict(self):
        from agentes.migrador_neo4j import _props

        props = _props({"id": 1, "datos": {"x": 1}, "nombre": "Ana"})
        self.assertFalse(
            any(isinstance(v, (dict, list)) for v in props.values()),
            "Ninguna propiedad puede quedar como mapa o lista.",
        )


# ---------------------------------------------------------------------------
class TestEjemplosCumplenLaGuia(unittest.TestCase):
    """La guia exige: minimo 3 tablas relacionadas con PK/FK y errores intencionales."""

    def test_cada_ejemplo_tiene_al_menos_tres_tablas(self):
        for archivo in EJEMPLOS.glob("*.sql"):
            with self.subTest(archivo=archivo.name):
                texto = archivo.read_text(encoding="utf-8").upper()
                self.assertGreaterEqual(
                    texto.count("CREATE TABLE"), 3,
                    f"{archivo.name} debe tener al menos 3 tablas.",
                )

    def test_cada_ejemplo_declara_pk_y_fk(self):
        for archivo in EJEMPLOS.glob("*.sql"):
            with self.subTest(archivo=archivo.name):
                texto = archivo.read_text(encoding="utf-8").upper()
                self.assertIn("PRIMARY KEY", texto)
                self.assertTrue(
                    "FOREIGN KEY" in texto or "REFERENCES" in texto,
                    f"{archivo.name} debe declarar llaves foraneas.",
                )

    def test_hay_un_ejemplo_con_error_semantico(self):
        """El que obliga a entrar al verificador 2 (el motor real)."""
        texto = leer("postgres_con_errores.sql")
        self.assertIn("mascotas_registradas", texto)
        self.assertNotIn("CREATE TABLE mascotas_registradas", texto)


if __name__ == "__main__":
    unittest.main(verbosity=2)
