"""
Programa: Backend Alquiler de Patinetas y Ciclas Eléctricas
Objetivo: Verificar schemas, OpenAPI, auditoría y transacciones.
Fecha: 2026-11-26
Programador: Equipo del proyecto

Las pruebas usan dobles simples y no requieren una conexión real a MySQL.
"""
import json
import unittest
from contextlib import contextmanager
from decimal import Decimal
from unittest.mock import Mock, patch

from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from mysql.connector import Error as MySQLError
from pydantic import ValidationError

from app import db_connection
from app.auditoria import registrar_cambio
from app.routers import puntos_acopio as puntos_router
from app.schemas import PuntoAcopioActualizarParcial, PuntoAcopioCrear
from main import app


class PuntoAcopioSchemaTests(unittest.TestCase):
    """Pruebas de límites y reglas Pydantic para puntos de acopio."""

    def test_punto_valido_con_coordenadas_decimales(self) -> None:
        """Acepta un punto válido con coordenadas dentro de los límites SQL."""
        punto = PuntoAcopioCrear(
            id_zona=1,
            nombre="Centro",
            direccion="Calle 1",
            latitud=Decimal("4.8133000"),
            longitud=Decimal("-75.6961000"),
            capacidad_maxima=20,
        )
        self.assertEqual(punto.id_zona, 1)
        self.assertEqual(punto.latitud, Decimal("4.8133000"))

    def test_rechaza_coordenadas_capacidad_y_campos_fuera_de_regla(self) -> None:
        """Rechaza valores fuera de rangos y longitudes de la tabla."""
        base = {
            "id_zona": 1,
            "nombre": "Centro",
            "direccion": "Calle 1",
            "latitud": Decimal("4.8133000"),
            "longitud": Decimal("-75.6961000"),
            "capacidad_maxima": 20,
        }
        for field, value in (
            ("latitud", Decimal("91")),
            ("longitud", Decimal("181")),
            ("capacidad_maxima", 0),
            ("nombre", "N" * 101),
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    PuntoAcopioCrear(**(base | {field: value}))

    def test_patch_rechaza_vacio_nulos_y_conserva_campos_enviados(self) -> None:
        """Valida que PATCH no sea vacío ni contenga null explícito."""
        for patch_data in ({}, {"id_zona": None}):
            with self.subTest(patch_data=patch_data):
                with self.assertRaises(ValidationError):
                    PuntoAcopioActualizarParcial(**patch_data)

        datos = PuntoAcopioActualizarParcial(nombre="Norte").model_dump(
            exclude_unset=True
        )
        self.assertEqual(datos, {"nombre": "Norte"})

    def test_openapi_declara_puntos_zonas_y_manejadores(self) -> None:
        """Publica CRUD, lectura de zonas, metadatos y handlers globales."""
        openapi = app.openapi()
        self.assertIn("/puntos-acopio", openapi["paths"])
        self.assertIn("/puntos-acopio/{id_punto}", openapi["paths"])
        self.assertIn("/zonas", openapi["paths"])
        self.assertEqual(
            openapi["info"]["title"],
            "Alquiler de Patinetas y Ciclas Eléctricas API",
        )
        self.assertIn("201", openapi["paths"]["/puntos-acopio"]["post"]["responses"])
        self.assertIn(
            "204",
            openapi["paths"]["/puntos-acopio/{id_punto}"]["delete"]["responses"],
        )
        self.assertTrue(
            {MySQLError, HTTPException, RequestValidationError, Exception}
            <= set(app.exception_handlers)
        )


class DatabaseTransactionTests(unittest.TestCase):
    """Pruebas aisladas del commit, rollback y escritura de auditoría."""

    def test_transaction_commits_or_rolls_back(self) -> None:
        """Confirma el bloque normal y revierte una excepción propagada."""
        connection = Mock()

        @contextmanager
        def fake_connection():
            """Entrega el doble de conexión al contexto de transacción."""
            yield connection

        with patch.object(db_connection, "get_connection", fake_connection):
            with db_connection.transaction():
                pass
            connection.commit.assert_called_once()
            connection.rollback.assert_not_called()

            connection.reset_mock()
            with self.assertRaisesRegex(ValueError, "fallo de prueba"):
                with db_connection.transaction():
                    raise ValueError("fallo de prueba")
            connection.rollback.assert_called_once()
            connection.commit.assert_not_called()

    def test_audit_values_are_parameterized_and_keep_decimal_precision(self) -> None:
        """Parametriza el evento y conserva la precisión decimal en JSON."""
        cursor = Mock()
        before = {"latitud": Decimal("4.8133000")}
        after = {"latitud": Decimal("4.8140000")}

        registrar_cambio(cursor, "U", 12, before, after, "docente")

        sql, params = cursor.execute.call_args.args
        self.assertIn("INSERT INTO auditoria_puntos_acopio", sql)
        self.assertIn("VALUES (%s, %s, %s, %s, %s)", sql)
        self.assertEqual(params[0:2], ("U", 12))
        self.assertEqual(json.loads(params[2]), {"latitud": "4.8133000"})
        self.assertEqual(json.loads(params[3]), {"latitud": "4.8140000"})
        self.assertEqual(params[4], "docente")

    def test_create_and_audit_share_one_transaction(self) -> None:
        """Registra el evento antes de confirmar la inserción del punto."""
        events: list[str] = []
        point = {
            "id_punto": 1,
            "id_zona": 2,
            "nombre": "Centro",
            "direccion": "Calle 1",
            "latitud": Decimal("4.8133000"),
            "longitud": Decimal("-75.6961000"),
            "capacidad_maxima": 20,
            "fecha_creacion": None,
        }

        class FakeCursor:
            """Cursor de prueba para las consultas de creación."""

            lastrowid = 1
            fetched = [{"id_zona": 2}, point]

            def __enter__(self):
                """Devuelve el cursor falso para el bloque `with`."""
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                """Registra el cierre del cursor falso."""
                events.append("cursor_closed")

            def execute(self, query, params):
                """Registra si la operación valida la zona, inserta o consulta."""
                del params
                if "FROM zonas" in query:
                    events.append("select_zone")
                elif query.startswith("INSERT INTO puntos_acopio"):
                    events.append("insert_point")
                else:
                    events.append("select_point")

            def fetchone(self):
                """Devuelve la siguiente fila simulada."""
                return self.fetched.pop(0)

        class FakeConnection:
            """Conexión de prueba que registra el commit."""

            def cursor(self, dictionary=False):
                """Entrega un cursor falso para la operación."""
                del dictionary
                return FakeCursor()

        @contextmanager
        def fake_transaction():
            """Simula el commit/rollback de la transacción de escritura."""
            try:
                yield FakeConnection()
                events.append("commit")
            except Exception:
                events.append("rollback")
                raise

        punto = PuntoAcopioCrear(
            id_zona=2,
            nombre="Centro",
            direccion="Calle 1",
            latitud=Decimal("4.8133000"),
            longitud=Decimal("-75.6961000"),
            capacidad_maxima=20,
        )

        def fake_auditoria(*args: object) -> None:
            """Registra la invocación del colaborador de auditoría."""
            del args
            events.append("audit")

        with (
            patch.object(puntos_router, "transaction", fake_transaction),
            patch.object(puntos_router, "obtener_usuario", return_value="docente"),
            patch.object(puntos_router, "registrar_cambio", side_effect=fake_auditoria),
        ):
            result = puntos_router.crear_punto_acopio(punto, Mock())

        self.assertEqual(result["id_punto"], 1)
        self.assertLess(events.index("audit"), events.index("commit"))


if __name__ == "__main__":
    unittest.main()
