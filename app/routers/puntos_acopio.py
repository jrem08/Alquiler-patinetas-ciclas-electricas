"""
Programa: Backend Alquiler de Patinetas y Ciclas Eléctricas
Objetivo: Exponer la lectura de zonas y el CRUD de puntos de acopio.
Fecha: 2026-11-26
Programador: Juan Rengifo

Las reglas de entrada, conexiones, errores y auditoría se delegan a sus capas.
"""
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Request, Response, status

from app.auditoria import obtener_usuario, registrar_cambio
from app.db_connection import get_connection, transaction
from app.errors import ERROR_RESPONSES
from app.schemas import (
    PuntoAcopioActualizar,
    PuntoAcopioActualizarParcial,
    PuntoAcopioCrear,
    PuntoAcopioRespuesta,
    ZonaRespuesta,
)

router = APIRouter(prefix="/puntos-acopio", tags=["Puntos de acopio"])
zonas_router = APIRouter(prefix="/zonas", tags=["Zonas"])

ID_POSITIVO_PATH = Annotated[int, Path(ge=1)]

SELECT_PUNTOS = (
    "SELECT id_punto, id_zona, nombre, direccion, latitud, longitud, "
    "capacidad_maxima, fecha_creacion FROM puntos_acopio"
)

_COLUMNAS_ACTUALIZABLES = {
    "id_zona": "id_zona",
    "nombre": "nombre",
    "direccion": "direccion",
    "latitud": "latitud",
    "longitud": "longitud",
    "capacidad_maxima": "capacidad_maxima",
}


def _buscar_punto(cursor: Any, id_punto: int) -> dict[str, Any] | None:
    """Busca un punto por clave primaria mediante un parámetro SQL.

    Args:
        cursor: Cursor activo de MySQL.
        id_punto: Clave primaria del punto de acopio.

    Returns:
        dict[str, Any] | None: Fila encontrada o `None`.
    """
    cursor.execute(f"{SELECT_PUNTOS} WHERE id_punto = %s", (id_punto,))
    return cursor.fetchone()


def _exigir_punto(cursor: Any, id_punto: int) -> dict[str, Any]:
    """Busca un punto o genera un error HTTP 404.

    Args:
        cursor: Cursor activo de MySQL.
        id_punto: Clave primaria del punto de acopio.

    Returns:
        dict[str, Any]: Fila del punto encontrado.

    Raises:
        HTTPException: Si no existe un punto con esa clave.
    """
    punto = _buscar_punto(cursor, id_punto)
    if punto is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe un punto de acopio con id_punto {id_punto}.",
        )
    return punto


def _exigir_zona(cursor: Any, id_zona: int) -> None:
    """Valida que la zona asociada exista antes de escribir el punto.

    Args:
        cursor: Cursor activo de MySQL.
        id_zona: Clave primaria de la zona asociada.

    Raises:
        HTTPException: Si no existe la zona indicada.
    """
    cursor.execute("SELECT id_zona FROM zonas WHERE id_zona = %s", (id_zona,))
    if cursor.fetchone() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe una zona con id_zona {id_zona}.",
        )


def _actualizar_punto(
    cursor: Any,
    id_punto: int,
    cambios: dict[str, Any],
) -> None:
    """Actualiza las columnas incluidas en la lista permitida.

    Args:
        cursor: Cursor activo de MySQL.
        id_punto: Clave primaria del registro que se actualiza.
        cambios: Valores validados a escribir.

    Returns:
        None: Ejecuta el UPDATE y no devuelve un valor.
    """
    campos = [campo for campo in _COLUMNAS_ACTUALIZABLES if campo in cambios]
    asignaciones = ", ".join(
        f"{_COLUMNAS_ACTUALIZABLES[campo]} = %s" for campo in campos
    )
    valores = tuple(cambios[campo] for campo in campos) + (id_punto,)
    cursor.execute(
        f"UPDATE puntos_acopio SET {asignaciones} WHERE id_punto = %s",
        valores,
    )


@zonas_router.get(
    "",
    response_model=list[ZonaRespuesta],
    responses=ERROR_RESPONSES,
    summary="Listar zonas",
)
def listar_zonas() -> list[dict[str, Any]]:
    """Devuelve las zonas disponibles para asociar a un punto de acopio.

    Returns:
        list[dict[str, Any]]: Filas que FastAPI valida con `ZonaRespuesta`.
    """
    with get_connection() as connection:
        with connection.cursor(dictionary=True) as cursor:
            cursor.execute(
                "SELECT id_zona, nombre, latitud, longitud, radio_cobertura_m "
                "FROM zonas ORDER BY id_zona"
            )
            return cursor.fetchall()


@router.post(
    "",
    response_model=PuntoAcopioRespuesta,
    status_code=status.HTTP_201_CREATED,
    responses=ERROR_RESPONSES,
    summary="Crear punto de acopio",
)
def crear_punto_acopio(
    punto: PuntoAcopioCrear,
    request: Request,
) -> dict[str, Any]:
    """Crea un punto y registra la inserción en la misma transacción.

    Args:
        punto: Datos validados del nuevo punto de acopio.
        request: Solicitud HTTP usada para identificar al actor de auditoría.

    Returns:
        dict[str, Any]: Registro creado para validar con `PuntoAcopioRespuesta`.
    """
    with transaction() as connection:
        with connection.cursor(dictionary=True) as cursor:
            _exigir_zona(cursor, punto.id_zona)
            cursor.execute(
                "INSERT INTO puntos_acopio "
                "(id_zona, nombre, direccion, latitud, longitud, capacidad_maxima) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    punto.id_zona,
                    punto.nombre,
                    punto.direccion,
                    punto.latitud,
                    punto.longitud,
                    punto.capacidad_maxima,
                ),
            )
            cursor.execute(f"{SELECT_PUNTOS} WHERE id_punto = %s", (cursor.lastrowid,))
            creado = cursor.fetchone()
            if creado is None:
                raise RuntimeError("No se pudo recuperar el punto recién creado.")
            registrar_cambio(
                cursor,
                "I",
                creado["id_punto"],
                None,
                creado,
                obtener_usuario(request),
            )
            return creado


@router.get(
    "",
    response_model=list[PuntoAcopioRespuesta],
    responses=ERROR_RESPONSES,
    summary="Listar puntos de acopio",
)
def listar_puntos_acopio() -> list[dict[str, Any]]:
    """Devuelve todos los puntos ordenados por su clave primaria.

    Returns:
        list[dict[str, Any]]: Filas de puntos de acopio.
    """
    with get_connection() as connection:
        with connection.cursor(dictionary=True) as cursor:
            cursor.execute(f"{SELECT_PUNTOS} ORDER BY id_punto")
            return cursor.fetchall()


@router.get(
    "/{id_punto}",
    response_model=PuntoAcopioRespuesta,
    responses=ERROR_RESPONSES,
    summary="Consultar punto de acopio",
)
def obtener_punto_acopio(id_punto: ID_POSITIVO_PATH) -> dict[str, Any]:
    """Busca un punto por clave primaria sin generar auditoría.

    Args:
        id_punto: Clave primaria tomada de la ruta.

    Returns:
        dict[str, Any]: Registro encontrado.

    Raises:
        HTTPException: Si el punto no existe.
    """
    with get_connection() as connection:
        with connection.cursor(dictionary=True) as cursor:
            return _exigir_punto(cursor, id_punto)


@router.put(
    "/{id_punto}",
    response_model=PuntoAcopioRespuesta,
    responses=ERROR_RESPONSES,
    summary="Reemplazar punto de acopio",
)
def actualizar_punto_acopio(
    id_punto: ID_POSITIVO_PATH,
    datos: PuntoAcopioActualizar,
    request: Request,
) -> dict[str, Any]:
    """Reemplaza los campos editables y registra el cambio.

    Args:
        id_punto: Clave primaria tomada de la ruta.
        datos: Conjunto completo de campos validados.
        request: Solicitud HTTP usada para identificar al actor.

    Returns:
        dict[str, Any]: Registro actualizado.

    Raises:
        HTTPException: Si no existe el punto o la zona solicitada.
    """
    with transaction() as connection:
        with connection.cursor(dictionary=True) as cursor:
            anterior = _exigir_punto(cursor, id_punto)
            _exigir_zona(cursor, datos.id_zona)
            _actualizar_punto(cursor, id_punto, datos.model_dump())
            actualizado = _exigir_punto(cursor, id_punto)
            registrar_cambio(
                cursor,
                "U",
                id_punto,
                anterior,
                actualizado,
                obtener_usuario(request),
            )
            return actualizado


@router.patch(
    "/{id_punto}",
    response_model=PuntoAcopioRespuesta,
    responses=ERROR_RESPONSES,
    summary="Actualizar parcialmente punto de acopio",
)
def actualizar_punto_acopio_parcial(
    id_punto: ID_POSITIVO_PATH,
    datos: PuntoAcopioActualizarParcial,
    request: Request,
) -> dict[str, Any]:
    """Actualiza solo los campos enviados y registra el cambio.

    Args:
        id_punto: Clave primaria tomada de la ruta.
        datos: Campos parciales validados del punto.
        request: Solicitud HTTP usada para identificar al actor.

    Returns:
        dict[str, Any]: Registro actualizado.

    Raises:
        HTTPException: Si no existe el punto o la zona solicitada.
    """
    cambios = datos.model_dump(exclude_unset=True)
    with transaction() as connection:
        with connection.cursor(dictionary=True) as cursor:
            anterior = _exigir_punto(cursor, id_punto)
            if "id_zona" in cambios:
                _exigir_zona(cursor, cambios["id_zona"])
            _actualizar_punto(cursor, id_punto, cambios)
            actualizado = _exigir_punto(cursor, id_punto)
            registrar_cambio(
                cursor,
                "U",
                id_punto,
                anterior,
                actualizado,
                obtener_usuario(request),
            )
            return actualizado


@router.delete(
    "/{id_punto}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    responses=ERROR_RESPONSES,
    summary="Eliminar punto de acopio",
)
def eliminar_punto_acopio(
    id_punto: ID_POSITIVO_PATH,
    request: Request,
) -> Response:
    """Elimina un punto, audita su snapshot y responde sin cuerpo.

    Args:
        id_punto: Clave primaria del punto tomada de la ruta.
        request: Solicitud HTTP usada para identificar al actor.

    Returns:
        Response: Respuesta HTTP 204 sin contenido.

    Raises:
        HTTPException: Si el punto no existe.
    """
    with transaction() as connection:
        with connection.cursor(dictionary=True) as cursor:
            anterior = _exigir_punto(cursor, id_punto)
            cursor.execute(
                "DELETE FROM puntos_acopio WHERE id_punto = %s",
                (id_punto,),
            )
            registrar_cambio(
                cursor,
                "D",
                id_punto,
                anterior,
                None,
                obtener_usuario(request),
            )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
