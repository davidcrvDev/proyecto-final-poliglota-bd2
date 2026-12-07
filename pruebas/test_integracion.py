#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Pruebas de INTEGRACION contra los motores reales.

No necesitan API key: comprueban la capa de datos y el segundo verificador,
que son deterministas aunque hablen con los contenedores.

Si los motores no estan levantados, cada prueba se SALTA con un mensaje claro
en vez de fallar: asi la bateria sigue sirviendo en una maquina sin Docker.

    docker compose up -d
    python -m unittest discover -s pruebas -t . -v
"""

import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from agentes.verificador import verificar_en_mysql, verificar_en_postgres  # noqa: E402
from db.catalogo import contar_filas, inspeccionar_esquema                  # noqa: E402
from db.conexiones import (                                                 # noqa: E402
    conectar_sql, ejecutar_esquema_sql, estado_motores, limpiar_esquema,
)

DDL_PG = """
CREATE TABLE duenos (
  id       BIGSERIAL PRIMARY KEY,
  correo   VARCHAR(120) NOT NULL UNIQUE,
  nombre   VARCHAR(100) NOT NULL
);
CREATE TABLE mascotas (
  id       BIGSERIAL PRIMARY KEY,
  dueno_id BIGINT NOT NULL REFERENCES duenos (id),
  nombre   VARCHAR(80) NOT NULL
);
CREATE TABLE citas (
  id         BIGSERIAL PRIMARY KEY,
  mascota_id BIGINT NOT NULL REFERENCES mascotas (id),
  motivo     VARCHAR(150) NOT NULL
);
"""

DDL_PG_FK_ROTA = "CREATE TABLE x (id BIGINT REFERENCES tabla_que_no_existe (id));"
DDL_MY_FK_ROTA = (
    "CREATE TABLE z (id INT, q INT, FOREIGN KEY (q) REFERENCES noexiste (id));"
)


def _motor_disponible(nombre: str) -> bool:
    try:
        return estado_motores().get(nombre, {}).get("ok", False)
    except Exception:
        return False


class BaseMotores(unittest.TestCase):
    MOTOR = "PostgreSQL"

    @classmethod
    def setUpClass(cls):
        if not _motor_disponible(cls.MOTOR):
            raise unittest.SkipTest(
                f"{cls.MOTOR} no responde. Levante los motores con "
                f"'docker compose up -d' para ejecutar estas pruebas."
            )


# ---------------------------------------------------------------------------
class TestSegundoVerificador(BaseMotores):
    """
    El motor real como verificador, y su repetibilidad.

    Regresion de un bug real: la verificacion corria sobre el esquema 'public',
    asi que en la SEGUNDA corrida del mismo script el motor respondia
    'relation already exists' por las tablas de la corrida anterior. El agente
    tomaba ese error como culpa del script y "corregia" algo que no estaba roto.
    """

    def test_es_repetible_aunque_el_sandbox_ya_tenga_las_tablas(self):
        limpiar_esquema("postgres")
        ejecutar_esquema_sql(DDL_PG, "postgres")

        for intento in (1, 2, 3):
            with self.subTest(intento=intento):
                ok, error = verificar_en_postgres(DDL_PG)
                self.assertTrue(
                    ok, f"La verificacion {intento} fallo con: {error}"
                )

    def test_la_prueba_no_deja_rastro(self):
        """Tras verificar, el esquema temporal no debe existir."""
        verificar_en_postgres(DDL_PG)
        conn = conectar_sql("postgres")
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT COUNT(*) FROM information_schema.schemata "
                "WHERE schema_name = 'verificacion_tmp';"
            )
            self.assertEqual(cur.fetchone()[0], 0)
            cur.close()
        finally:
            conn.close()

    def test_sigue_cazando_el_error_semantico(self):
        """Lo que sqlglot no ve: una FK que apunta a una tabla inexistente."""
        ok, error = verificar_en_postgres(DDL_PG_FK_ROTA)
        self.assertFalse(ok)
        self.assertIn("tabla_que_no_existe", error)


# ---------------------------------------------------------------------------
class TestSegundoVerificadorMySQL(BaseMotores):
    MOTOR = "MySQL"

    def test_ddl_valido_pasa(self):
        ddl = (
            "CREATE TABLE a (id INT PRIMARY KEY);"
            "CREATE TABLE b (id INT PRIMARY KEY, a_id INT,"
            " FOREIGN KEY (a_id) REFERENCES a (id));"
        )
        ok, error = verificar_en_mysql(ddl)
        self.assertTrue(ok, f"Fallo con: {error}")

    def test_fk_rota_es_rechazada(self):
        self.assertFalse(verificar_en_mysql(DDL_MY_FK_ROTA)[0])


# ---------------------------------------------------------------------------
class TestCatalogo(BaseMotores):
    """La fase 2: el esquema se consulta al motor, no se deduce del texto."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        limpiar_esquema("postgres")
        ejecutar_esquema_sql(DDL_PG, "postgres")
        cls.esquema = inspeccionar_esquema("postgres")

    def test_lee_las_tres_tablas(self):
        self.assertEqual(set(self.esquema["tablas"]), {"duenos", "mascotas", "citas"})

    def test_lee_las_llaves_primarias(self):
        for tabla in ("duenos", "mascotas", "citas"):
            self.assertEqual(self.esquema["pk"][tabla], ["id"])

    def test_lee_las_llaves_foraneas(self):
        pares = {(r["tabla_hija"], r["tabla_padre"]) for r in self.esquema["relaciones"]}
        self.assertIn(("mascotas", "duenos"), pares)
        self.assertIn(("citas", "mascotas"), pares)

    def test_marca_las_columnas_autogeneradas(self):
        ids = [c for c in self.esquema["tablas"]["duenos"] if c["columna"] == "id"]
        self.assertTrue(ids[0]["autogenerada"], "BIGSERIAL debe marcarse autogenerada.")

    def test_detecta_las_columnas_unicas(self):
        self.assertIn("correo", self.esquema["unicos"].get("duenos", []))

    def test_el_orden_de_insercion_respeta_las_fk(self):
        orden = self.esquema["orden_insercion"]
        self.assertLess(orden.index("duenos"), orden.index("mascotas"))
        self.assertLess(orden.index("mascotas"), orden.index("citas"))

    def test_contar_filas_arranca_en_cero(self):
        conteo = contar_filas("postgres", ["duenos", "mascotas", "citas"])
        self.assertEqual(sum(conteo.values()), 0)


# ---------------------------------------------------------------------------
class TestMotoresNoSQLResponden(unittest.TestCase):
    """Semaforo de infraestructura: los cinco motores deben estar arriba."""

    def test_los_cinco_motores(self):
        try:
            estado = estado_motores()
        except Exception as e:
            self.skipTest(f"No se pudo consultar el estado: {e}")
        caidos = [n for n, m in estado.items() if not m["ok"]]
        if len(caidos) == len(estado):
            self.skipTest("Ningun motor responde: levante 'docker compose up -d'.")
        self.assertEqual(caidos, [], f"Motores caidos: {caidos}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
