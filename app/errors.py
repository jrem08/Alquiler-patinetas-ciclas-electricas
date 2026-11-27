"""
Programa: Backend Alquiler de Patinetas y Ciclas Eléctricas
Objetivo: Convertir excepciones de API, validación y MySQL en errores JSON.
Fecha: 2026-11-26
Programador: Juan Rengifo

Este módulo registra los manejadores globales y documenta las respuestas de error.
"""
import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from mysql.connector import Error as MySQLError, errorcode
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas import ErrorRespuesta

logger = logging.getLogger(__name__)

ERROR_RESPONSES: dict[int, dict[str, Any]] = {
    400: {"model": ErrorRespuesta, "description": "Solicitud inválida."},
    404: {"model": ErrorRespuesta, "description": "Recurso no encontrado."},
    409: {"model": ErrorRespuesta, "description": "Conflicto por valor duplicado."},
    422: {"model": ErrorRespuesta, "description": "Error de validación de entrada."},
    500: {"model": ErrorRespuesta, "description": "Error interno del servidor."},
}


def _respuesta_error(
    codigo: int,
    tipo: str,
    mensaje: str,
    detalles: list[dict[str, str]] | None = None,
) -> JSONResponse:
    """Construye la envoltura JSON común de errores.

    Args:
        codigo: Código HTTP de la respuesta.
        tipo: Identificador estable de la categoría de error.
        mensaje: Descripción segura para el consumidor de la API.
        detalles: Información de validación por campo, si aplica.

    Returns:
        JSONResponse: Respuesta JSON con el estado HTTP solicitado.
    """
    error: dict[str, Any] = {
        "codigo": codigo,
        "tipo": tipo,
        "mensaje": mensaje,
    }
    if detalles is not None:
        error["detalles"] = detalles
    return JSONResponse(status_code=codigo, content={"error": error})


async def manejar_mysql_error(request: Request, exc: MySQLError) -> JSONResponse:
    """Traduce errores MySQL duplicados a 409 y los demás a 500.

    Args:
        request: Solicitud HTTP que originó el error.
        exc: Excepción del conector MySQL.

    Returns:
        JSONResponse: Error uniforme sin revelar detalles internos de MySQL.
    """
    del request
    if exc.errno == errorcode.ER_DUP_ENTRY:
        return _respuesta_error(
            409,
            "conflicto",
            "Ya existe un cliente con uno de los valores únicos enviados.",
        )
    logger.error(
        "Error MySQL durante una operación de la API de alquiler (errno=%s)",
        exc.errno,
    )
    return _respuesta_error(
        500,
        "error_base_datos",
        "No fue posible completar la operación en la base de datos.",
    )


async def manejar_http_error(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Convierte HTTPException en la envoltura JSON uniforme.

    Args:
        request: Solicitud HTTP que originó el error.
        exc: Excepción HTTP con estado y detalle de negocio.

    Returns:
        JSONResponse: Error con el mismo código solicitado por el endpoint.
    """
    del request
    mensaje = exc.detail if isinstance(exc.detail, str) else "La solicitud no pudo completarse."
    tipo = {
        400: "solicitud_invalida",
        404: "no_encontrado",
        409: "conflicto",
    }.get(exc.status_code, "error_http")
    response = _respuesta_error(exc.status_code, tipo, mensaje)
    if exc.headers:
        response.headers.update(exc.headers)
    return response


async def manejar_validacion_error(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Devuelve los errores Pydantic como HTTP 422 sin reflejar datos enviados.

    Args:
        request: Solicitud HTTP que originó el error.
        exc: Errores generados durante la validación de entrada.

    Returns:
        JSONResponse: Error uniforme con la ubicación y regla de cada campo.
    """
    del request
    detalles = [
        {
            "campo": ".".join(str(parte) for parte in error["loc"]),
            "mensaje": error["msg"],
            "tipo": error["type"],
        }
        for error in exc.errors()
    ]
    return _respuesta_error(
        422,
        "validacion",
        "Los datos enviados no cumplen las reglas de validación.",
        detalles,
    )


async def manejar_error_inesperado(request: Request, exc: Exception) -> JSONResponse:
    """Registra y oculta los detalles internos de excepciones no previstas.

    Args:
        request: Solicitud HTTP que originó el error.
        exc: Excepción inesperada.

    Returns:
        JSONResponse: Error HTTP 500 con un mensaje genérico.
    """
    logger.error(
        "Error inesperado en %s %s",
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return _respuesta_error(
        500,
        "error_interno",
        "Ocurrió un error interno al procesar la solicitud.",
    )


def registrar_manejadores(app: FastAPI) -> None:
    """Registra los manejadores globales de MySQL, HTTP y validación.

    Args:
        app: Aplicación FastAPI que recibirá los manejadores.

    Returns:
        None: Registra los manejadores de excepciones en la aplicación.
    """
    app.add_exception_handler(MySQLError, manejar_mysql_error)
    app.add_exception_handler(HTTPException, manejar_http_error)
    app.add_exception_handler(StarletteHTTPException, manejar_http_error)
    app.add_exception_handler(RequestValidationError, manejar_validacion_error)
    app.add_exception_handler(Exception, manejar_error_inesperado)
