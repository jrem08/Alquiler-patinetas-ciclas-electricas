# Guía paso a paso — API de puntos de acopio

## 1. Preparar MySQL y el entorno

1. Inicia MySQL.
2. Ejecuta [`database/01_bd_alquiler_electricos.sql`](./database/01_bd_alquiler_electricos.sql)
   en Workbench. Crea `bd_alquiler_electricos`, las tablas `zonas` y
   `puntos_acopio`, y agrega tres zonas de demostración.
3. Ejecuta [`database/02_auditoria_puntos_acopio.sql`](./database/02_auditoria_puntos_acopio.sql)
   para crear `auditoria_puntos_acopio`.
4. Copia `.env.example` como `.env` y configura las credenciales locales.
   Verifica `DB_NAME=bd_alquiler_electricos`; no compartas los secretos.
5. Desde la raíz del proyecto, crea y activa el entorno virtual:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

6. Instala las dependencias fijadas:

   ```powershell
   pip install -r requirements.txt
   ```

El `.gitignore` excluye `.venv/` y `.env`. El usuario runtime de MySQL debe
tener permisos DML sobre `bd_alquiler_electricos`; no necesita crear tablas.

## 2. Iniciar FastAPI

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Abre `http://127.0.0.1:8000/docs` para probar la API en Swagger UI. La app y
OpenAPI se pueden cargar sin consultar MySQL; la primera ruta de datos crea el
pool singleton y conecta con la base configurada.

Pruebas automáticas sin conexión real a MySQL:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 3. Capas y flujo

```text
Swagger
  ├── GET /zonas ───────────────► listar zonas para seleccionar id_zona
  └── POST /puntos-acopio + JSON
          ▼
      Pydantic valida el cuerpo
          ├── inválido ─────────► HTTP 422 uniforme, sin SQL
          ▼
      app/routers/puntos_acopio.py
          ├── db_connection.py: pool y transacción
          └── auditoria.py: evento en la misma transacción
                    ▼
                 HTTP 201
```

| Archivo | Responsabilidad |
|---|---|
| [`main.py`](./main.py) | Crea FastAPI, registra errores e incluye los routers. |
| [`app/schemas.py`](./app/schemas.py) | Valida solicitudes y respuestas con Pydantic. |
| [`app/routers/puntos_acopio.py`](./app/routers/puntos_acopio.py) | Implementa CRUD de puntos y lectura de zonas. |
| [`app/db_connection.py`](./app/db_connection.py) | Pool singleton, context manager y transacciones MySQL. |
| [`app/errors.py`](./app/errors.py) | Handlers globales y modelos OpenAPI de error. |
| [`app/auditoria.py`](./app/auditoria.py) | Actor y snapshots de cada escritura. |

## 4. Endpoints

| Operación | Método y ruta | Estado exitoso |
|---|---|---:|
| Listar zonas | `GET /zonas` | `200` |
| Crear punto | `POST /puntos-acopio` | `201` |
| Listar puntos | `GET /puntos-acopio` | `200` |
| Consultar punto | `GET /puntos-acopio/{id_punto}` | `200` |
| Reemplazar punto | `PUT /puntos-acopio/{id_punto}` | `200` |
| Actualizar campos | `PATCH /puntos-acopio/{id_punto}` | `200` |
| Eliminar punto | `DELETE /puntos-acopio/{id_punto}` | `204` |

`GET /zonas` devuelve las zonas disponibles y sus IDs para el campo `id_zona`.
El backend verifica que la zona exista antes de insertar o actualizar un punto.

## 5. Validaciones y ejemplo

- `id_zona`: entero positivo que debe corresponder a una zona existente.
- `nombre`: texto de 1 a 100 caracteres.
- `direccion`: texto de 1 a 200 caracteres.
- `latitud`: decimal con hasta 7 posiciones decimales, entre -90 y 90.
- `longitud`: decimal con hasta 7 posiciones decimales, entre -180 y 180.
- `capacidad_maxima`: entero positivo.
- `POST` y `PUT` requieren todos los campos; `PATCH` acepta campos omitidos,
  pero rechaza cuerpos vacíos o valores `null`.

Ejemplo para `POST /puntos-acopio`:

```json
{
  "id_zona": 1,
  "nombre": "Punto Centro",
  "direccion": "Calle de prueba 123",
  "latitud": 4.8133000,
  "longitud": -75.6961000,
  "capacidad_maxima": 30
}
```

## 6. Errores y auditoría

| Situación | Código |
|---|---:|
| Error de negocio / zona o punto inexistente | `404` |
| Valor duplicado | `409` |
| Entrada inválida | `422` |
| Otro error MySQL o excepción inesperada | `500` |

Los errores comparten la envoltura JSON `error`; los de validación agregan
detalles por campo. Las escrituras `POST`, `PUT`, `PATCH` y `DELETE` guardan
operación (`I`, `U`, `D`), `id_punto`, snapshots anterior/nuevo, actor y fecha.
La fila de auditoría se inserta en la misma transacción que el cambio; `GET` no
genera eventos. El actor viene de `X-Usuario` o de la IP si falta el encabezado.

Para comprobar la evidencia en Workbench:

```sql
SELECT id_auditoria, operacion, id_punto, datosAnteriores, datosNuevos,
       usuario, fechaEvento
FROM auditoria_puntos_acopio
ORDER BY id_auditoria DESC;
```

## 7. Demostración recomendada

1. `GET /zonas`: identifica un `id_zona`.
2. `POST /puntos-acopio`: crea el punto y genera auditoría `I`.
3. `GET /puntos-acopio` y `GET /puntos-acopio/{id_punto}`: consultan sin auditar.
4. `PATCH /puntos-acopio/{id_punto}` con `{"capacidad_maxima":40}`: genera `U`.
5. Envía coordenadas fuera del rango o una capacidad `0`: debe responder `422`.
6. `DELETE /puntos-acopio/{id_punto}`: responde `204` y genera `D`.
7. Repite el `GET`: debe responder `404`; la auditoría de eliminación permanece.

Usa una base de pruebas y no ejecutes escrituras sobre datos de producción.
