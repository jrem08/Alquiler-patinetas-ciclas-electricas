"""
Programa: Backend Alquiler de Patinetas y Ciclas Eléctricas
Objetivo: Crear la aplicación FastAPI y registrar sus componentes globales.
Fecha: 2026-11-26
Programador: Equipo del proyecto

Este es el punto de entrada ASGI; la lógica de rutas y datos vive en módulos
separados.
"""
from fastapi import FastAPI

from app.errors import registrar_manejadores
from app.routers.puntos_acopio import router as puntos_acopio_router
from app.routers.puntos_acopio import zonas_router

app = FastAPI(
    title="Alquiler de Patinetas y Ciclas Eléctricas API",
    description="API REST para gestionar zonas y puntos de acopio.",
    version="2.0.0",
)

registrar_manejadores(app)
app.include_router(puntos_acopio_router)
app.include_router(zonas_router)
