# Diccionario de conceptos — API de puntos de acopio

## Mapa del proyecto

| Archivo | Responsabilidad |
|---|---|
| [`main.py`](./main.py) | Crea la aplicación FastAPI y registra los routers y manejadores. |
| [`app/schemas.py`](./app/schemas.py) | Define los contratos Pydantic para zonas, puntos y errores. |
| [`app/routers/puntos_acopio.py`](./app/routers/puntos_acopio.py) | Expone el CRUD de puntos y la lectura de zonas. |
| [`app/db_connection.py`](./app/db_connection.py) | Carga configuración y entrega conexiones desde el pool singleton. |
| [`app/errors.py`](./app/errors.py) | Traduce errores de MySQL, HTTP, validación e inesperados. |
| [`app/auditoria.py`](./app/auditoria.py) | Registra actor y snapshots transaccionales. |
| [`database/01_bd_alquiler_electricos.sql`](./database/01_bd_alquiler_electricos.sql) | Crea las tablas `zonas` y `puntos_acopio`. |
| [`database/02_auditoria_puntos_acopio.sql`](./database/02_auditoria_puntos_acopio.sql) | Crea la tabla de auditoría. |
| [`requirements.txt`](./requirements.txt) | Fija las dependencias del backend. |
| [`.env.example`](./.env.example) | Ejemplo de variables de conexión sin secretos. |

## Modelo de datos

La base `bd_alquiler_electricos` contiene:

- `zonas`: nombre, coordenadas y radio de cobertura.
- `puntos_acopio`: zona asociada, nombre, dirección, coordenadas y capacidad.
- `auditoria_puntos_acopio`: operación, punto afectado, snapshots JSON, actor
  y fecha. No tiene una FK a `puntos_acopio`, por lo que conserva los eventos
  después de borrar un punto.

La FK `puntos_acopio.id_zona -> zonas.id_zona` usa `ON DELETE RESTRICT`. La API
expone `GET /zonas` para consultar IDs disponibles y comprueba la zona antes de
crear o actualizar un punto.

## API HTTP

| Operación | Método y ruta | Estado |
|---|---|---:|
| Listar zonas | `GET /zonas` | `200` |
| Crear punto | `POST /puntos-acopio` | `201` |
| Listar puntos | `GET /puntos-acopio` | `200` |
| Consultar punto | `GET /puntos-acopio/{id_punto}` | `200` |
| Reemplazar | `PUT /puntos-acopio/{id_punto}` | `200` |
| Actualizar parcialmente | `PATCH /puntos-acopio/{id_punto}` | `200` |
| Eliminar | `DELETE /puntos-acopio/{id_punto}` | `204` |

Las rutas están agrupadas mediante `APIRouter` y documentadas en Swagger bajo
`/docs`. Cada ruta de puntos define su `response_model`; las escrituras registran
auditoría y las lecturas `GET` no.

## Validación Pydantic

`PuntoAcopioCrear` y `PuntoAcopioActualizar` requieren todos los campos
editables. `PuntoAcopioActualizarParcial` acepta los campos omitidos, pero
rechaza el cuerpo vacío y `null`. Los límites se alinean con el esquema SQL:

- `nombre`: máximo 100 caracteres.
- `direccion`: máximo 200 caracteres.
- `latitud`: `DECIMAL(10,7)` entre -90 y 90.
- `longitud`: `DECIMAL(10,7)` entre -180 y 180.
- `capacidad_maxima`: entero positivo.
- `id_zona`: entero positivo y existente.

Un dato inválido responde `422` antes de abrir una conexión a la base de datos.

## Conexión y transacciones

`app/db_connection.py` carga las variables de `.env` y crea perezosamente un
`MySQLConnectionPool` de cinco conexiones. `get_connection()` devuelve la
conexión al pool al salir del contexto. `transaction()` confirma al terminar
correctamente y revierte si ocurre una excepción.

Los valores de SQL se pasan mediante parámetros `%s`. Los nombres de columna
usados en las actualizaciones provienen de un mapa fijo.

## Auditoría y errores

Cada `POST`, `PUT`, `PATCH` o `DELETE` inserta un evento `I`, `U` o `D` con
`id_punto`, snapshot anterior/nuevo, usuario y fecha. La escritura y su evento
comparten conexión y transacción; si falla cualquiera, se revierten ambos.
El usuario viene del encabezado `X-Usuario` o de la IP de origen.

Los manejadores globales devuelven una envoltura JSON uniforme: MySQL duplicado
se traduce a `409`, HTTP de negocio a su estado, validación a `422` y errores
inesperados a `500`.
