import os
from collections.abc import Callable, Iterator

# Las pruebas nunca deben usar la base de desarrollo; JWT_SECRET es un valor de prueba.
# Se definen antes de importar la aplicación porque Settings se carga al importar.
os.environ['DATABASE_URL'] = 'sqlite://'
os.environ['JWT_SECRET'] = 'test-secret-key-only-for-pytest-' + '0123456789abcdef' * 2

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import src.db.registry  # noqa: F401
from src.app import app
from src.db.session import Base, get_db
from src.modules.auth.models import User

DEFAULT_PASSWORD = 'secret-pass-123'


@pytest.fixture
def engine() -> Iterator[Engine]:
    """Base de datos SQLite en memoria, aislada para cada prueba."""
    test_engine = create_engine(
        'sqlite://',
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,
    )

    # SQLite no valida llaves foráneas a menos que se active en cada conexión
    @event.listens_for(test_engine, 'connect')
    def enable_foreign_keys(dbapi_connection, _connection_record) -> None:
        dbapi_connection.execute('PRAGMA foreign_keys=ON')

    Base.metadata.create_all(bind=test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture
def db(session_factory: sessionmaker) -> Iterator[Session]:
    """Sesión para preparar y revisar datos directamente en la base de pruebas."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(session_factory: sessionmaker) -> Iterator[TestClient]:
    """Cliente HTTP que usa la base de pruebas en lugar de PostgreSQL."""

    def override_get_db() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def register_user(client: TestClient) -> Callable[..., dict]:
    """Registra un usuario por la API y devuelve el cuerpo de la respuesta."""

    def _register(email: str, password: str = DEFAULT_PASSWORD) -> dict:
        response = client.post('/register', json={'email': email, 'password': password})
        assert response.status_code == 201, response.text
        return response.json()

    return _register


@pytest.fixture
def auth_headers(
    client: TestClient,
    db: Session,
    register_user: Callable[..., dict],
) -> Callable[..., dict[str, str]]:
    """Registra un usuario, le asigna el rol pedido y devuelve su header Authorization."""

    def _auth_headers(email: str, role: str = 'user') -> dict[str, str]:
        user_data = register_user(email)
        if role != 'user':
            # Equivale al UPDATE manual de rol descrito en el milestone 2.3
            user = db.get(User, user_data['id'])
            user.role = role
            db.commit()
        response = client.post(
            '/login', json={'email': email, 'password': DEFAULT_PASSWORD},
        )
        assert response.status_code == 200, response.text
        return {'Authorization': f"Bearer {response.json()['access_token']}"}

    return _auth_headers


@pytest.fixture
def admin_headers(auth_headers: Callable[..., dict[str, str]]) -> dict[str, str]:
    return auth_headers('admin@example.com', role='admin')


@pytest.fixture
def user_headers(auth_headers: Callable[..., dict[str, str]]) -> dict[str, str]:
    return auth_headers('user@example.com')


@pytest.fixture
def create_category(
    client: TestClient, admin_headers: dict[str, str],
) -> Callable[..., dict]:
    """Crea una categoría por la API como administrador."""

    def _create(name: str = 'Herramientas', description: str | None = None) -> dict:
        response = client.post(
            '/categories',
            json={'name': name, 'description': description},
            headers=admin_headers,
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _create


@pytest.fixture
def create_product(
    client: TestClient,
    admin_headers: dict[str, str],
    create_category: Callable[..., dict],
) -> Callable[..., dict]:
    """Crea un producto por la API como administrador (y su categoría si no se indica)."""

    def _create(
        name: str = 'Martillo',
        price: str = '10.50',
        stock: int = 10,
        category_id: int | None = None,
    ) -> dict:
        if category_id is None:
            category_id = create_category(f'Categoría de {name}')['id']
        response = client.post(
            '/products',
            json={'name': name, 'price': price, 'stock': stock, 'category_id': category_id},
            headers=admin_headers,
        )
        assert response.status_code == 201, response.text
        return response.json()

    return _create
