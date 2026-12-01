from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.config import settings
from src.modules.auth.models import User
from tests.conftest import DEFAULT_PASSWORD

CATALOG_WRITE_REQUESTS = [
    ('post', '/categories', {'name': 'Herramientas'}),
    ('put', '/categories/1', {'description': 'Manuales'}),
    ('delete', '/categories/1', None),
    ('post', '/products', {'name': 'Martillo', 'price': '10.00', 'category_id': 1}),
    ('put', '/products/1', {'stock': 1}),
    ('delete', '/products/1', None),
]


def _token(user_id: int, expires_in: timedelta, secret: str = settings.jwt_secret) -> str:
    payload = {'sub': str(user_id), 'role': 'admin', 'exp': datetime.now(timezone.utc) + expires_in}
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def _promote_to_admin(db: Session, user_id: int) -> None:
    user = db.get(User, user_id)
    user.role = 'admin'
    db.commit()


@pytest.mark.parametrize(('method', 'url', 'body'), CATALOG_WRITE_REQUESTS)
def test_catalog_writes_without_token_return_401(
    client: TestClient, method: str, url: str, body: dict | None,
) -> None:
    response = client.request(method, url, json=body)

    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'


@pytest.mark.parametrize(('method', 'url', 'body'), CATALOG_WRITE_REQUESTS)
def test_catalog_writes_with_user_role_return_403(
    client: TestClient,
    user_headers: dict[str, str],
    method: str,
    url: str,
    body: dict | None,
) -> None:
    response = client.request(method, url, json=body, headers=user_headers)

    assert response.status_code == 403
    assert response.json()['detail'] == 'No tienes permisos para realizar esta acción'


def test_malformed_or_non_bearer_token_returns_401(client: TestClient) -> None:
    malformed = client.post(
        '/categories', json={'name': 'Herramientas'}, headers={'Authorization': 'Bearer abc'},
    )
    basic_scheme = client.post(
        '/categories', json={'name': 'Herramientas'}, headers={'Authorization': 'Basic abc'},
    )

    assert malformed.status_code == 401
    assert malformed.json()['detail'] == 'Token inválido'
    assert basic_scheme.status_code == 401


def test_token_signed_with_another_secret_returns_401(
    client: TestClient, db: Session, register_user: Callable[..., dict],
) -> None:
    user = register_user('admin@example.com')
    _promote_to_admin(db, user['id'])
    forged = _token(user['id'], timedelta(minutes=5), secret='another-secret-key-0123456789-abcdef')

    response = client.post(
        '/categories', json={'name': 'Herramientas'}, headers={'Authorization': f'Bearer {forged}'},
    )

    assert response.status_code == 401
    assert response.json()['detail'] == 'Token inválido'


def test_expired_token_returns_401(
    client: TestClient, db: Session, register_user: Callable[..., dict],
) -> None:
    user = register_user('admin@example.com')
    _promote_to_admin(db, user['id'])
    expired = _token(user['id'], timedelta(minutes=-1))

    response = client.post(
        '/categories',
        json={'name': 'Herramientas'},
        headers={'Authorization': f'Bearer {expired}'},
    )

    assert response.status_code == 401
    assert response.json()['detail'] == 'El token ha expirado'


def test_unsafe_algorithms_or_missing_claims_return_401(
    client: TestClient, db: Session, register_user: Callable[..., dict],
) -> None:
    user = register_user('admin@example.com')
    _promote_to_admin(db, user['id'])
    expires = datetime.now(timezone.utc) + timedelta(minutes=5)
    subject = str(user['id'])
    tokens = {
        'unsigned': jwt.encode({'sub': subject, 'exp': expires}, None, algorithm='none'),
        'other_algorithm': jwt.encode(
            {'sub': subject, 'exp': expires}, settings.jwt_secret, algorithm='HS512',
        ),
        'without_exp': jwt.encode({'sub': subject}, settings.jwt_secret, algorithm='HS256'),
        'without_sub': jwt.encode({'exp': expires}, settings.jwt_secret, algorithm='HS256'),
        'non_numeric_sub': jwt.encode(
            {'sub': 'abc', 'exp': expires}, settings.jwt_secret, algorithm='HS256',
        ),
    }

    for name, token in tokens.items():
        response = client.post(
            '/categories',
            json={'name': 'Herramientas'},
            headers={'Authorization': f'Bearer {token}'},
        )
        assert response.status_code == 401, name


def test_token_of_deleted_user_returns_401(
    client: TestClient, db: Session, auth_headers: Callable[..., dict[str, str]],
) -> None:
    headers = auth_headers('ana@example.com')
    user = db.scalar(select(User).where(User.email == 'ana@example.com'))
    db.delete(user)
    db.commit()

    assert client.get('/orders', headers=headers).status_code == 401


def test_missing_token_is_checked_before_body_validation(client: TestClient) -> None:
    assert client.post('/categories', json={}).status_code == 401


def test_role_is_read_from_database_on_each_request(
    client: TestClient, db: Session, register_user: Callable[..., dict],
) -> None:
    user = register_user('ana@example.com')
    login = client.post('/login', json={'email': 'ana@example.com', 'password': DEFAULT_PASSWORD})
    headers = {'Authorization': f"Bearer {login.json()['access_token']}"}

    before = client.post('/categories', json={'name': 'Herramientas'}, headers=headers)
    _promote_to_admin(db, user['id'])
    after = client.post('/categories', json={'name': 'Herramientas'}, headers=headers)

    assert before.status_code == 403
    assert after.status_code == 201


def test_catalog_reads_stay_public(client: TestClient) -> None:
    assert client.get('/categories').status_code == 200
    assert client.get('/products').status_code == 200
