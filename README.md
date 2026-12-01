# FastAPI E-commerce API

REST API para un sistema de E-commerce desarrollada con **FastAPI**, **SQLAlchemy** y **PostgreSQL**. Arquitectura por capas, validación de datos, bases de datos relacionales y autenticación con JWT.

---

## Stack tecnológico

- **Lenguaje:** [Python 3.11+](https://www.python.org/)
- **Framework API:** [FastAPI](https://fastapi.tiangolo.com/) + [Uvicorn](https://www.uvicorn.org/)
- **Validación y configuración:** [Pydantic v2](https://docs.pydantic.dev/) + `pydantic-settings`
- **ORM:** [SQLAlchemy 2.x](https://www.sqlalchemy.org/)
- **Base de datos:** [PostgreSQL](https://www.postgresql.org/) (`psycopg` 3)

---

## Requisitos previos

- [Python 3.11+](https://www.python.org/)
- [PostgreSQL](https://www.postgresql.org/) instalado y en ejecución
- [Git](https://git-scm.com/)

---

## Instalación y activación del servidor

### 1. Clonar el repositorio

```bash
git clone https://github.com/itsronalds/fastapi-ecommerce.git
cd fastapi-ecommerce
```

### 2. Crear y activar el entorno virtual

```bash
python -m venv venv
```

**Windows (PowerShell / CMD):**
```bash
.\venv\Scripts\activate
```

**Linux / macOS:**
```bash
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno

Crea un archivo `.env` en la raíz del proyecto a partir de `.env.example` y configura la conexión a tu base de datos PostgreSQL y agregar la firma de JWT:

```env
DATABASE_URL=postgresql+psycopg://usuario:password@localhost:5432/nombre_bd
JWT_SECRET=xxxxx
```

`JWT_SECRET` es obligatorio y debe tener al menos 32 caracteres. Puedes generar uno con:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

`JWT_ALGORITHM` (por defecto `HS256`) y `JWT_EXPIRE_MINUTES` (por defecto `60`) son opcionales.

> Nunca subas tu archivo `.env` al repositorio.

### 5. Crear las tablas en la base de datos

```bash
python -m src.db.init_db
```

### 6. Ejecutar el servidor

Usando `main.py` (inicia en `http://127.0.0.1:8000` con auto reload):

```bash
python main.py
```

O directamente con `uvicorn` (puerto `8000`):

```bash
uvicorn src.app:app --host 127.0.0.1 --port 8000 --reload
```

### 7. Crear el usuario administrador

`POST /register` siempre crea usuarios con rol `user`. Para tener un administrador, registra un usuario y luego promuévelo manualmente en PostgreSQL:

```sql
UPDATE users SET role = 'admin' WHERE id = <id del usuario>;
```

El rol se consulta en la base de datos en cada petición, así que el cambio aplica de inmediato, incluso con un token emitido antes del `UPDATE`.

---

## Documentación interactiva

Una vez levantado el servidor, puedes probar todos los endpoints desde el navegador:

- **Swagger UI:** `http://127.0.0.1:8000/docs`

Para las rutas protegidas, inicia sesión con `POST /login`, copia el `access_token` y pégalo en el botón **Authorize** de Swagger.

---

## Estructura del proyecto

```text
fastapi-ecommerce/
├── docs/                  # Documentación técnica (arquitectura de BD)
├── tasks/                 # Guías y milestones para estudiantes (.md y .pdf)
├── src/
│   ├── app.py             # Instancia de FastAPI, manejo de errores y registro de routers
│   ├── core/              # config.py, errors.py (errores de dominio) y security.py (bcrypt/JWT)
│   ├── db/                # session.py (Base, sesión, transaction), registry.py e init_db.py
│   ├── modules/           # Un paquete por funcionalidad (arquitectura por módulos)
│   │   ├── auth/          # Usuarios, registro, login y dependencias de JWT/rol
│   │   ├── catalog/       # Categorías y productos
│   │   └── orders/        # Órdenes de compra y reserva de stock
│   └── static/            # Archivos estáticos (index.html)
├── tests/                 # Pruebas automatizadas con pytest
├── main.py                # Punto de entrada para ejecutar Uvicorn
├── pytest.ini             # Configuración de pytest
├── .env.example           # Plantilla de variables de entorno
└── requirements.txt       # Dependencias del proyecto
```

Cada módulo de `src/modules/` agrupa todo lo suyo: `models.py`, `schemas.py`, `repository.py` (acceso a datos), `service.py` (reglas de negocio y transacciones) y `router.py` (HTTP).

### Decisiones de diseño

- **Errores de dominio:** los servicios lanzan `AppError` (`NotFoundError`, `ConflictError`, ...) sin conocer HTTP; `src/app.py` los traduce a `{"detail": "..."}`.
- **Transacciones:** `with transaction(db):` confirma al terminar y revierte ante cualquier excepción; los repositorios solo hacen `flush`.
- **Stock:** `POST /orders` descuenta el stock con un único `UPDATE ... WHERE stock >= cantidad RETURNING price`. Esa sentencia es atómica y entrega el precio vigente, así que dos compras simultáneas no pueden dejar el stock negativo y no hace falta bloquear filas.
- **Productos repetidos en una orden:** sus cantidades se suman antes de validar el stock.
- **Login:** compara siempre contra un hash bcrypt (aunque el email no exista) para que el tiempo de respuesta no revele qué emails están registrados; los emails se guardan en minúsculas.

---

## Endpoints actuales

| Recurso | Método | Ruta | Acceso | Descripción |
|---|---|---|---|---|
| General | `GET` | `/` | Público | Endpoint de prueba (`Hello World`) |
| General | `GET` | `/home` | Público | Devuelve `src/static/index.html` |
| Auth | `POST` | `/register` | Público | Registra un usuario con rol `user` |
| Auth | `POST` | `/login` | Público | Devuelve un JWT con fecha de expiración |
| Categorías | `GET` | `/categories` | Público | Lista todas las categorías |
| Categorías | `GET` | `/categories/{category_id}` | Público | Obtiene una categoría por ID |
| Categorías | `POST` | `/categories` | Admin | Crea una categoría |
| Categorías | `PUT` | `/categories/{category_id}` | Admin | Actualiza una categoría |
| Categorías | `DELETE` | `/categories/{category_id}` | Admin | Elimina una categoría sin productos |
| Productos | `GET` | `/products` | Público | Lista todos los productos |
| Productos | `POST` | `/products` | Admin | Crea un producto |
| Productos | `PUT` | `/products/{product_id}` | Admin | Actualiza un producto |
| Productos | `DELETE` | `/products/{product_id}` | Admin | Elimina un producto que no esté en órdenes |
| Órdenes | `POST` | `/orders` | Autenticado | Crea una orden y descuenta el stock |
| Órdenes | `GET` | `/orders` | Autenticado | Lista las órdenes propias (un admin ve todas); admite `limit` y `offset` |
| Órdenes | `GET` | `/orders/{order_id}` | Dueño o admin | Muestra una orden con sus ítems |

Sin token o con un token inválido o expirado, las rutas protegidas responden `401`; si el usuario no tiene el rol requerido, responden `403`.

---

## Pruebas automatizadas

Las pruebas usan una base SQLite en memoria (nunca tocan tu base de PostgreSQL):

```bash
pytest
```

---

## Material del curso y actividades

- **Arquitectura de base de datos (DBML / dbdiagram.io):** [docs/db-architecture.md](docs/db-architecture.md)
- **Tareas y Milestones del proyecto:** [tasks/milestones.md](tasks/milestones.md) · [Versión PDF](tasks/milestones.pdf)

---

## Comandos útiles de referencia

```bash
# Instalar FastAPI desde cero
pip install "fastapi[standard]"

# Guardar las dependencias instaladas en requirements.txt (similar a package.json)
pip freeze > requirements.txt

# Crear tablas definidas en src/models/
python -m src.db.init_db

# Levantar servidor manualmente con Uvicorn
uvicorn src.app:app --host 127.0.0.1 --port 8000 --reload
```
