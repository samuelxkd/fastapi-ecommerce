from fastapi import APIRouter, Depends, status

from src.db.session import DbSession
from src.modules.auth.dependencies import require_admin
from src.modules.catalog import service
from src.modules.catalog.models import Category, Product
from src.modules.catalog.schemas import (
    CategoryCreate,
    CategoryRead,
    CategoryUpdate,
    ProductCreate,
    ProductRead,
    ProductUpdate,
)

# Leer es público; crear, editar y eliminar exige rol admin
admin_only = [Depends(require_admin)]

categories_router = APIRouter(prefix='/categories', tags=['Categories'])
products_router = APIRouter(prefix='/products', tags=['Products'])


@categories_router.get('', response_model=list[CategoryRead])
def list_categories(db: DbSession) -> list[Category]:
    return service.list_categories(db)


@categories_router.get('/{category_id}', response_model=CategoryRead)
def get_category(category_id: int, db: DbSession) -> Category:
    return service.get_category(db, category_id)


@categories_router.post(
    '', response_model=CategoryRead, status_code=status.HTTP_201_CREATED,
    dependencies=admin_only,
)
def create_category(payload: CategoryCreate, db: DbSession) -> Category:
    return service.create_category(db, payload)


@categories_router.put('/{category_id}', response_model=CategoryRead, dependencies=admin_only)
def update_category(category_id: int, payload: CategoryUpdate, db: DbSession) -> Category:
    return service.update_category(db, category_id, payload)


@categories_router.delete('/{category_id}', dependencies=admin_only)
def delete_category(category_id: int, db: DbSession) -> dict[str, str]:
    service.delete_category(db, category_id)
    return {'message': 'Categoría eliminada'}


@products_router.get('', response_model=list[ProductRead])
def list_products(db: DbSession) -> list[Product]:
    return service.list_products(db)


@products_router.post(
    '', response_model=ProductRead, status_code=status.HTTP_201_CREATED,
    dependencies=admin_only,
)
def create_product(payload: ProductCreate, db: DbSession) -> Product:
    return service.create_product(db, payload)


@products_router.put('/{product_id}', response_model=ProductRead, dependencies=admin_only)
def update_product(product_id: int, payload: ProductUpdate, db: DbSession) -> Product:
    return service.update_product(db, product_id, payload)


@products_router.delete('/{product_id}', dependencies=admin_only)
def delete_product(product_id: int, db: DbSession) -> dict[str, str]:
    service.delete_product(db, product_id)
    return {'message': 'Producto eliminado'}
