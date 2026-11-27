"""
Programa: Backend Alquiler de Patinetas y Ciclas Eléctricas
Objetivo: Validar los contratos de zonas y puntos de acopio.
Fecha: 2026-11-26
Programador: Juan Rengifo

Este módulo define únicamente modelos Pydantic para la API.
"""
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

IdPositivo = Annotated[int, Field(gt=0)]
NombreZona = Annotated[str, Field(min_length=1, max_length=100)]
NombrePunto = Annotated[str, Field(min_length=1, max_length=100)]
Direccion = Annotated[str, Field(min_length=1, max_length=200)]
Latitud = Annotated[
    Decimal,
    Field(max_digits=10, decimal_places=7, ge=Decimal("-90"), le=Decimal("90")),
]
Longitud = Annotated[
    Decimal,
    Field(max_digits=10, decimal_places=7, ge=Decimal("-180"), le=Decimal("180")),
]
RadioCobertura = Annotated[Decimal, Field(gt=0)]
Capacidad = Annotated[int, Field(gt=0)]


class ZonaRespuesta(BaseModel):
    """Representación de una zona disponible para asignar puntos de acopio."""

    id_zona: IdPositivo
    nombre: NombreZona
    latitud: Latitud
    longitud: Longitud
    radio_cobertura_m: float


class PuntoAcopioBase(BaseModel):
    """Campos compartidos para crear o reemplazar un punto de acopio."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    id_zona: IdPositivo
    nombre: NombrePunto
    direccion: Direccion
    latitud: Latitud
    longitud: Longitud
    capacidad_maxima: Capacidad


class PuntoAcopioCrear(PuntoAcopioBase):
    """Cuerpo requerido para crear un punto de acopio."""


class PuntoAcopioActualizar(PuntoAcopioBase):
    """Cuerpo completo requerido para reemplazar un punto de acopio."""


class PuntoAcopioActualizarParcial(BaseModel):
    """Campos opcionales para actualizar parcialmente un punto de acopio."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    id_zona: IdPositivo | None = None
    nombre: NombrePunto | None = None
    direccion: Direccion | None = None
    latitud: Latitud | None = None
    longitud: Longitud | None = None
    capacidad_maxima: Capacidad | None = None

    @model_validator(mode="after")
    def validar_campos_enviados(self) -> Self:
        """Rechaza un PATCH vacío o con valores explícitamente nulos.

        Returns:
            Self: Modelo parcial que contiene al menos un campo válido.

        Raises:
            ValueError: Si no hay cambios o algún valor enviado es `None`.
        """
        if not self.model_fields_set:
            raise ValueError("Debe enviar al menos un campo para actualizar.")
        if any(getattr(self, campo) is None for campo in self.model_fields_set):
            raise ValueError("Los campos enviados no pueden ser null.")
        return self


class PuntoAcopioRespuesta(BaseModel):
    """Representación pública de una fila de `puntos_acopio`."""

    model_config = ConfigDict(from_attributes=True)

    id_punto: IdPositivo
    id_zona: IdPositivo
    nombre: NombrePunto
    direccion: Direccion
    latitud: Latitud
    longitud: Longitud
    capacidad_maxima: Capacidad
    fecha_creacion: datetime | None


class ErrorDetalle(BaseModel):
    """Detalle legible de un campo que produjo un error de validación."""

    campo: str
    mensaje: str
    tipo: str


class ErrorInfo(BaseModel):
    """Metadatos comunes de una respuesta de error."""

    codigo: int
    tipo: str
    mensaje: str
    detalles: list[ErrorDetalle] | None = None


class ErrorRespuesta(BaseModel):
    """Envoltura JSON uniforme para todos los errores HTTP."""

    error: ErrorInfo
