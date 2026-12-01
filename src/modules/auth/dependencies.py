from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.core.errors import ForbiddenError, UnauthorizedError
from src.core.security import decode_access_token
from src.db.session import DbSession
from src.modules.auth import repository
from src.modules.auth.models import Role, User

# auto_error=False para responder 401 (y no 403) cuando falta el header Authorization.
# Registrar el esquema también habilita el botón "Authorize" en /docs.
bearer_scheme = HTTPBearer(auto_error=False, description='JWT obtenido en POST /login')


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> User:
    """Valida `Authorization: Bearer <token>` y devuelve al usuario autenticado.

    Es una dependencia, no un middleware global: solo se aplica a las rutas protegidas,
    así /login, /register y /docs siguen siendo públicas.
    """
    if credentials is None:
        raise UnauthorizedError('No se envió el token de autenticación')

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload['sub'])
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError('El token ha expirado') from None
    except (jwt.InvalidTokenError, ValueError):
        raise UnauthorizedError('Token inválido') from None

    # El rol se lee de la base de datos en cada petición (no del token), así un cambio
    # de rol o un usuario eliminado aplica sin esperar a que el token expire
    user = repository.get_by_id(db, user_id)
    if user is None:
        raise UnauthorizedError('Token inválido')
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    """Permite continuar solo a usuarios autenticados con rol admin."""
    if user.role != Role.ADMIN:
        raise ForbiddenError('No tienes permisos para realizar esta acción')
    return user


AdminUser = Annotated[User, Depends(require_admin)]
