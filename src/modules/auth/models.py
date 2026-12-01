from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.session import Base


class Role(StrEnum):
    USER = 'user'
    ADMIN = 'admin'


ALLOWED_ROLES = ', '.join(f"'{role.value}'" for role in Role)


class User(Base):
    __tablename__ = 'users'
    __table_args__ = (
        # Solo se permiten los roles definidos en `Role`
        CheckConstraint(f'role IN ({ALLOWED_ROLES})', name='role_valid'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(
        String(50), default=Role.USER.value, server_default=Role.USER.value,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
