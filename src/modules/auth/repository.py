from sqlalchemy import select
from sqlalchemy.orm import Session

from src.modules.auth.models import User


def get_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def add(db: Session, user: User) -> User:
    """Inserta el usuario sin confirmar; el servicio controla la transacción."""
    db.add(user)
    db.flush()
    # Trae los valores que genera la base de datos, como created_at
    db.refresh(user)
    return user
