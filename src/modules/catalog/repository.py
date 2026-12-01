from typing import TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.session import Base
from src.modules.catalog.models import Category, Product

Entity = TypeVar('Entity', bound=Base)


def list_categories(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.id)))


def get_category(db: Session, category_id: int) -> Category | None:
    return db.get(Category, category_id)


def get_category_by_name(db: Session, name: str) -> Category | None:
    return db.scalar(select(Category).where(Category.name == name))


def list_products(db: Session) -> list[Product]:
    return list(db.scalars(select(Product).order_by(Product.id)))


def get_product(db: Session, product_id: int) -> Product | None:
    return db.get(Product, product_id)


def add(db: Session, entity: Entity) -> Entity:
    """Inserta la entidad sin confirmar; el servicio controla la transacción."""
    db.add(entity)
    db.flush()
    return entity


def delete(db: Session, entity: Base) -> None:
    """Elimina la entidad sin confirmar; el servicio controla la transacción."""
    db.delete(entity)
    db.flush()
