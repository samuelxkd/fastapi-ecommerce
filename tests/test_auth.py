from collections.abc import Callable

import jwt
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.core.config import settings
from src.modules.auth.models import User
from tests.conftest import DEFAULT_PASSWORD


def test_register_creates_user_with_user_role(client: TestClient, db: Session) -> None:
    response = client.post(
        '/register', json={'email': 'ana@example.com', 'password': DEFAULT_PASSWORD},
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {'id', 'email', 'role', 'created_at'}
    assert body['email'] == 'ana@example.com'
    assert body['role'] == 'user'

    stored = db.get(User, body['id'])
    assert stored is not None
    assert stored.hashed_password != DEFAULT_PASSWORD
    assert stored.hashed_password.startswith('$2')


def test_register_ignores_role_sent_by_client(client: TestClient) -> None:
    response = client.post(
        '/register',
        json={'email': 'eve@example.com', 'password': DEFAULT_PASSWORD, 'role': 'admin'},
    )

    assert response.status_code == 201
    assert response.json()['role'] == 'user'


def test_register_duplicated_email_returns_409(
    client: TestClient, register_user: Callable[..., dict],
) -> None:
    register_user('ana@example.com')

    response = client.post(
        '/register', json={'email': 'ana@example.com', 'password': DEFAULT_PASSWORD},
    )

    assert response.status_code == 409
    assert response.json()['detail'] == 'El email ya está registrado'


def test_register_rejects_invalid_email_and_short_password(client: TestClient) -> None:
    invalid_email = client.post(
        '/register', json={'email': 'not-an-email', 'password': DEFAULT_PASSWORD},
    )
    short_password = client.post(
        '/register', json={'email': 'ana@example.com', 'password': '123'},
    )

    assert invalid_email.status_code == 422
    assert short_password.status_code == 422


def test_register_enforces_bcrypt_72_byte_password_limit(client: TestClient) -> None:
    def register(email: str, password: str) -> int:
        return client.post('/register', json={'email': email, 'password': password}).status_code

    assert register('ascii72@example.com', 'a' * 72) == 201
    assert register('ascii73@example.com', 'a' * 73) == 422
    # 'ñ' ocupa 2 bytes en UTF-8: 36 caracteres son exactamente 72 bytes
    assert register('utf72@example.com', 'ñ' * 36) == 201
    assert register('utf74@example.com', 'ñ' * 37) == 422
    login = client.post('/login', json={'email': 'utf72@example.com', 'password': 'ñ' * 36})
    assert login.status_code == 200


def test_login_returns_jwt_with_expiration(
    client: TestClient, register_user: Callable[..., dict],
) -> None:
    user = register_user('ana@example.com')

    response = client.post(
        '/login', json={'email': 'ana@example.com', 'password': DEFAULT_PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body['token_type'] == 'bearer'
    payload = jwt.decode(
        body['access_token'], settings.jwt_secret, algorithms=[settings.jwt_algorithm],
    )
    assert payload['sub'] == str(user['id'])
    assert payload['role'] == 'user'
    assert 'exp' in payload


def test_login_with_wrong_credentials_returns_401(
    client: TestClient, register_user: Callable[..., dict],
) -> None:
    register_user('ana@example.com')

    wrong_password = client.post(
        '/login', json={'email': 'ana@example.com', 'password': 'other-password'},
    )
    unknown_email = client.post(
        '/login', json={'email': 'nobody@example.com', 'password': DEFAULT_PASSWORD},
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json()['detail'] == 'Email o contraseña incorrectos'


def test_email_is_case_insensitive(client: TestClient) -> None:
    first = client.post(
        '/register', json={'email': 'Ana@Example.com', 'password': DEFAULT_PASSWORD},
    )
    second = client.post(
        '/register', json={'email': 'ana@example.com', 'password': DEFAULT_PASSWORD},
    )
    login = client.post(
        '/login', json={'email': 'ANA@EXAMPLE.COM', 'password': DEFAULT_PASSWORD},
    )

    assert first.status_code == 201
    assert first.json()['email'] == 'ana@example.com'
    assert second.status_code == 409
    assert login.status_code == 200
