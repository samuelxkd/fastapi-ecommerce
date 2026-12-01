from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from src.core.config import settings


def hash_password(password: str) -> str:
    """Genera el hash bcrypt (con salt aleatorio) de una contraseña en texto plano."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password: str, hashed_password: str) -> bool:
    """Compara una contraseña en texto plano contra su hash bcrypt."""
    return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))


# Hash de relleno: permite gastar el mismo tiempo de bcrypt cuando el email no existe,
# para que el tiempo de respuesta del login no revele qué emails están registrados
DUMMY_PASSWORD_HASH = hash_password('contraseña-de-relleno')


def create_access_token(user_id: int, role: str) -> str:
    """Firma un JWT con el id del usuario, su rol y la fecha de expiración."""
    now = datetime.now(timezone.utc)
    payload = {
        # PyJWT exige que el claim 'sub' sea un string
        'sub': str(user_id),
        'role': role,
        'iat': now,
        'exp': now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Verifica firma y expiración del JWT y devuelve su contenido.

    Lanza `jwt.ExpiredSignatureError` si expiró y `jwt.InvalidTokenError` si la firma,
    el algoritmo o los claims obligatorios (`exp`, `sub`) no son válidos.
    """
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        options={'require': ['exp', 'sub']},
    )
