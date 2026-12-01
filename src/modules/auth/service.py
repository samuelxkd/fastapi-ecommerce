from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.errors import ConflictError, UnauthorizedError
from src.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from src.db.session import transaction
from src.modules.auth import repository
from src.modules.auth.models import Role, User
from src.modules.auth.schemas import LoginRequest, RegisterRequest, TokenRead

EMAIL_TAKEN = 'El email ya está registrado'


def register(db: Session, payload: RegisterRequest) -> User:
    """Registra un usuario con rol 'user' y contraseña cifrada con bcrypt."""
    if repository.get_by_email(db, payload.email):
        raise ConflictError(EMAIL_TAKEN)

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=Role.USER.value,
    )
    try:
        with transaction(db):
            return repository.add(db, user)
    except IntegrityError:
        # Otra petición pudo registrar el mismo email entre la consulta y el insert
        raise ConflictError(EMAIL_TAKEN) from None


def login(db: Session, payload: LoginRequest) -> TokenRead:
    """Valida las credenciales y devuelve un JWT firmado."""
    user = repository.get_by_email(db, payload.email)

    # Se verifica siempre contra un hash, aunque el usuario no exista: así el tiempo
    # de respuesta no delata qué emails están registrados
    hashed = user.hashed_password if user else DUMMY_PASSWORD_HASH
    password_ok = verify_password(payload.password, hashed)

    if user is None or not password_ok:
        raise UnauthorizedError('Email o contraseña incorrectos')

    return TokenRead(access_token=create_access_token(user.id, user.role))
