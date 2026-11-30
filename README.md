# Project Management API

API REST para gestionar proyectos colaborativos con roles por proyecto, miembros y tareas.

Monolito modular.

## Alcance (MVP)

| Módulo | Funcionalidad |
|---|---|
| **AUTH** | Registro, inicio y cierre de sesión, renovación de sesión, cambio de contraseña y de correo, desactivación de cuenta |
| **USERS** | Perfil propio y búsqueda de usuarios 												|
| **PROJECTS** | Crear, listar, consultar, editar, eliminar lógicamente, papelera, restaurar, transferir propiedad y eliminar permanentemente |
| **MEMBERS** | Agregar, consultar, cambiar rol, retirar y abandonar el proyecto (roles: propietario, administrador, miembro, observador) |
| **TASKS** | Crear, listar, consultar, editar, asignar, cambiar estado y eliminar |

**Roles del projecto:** propietario, administrador, miembro y observador.

**Fuera del MVP:** equipos e historial de actividad.

## Stack

Python 3.14 · FastAPI · PostgreSQL · SQLAlchemy · Alembic · Pydantic ·
Argon2 (hash de contraseñas) · PyJWT · Pytest · Ruff

## Instalación

Requisitos: Python 3.14 y PostgreSQL 18-alpine. Si ejecutara pruebas necesita una DB para el entorno de pruebas que termine en '_test'

```bash
git clone https://github.com/Josdasim/project-management-api.git
cd project-management-api
python3 -m venv venv
source venv/bin/activate o venv\Scripts\activate
pip install -r requirements.txt o pip install -r requirements-dev.txt
cp .env.example .env      # completar con tus valores
alembic upgrade head
uvicorn src.main:app --reload o Si tiene GNU Make instalado: make run-dev
```

Documentación interactiva (Swagger): `http://localhost:8000/docs`

## Configuración

Variables de entorno (ver `.env.example`):


## Arquitectura

Cada módulo sigue cuatro capas:

- `domain/`: entidades, enums y excepciones de negocio
- `application/`: puertos (Protocols) y un servicio por caso de uso
- `infrastructure/`: modelos ORM y repositorios
- `presentation/`: rutas, esquemas y dependencias de FastAPI

Reglas principales:

- Un módulo importa de otro **solo desde su `public.py`**.
- Los repositorios solo hacen `flush`; el servicio confirma la transacción.
- Excepciones documentadas: AUTH<->USERS, PROJECTS y MEMBERS en un solo paquete,
  y el puerto `MemberTaskUnassigner` (definido en PROJECTS, implementado en TASKS).

## Convenciones de la API

- Rutas bajo `/api/v1`, con `Authorization: Bearer <access_token>`.
- Códigos: `401` sin sesión, `404` recurso inexistente o no miembro, `403` sin permiso,
  `409` conflicto de reglas de negocio, `422` validación.
- Listados paginados (`page`, `page_size`, por defecto 20, máximo 100).

## Pruebas

```bash
pytest              # suite completa
ruff check . && ruff format --check .
```

Resultado: **<N> pruebas pasan** en <tiempo> (AUTH <n>, USERS <n>, PROJECTS y MEMBERS <n>, TASKS <n>).
Cada prueba lleva el comentario `# RF-XXX-NN-CA-NN` con el criterio de aceptación que cubre.

## Documentación

- Frontend: [project-management-frontend](https://github.com/Josdasim/project-management-frontend)


