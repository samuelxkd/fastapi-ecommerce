from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.core.config import settings

# Nombres estables para constraints: pk_, fk_, uq_, ck_ e ix_
NAMING_CONVENTION = {
    'ix': 'ix_%(column_0_label)s',
    'uq': 'uq_%(table_name)s_%(column_0_N_name)s',
    'ck': 'ck_%(table_name)s_%(constraint_name)s',
    'fk': 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
    'pk': 'pk_%(table_name)s',
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


engine = create_engine(settings.database_url, pool_pre_ping=True)

# expire_on_commit=False deja usables los objetos después del commit sin otra consulta
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Entrega una sesión por petición y la cierra siempre al terminar."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


@contextmanager
def transaction(db: Session) -> Iterator[Session]:
    """Confirma la transacción al salir sin errores y la revierte ante cualquier excepción.

    Los servicios agrupan en un solo bloque `with transaction(db):` todas las escrituras
    que deben ser atómicas; los repositorios solo hacen `flush`.
    """
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
