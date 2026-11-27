"""
Programa: Backend Alquiler de Patinetas y Ciclas Eléctricas
Objetivo: Registrar cambios de puntos de acopio y su actor en MySQL.
Fecha: 2026-11-26
Programador: Maikel Zapata 

Los eventos usan el cursor de la misma transacción del cambio principal.
"""
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import Request

Operacion = Literal["I", "U", "D"]


def obtener_usuario(request: Request) -> str:
    """Obtiene el actor del encabezado X-Usuario o de la IP de origen.

    Args:
        request: Solicitud HTTP que contiene el encabezado y el cliente.

    Returns:
        str: Actor limitado a 100 caracteres para la columna de auditoría.
    """
    usuario = request.headers.get("X-Usuario", "").strip()
    if not usuario and request.client is not None:
        usuario = request.client.host
    return (usuario or "desconocido")[:100]


def _json_default(value: Any) -> str:
    """Serializa fechas y valores DECIMAL sin perder precisión.

    Args:
        value: Valor que el codificador JSON no reconoce directamente.

    Returns:
        str: Representación ISO de fechas o decimal exacto.

    Raises:
        TypeError: Si el valor no es una fecha ni un Decimal.
    """
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"Tipo no serializable: {type(value).__name__}")


def registrar_cambio(
    cursor: Any,
    operacion: Operacion,
    id_punto: int,
    anteriores: dict[str, Any] | None,
    nuevos: dict[str, Any] | None,
    usuario: str,
) -> None:
    """Inserta el evento de auditoría dentro de la transacción recibida.

    Args:
        cursor: Cursor activo asociado a la transacción del cambio.
        operacion: Código `I`, `U` o `D`.
        id_punto: Clave primaria del punto de acopio afectado.
        anteriores: Snapshot previo o `None` para una inserción.
        nuevos: Snapshot posterior o `None` para una eliminación.
        usuario: Actor registrado para la solicitud.

    Returns:
        None: Inserta el evento usando el cursor de la transacción.
    """
    valores = (
        operacion,
        id_punto,
        json.dumps(anteriores, ensure_ascii=False, default=_json_default)
        if anteriores is not None
        else None,
        json.dumps(nuevos, ensure_ascii=False, default=_json_default)
        if nuevos is not None
        else None,
        usuario,
    )
    cursor.execute(
        "INSERT INTO auditoria_puntos_acopio "
        "(operacion, id_punto, datosAnteriores, datosNuevos, usuario) "
        "VALUES (%s, %s, %s, %s, %s)",
        valores,
    )
