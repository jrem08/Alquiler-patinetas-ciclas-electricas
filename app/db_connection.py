"""
Programa: Backend Alquiler de Patinetas y Ciclas Eléctricas
Objetivo: Proveer conexiones MySQL reutilizables y transacciones.
Fecha: 2026-11-26
Programador: Camilo Ñustes

Este módulo administra exclusivamente la configuración y el ciclo de vida de
las conexiones; las consultas de negocio permanecen en los routers.
"""
import os
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Iterator

from dotenv import load_dotenv
from mysql.connector.pooling import MySQLConnectionPool, PooledMySQLConnection

POOL_SIZE = 5
_pool: MySQLConnectionPool | None = None
_pool_lock = Lock()

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def get_pool() -> MySQLConnectionPool:
    """Crea perezosamente el pool singleton y lo devuelve.

    Returns:
        MySQLConnectionPool: Pool configurado con las variables de entorno.
    """
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = MySQLConnectionPool(
                    pool_name="alquiler_electricos_pool",
                    pool_size=POOL_SIZE,
                    host=os.getenv("DB_HOST", "127.0.0.1"),
                    port=int(os.getenv("DB_PORT", "3306")),
                    database=os.getenv("DB_NAME", "bd_alquiler_electricos"),
                    user=os.getenv("DB_USER"),
                    password=os.getenv("DB_PASSWORD"),
                    charset=os.getenv("DB_CHARSET", "utf8mb4"),
                )
    return _pool


@contextmanager
def get_connection() -> Iterator[PooledMySQLConnection]:
    """Entrega una conexión y la devuelve al pool al terminar el bloque.

    Yields:
        PooledMySQLConnection: Conexión activa de MySQL.
    """
    connection = get_pool().get_connection()
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def transaction() -> Iterator[PooledMySQLConnection]:
    """Confirma la transacción si el bloque termina o la revierte si falla.

    Yields:
        PooledMySQLConnection: Conexión cuya transacción controla el bloque.

    Returns:
        Iterator[PooledMySQLConnection]: Contexto transaccional de la conexión.
    """
    with get_connection() as connection:
        committed = False
        try:
            yield connection
            connection.commit()
            committed = True
        finally:
            if not committed:
                connection.rollback()


