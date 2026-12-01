from fastapi import APIRouter, status

from src.db.session import DbSession
from src.modules.auth import service
from src.modules.auth.models import User
from src.modules.auth.schemas import LoginRequest, RegisterRequest, TokenRead, UserRead

router = APIRouter(tags=['Auth'])


@router.post('/register', response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> User:
    return service.register(db, payload)


@router.post('/login', response_model=TokenRead)
def login(payload: LoginRequest, db: DbSession) -> TokenRead:
    return service.login(db, payload)
