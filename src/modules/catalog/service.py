from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.errors import ConflictError, NotFoundError
from src.db.session import transaction
from src.modules.catalog import repository
from src.modules.catalog.models import Category, Product
from src.modules.catalog.schemas import (
    CategoryCreate,
    CategoryUpdate,
    ProductCreate,
    ProductUpdate,
)

CATEGORY_NAME_TAKEN = 'Ya existe una categoría con ese nombre'


# --- Categorías ---


def list_categories(db: Session) -> list[Category]:
    return repository.list_categories(db)


def get_category(db: Session, category_id: int) -> Category:
    category = repository.get_category(db, category_id)
    if category is None:
        raise NotFoundError('La categoría no existe')
    return category


def _ensure_name_available(db: Session, name: str, current_id: int | None = None) -> None:
    existing = repository.get_category_by_name(db, name)
    if existing is not None and existing.id != current_id:
        raise ConflictError(CATEGORY_NAME_TAKEN)


def create_category(db: Session, payload: CategoryCreate) -> Category:
    _ensure_name_available(db, payload.name)
    try:
        with transaction(db):
            return repository.add(db, Category(**payload.model_dump()))
    except IntegrityError:
        # Otra petición pudo guardar el mismo nombre entre la consulta y el insert
        raise ConflictError(CATEGORY_NAME_TAKEN) from None


def update_category(db: Session, category_id: int, payload: CategoryUpdate) -> Category:
    category = get_category(db, category_id)
    changes = payload.model_dump(exclude_unset=True)
    if 'name' in changes:
        _ensure_name_available(db, changes['name'], category.id)

    try:
        with transaction(db):
            for field, value in changes.items():
                setattr(category, field, value)
            db.flush()
    except IntegrityError:
        raise ConflictError(CATEGORY_NAME_TAKEN) from None
    return category


def delete_category(db: Session, category_id: int) -> None:
    category = get_category(db, category_id)
    try:
        with transaction(db):
            repository.delete(db, category)
    except IntegrityError:
        # La llave foránea de products impide borrar una categoría en uso
        raise ConflictError(
            'No se puede eliminar la categoría porque tiene productos asociados',
        ) from None


# --- Productos ---


def list_products(db: Session) -> list[Product]:
    return repository.list_products(db)


def get_product(db: Session, product_id: int) -> Product:
    product = repository.get_product(db, product_id)
    if product is None:
        raise NotFoundError('El producto no existe')
    return product


def create_product(db: Session, payload: ProductCreate) -> Product:
    get_category(db, payload.category_id)
    with transaction(db):
        return repository.add(db, Product(**payload.model_dump()))


def update_product(db: Session, product_id: int, payload: ProductUpdate) -> Product:
    product = get_product(db, product_id)
    changes = payload.model_dump(exclude_unset=True)
    if 'category_id' in changes:
        get_category(db, changes['category_id'])

    with transaction(db):
        for field, value in changes.items():
            setattr(product, field, value)
        db.flush()
    return product


def delete_product(db: Session, product_id: int) -> None:
    product = get_product(db, product_id)
    try:
        with transaction(db):
            repository.delete(db, product)
    except IntegrityError:
        # La llave foránea de order_items protege el historial de compras
        raise ConflictError(
            'No se puede eliminar un producto que forma parte de órdenes; '
            'desactívalo con is_active=false',
        ) from None
