# Project Management API

API REST para gestionar proyectos colaborativos con roles por proyecto, miembros y tareas, con autenticación JWT.

Construida con FastAPI, SQLAlchemy y PostgreSQL. Implementada como un monolito modular. Cuenta con 32 enpoints distribuidos en cinco modulos.

## Alcance (MVP)

| Módulo | Funcionalidad |
|---|---|
| **AUTH** | Registro, inicio y cierre de sesión, renovación de sesión, cambio de contraseña y de correo, desactivación de cuenta |
| **USERS** | Perfil propio y búsqueda de usuarios |
| **PROJECTS** | Crear, listar, consultar, editar, eliminar lógicamente, papelera, restaurar, transferir propiedad y eliminar permanentemente |
| **MEMBERS** | Agregar, consultar, cambiar rol, retirar y abandonar el proyecto |
| **TASKS** | Crear, listar, consultar, editar, asignar, cambiar estado y eliminar |

**Roles del proyecto:** propietario, administrador, miembro y observador.

**Fuera del MVP:** equipos, historial de actividad Invitaciones a proyectos, cambiar estado del proyecto.

## Stack

Python 3.14 · FastAPI · PostgreSQL · SQLAlchemy · Alembic · Pydantic · Argon2 · PyJWT · Pytest · Ruff

## Requisitos

- Python 3.14 o superior.
- PostgreSQL 18.

Se requiere una base de datos independiente para ejecutar las pruebas automaticas.

## Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/Josdasim/project-management-api.git
cd project-management-api
```

### 2. Crear y activar el entorno virtual

**Linux / macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows PowerShell:**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Instalar las dependencias

Para ejecutar la aplicación:

```bash
pip install -r requirements.txt
```

Para ejecutar también las pruebas y las herramientas de desarrollo:

```bash
pip install -r requirements-dev.txt
```

### 4. Configurar las variables de entorno

Copia el archivo de ejemplo y crea tu archivo `.env`.

**Linux / macOS:**

```bash
cp .env.example .env
```

**Windows PowerShell:**

```powershell
copy .env.example .env
```

Configura las variables necesarias según tu entorno. Consulta la sección de configuración para conocer sus valores.

## Configuración

Las variables de entorno se configuran en el archivo `.env`, tomando como referencia `.env.example`.

| Variable | Obligatoria | Descripción |
|---|---|---|
| `DATABASE_URL` | Sí | URL de conexión a PostgreSQL |
| `JWT_SECRET_KEY` | Sí | Clave para firmar los tokens (mínimo 32 caracteres) |
| `TEST_DATABASE_URL` | No | Base de datos utilizada por las pruebas |
| `JWT_ALGORITHM` | No | Algoritmo de firma (por defecto `HS256`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Duración del token de acceso (por defecto 15 minutos) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | Duración del token de renovación (por defecto 7 días) |
| `CORS_ORIGINS` | No | Orígenes permitidos, definidos como una lista JSON |

Para generar una clave JWT segura:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Base de datos

### 1. Crear una base de datos vacía en PostgreSQL

Desde la terminal del sistema operativo, ejecuta:

```bash
createdb -U TU_USUARIO NOMBRE_BASE
```

Reemplaza `TU_USUARIO` por tu usuario de PostgreSQL y `NOMBRE_BASE` por el nombre que deseas asignarle a la base de datos.

También puedes crearla desde la consola de PostgreSQL:

```bash
psql -U TU_USUARIO
```

Una vez dentro de `psql`, ejecuta:

```sql
CREATE DATABASE NOMBRE_BASE;
```

Sal de la consola con:

```sql
\q
```

### 2. Configurar la conexión

En el archivo `.env`, configura `DATABASE_URL` con los datos de conexión:

```env
DATABASE_URL=postgresql+psycopg://TU_USUARIO:TU_PASSWORD@localhost:5432/NOMBRE_BASE
```

Ajusta los valores según tu configuración de PostgreSQL.

### 3. Crear las tablas

Desde la raíz del proyecto y con el entorno virtual activado, ejecuta:

```bash
alembic upgrade head
```

Este comando aplica las migraciones pendientes y crea las tablas necesarias.

### 4. Cargar los datos de ejemplo (opcional)

Los datos de ejemplo se proporcionan mediante un script SQL independiente del repositorio.

Para cargarlos:

1. Abre PostgreSQL desde la terminal:

   ```bash
   psql -U TU_USUARIO -d NOMBRE_BASE
   ```

2. Copia el contenido completo del script SQL proporcionado por separado y pégalo en la consola de PostgreSQL.

3. Ejecuta las instrucciones SQL.

El script debe ejecutarse una sola vez y después de las migraciones.

Para volver a cargar los datos, recrea la base de datos, ejecuta nuevamente las migraciones y vuelve a ejecutar el script.

El script de datos de ejemplo no forma parte del repositorio.

### Usuarios de ejemplo

Todos tienen la contraseña `ContraseñaSegura-2026`.

| Usuario | Nombre | Correo | Rol en "Sitio web corporativo" |
|---|---|---|---|
| ana_lopez | Ana López | ana.lopez@example.com | Propietario |
| carlos_rojas | Carlos Rojas | carlos.rojas@example.com | Miembro |
| dana_01 | Dana Pérez | dana.perez@example.com | Administradora |

Ademas se crea el proyecto "Campaña de otoño", ya eliminado logicamente.

## Ejecutar la API

Desde la raíz del proyecto y con el entorno virtual activado:

```bash
uvicorn src.main:app --reload
```

Si tienes GNU Make instalado, también puedes ejecutar:

```bash
make run-dev
```

La API estará disponible en:

- API: [http://localhost:8000](http://localhost:8000)
- Documentación interactiva (Swagger): [http://localhost:8000/docs](http://localhost:8000/docs)

## Probar los endpoints

1. Abre la documentación interactiva: [http://localhost:8000/docs](http://localhost:8000/docs).
2. Inicia sesión mediante `POST /api/v1/auth/login` con un usuario de ejemplo (por ejemplo, `ana_lopez` / `ContraseñaSegura-2026`).
3. Copia el `access_token` de la respuesta(sin las comillas).
4. Pulsa **Authorize**, pega el token y confirma.
5. Prueba los demás endpoints de proyectos, miembros y tareas.

## Arquitectura

Cada módulo sigue cuatro capas:

- `domain/`: entidades, enums y excepciones de negocio.
- `application/`: puertos (`Protocols`) y un servicio por caso de uso.
- `infrastructure/`: modelos ORM y repositorios.
- `presentation/`: rutas, esquemas y dependencias de FastAPI.

### Reglas principales

- Un módulo importa de otro únicamente a través de su `public.py`.
- Los repositorios solo ejecutan `flush`; el servicio confirma la transacción.
- Excepciones: AUTH ↔ USERS, PROJECTS y MEMBERS dentro de un mismo paquete, y el puerto `MemberTaskUnassigner` (definido en PROJECTS e implementado en TASKS).

## Convenciones de la API

- Rutas bajo `/api/v1`.
- Autenticación mediante `Authorization: Bearer <access_token>`.
- Códigos HTTP:
  - `401`: sin sesión.
  - `404`: recurso inexistente o usuario que no pertenece al proyecto.
  - `403`: sin permisos.
  - `409`: conflicto con las reglas de negocio.
  - `422`: error de validación.
- Listados paginados mediante `page` y `page_size` (por defecto 20, máximo 100).

## Pruebas

Para ejecutar las pruebas, instala las dependencias de desarrollo:

```bash
pip install -r requirements-dev.txt
```

Configura `TEST_DATABASE_URL` en el archivo `.env` con una base de datos de pruebas distinta de la principal.

Se recomienda que el nombre de esta base de datos termine en `_test`.

Ejecuta la suite completa:

```bash
pytest
```

Para verificar el estilo y formato del código:

```bash
ruff check . && ruff format --check .
```

Cada prueba incluye un comentario `# RF-XXX-NN-CA-NN` que identifica el criterio de aceptación que cubre.

## Documentación

- Frontend: [Project Management Frontend](https://github.com/Josdasim/project-management-frontend)


