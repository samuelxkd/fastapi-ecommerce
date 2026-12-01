from decimal import Decimal

from sqlalchemy.exc import DataError
from sqlalchemy.orm import Session

from src.core.errors import AppError, BadRequestError, ForbiddenError, NotFoundError
from src.db.session import transaction
from src.modules.auth.models import Role, User
from src.modules.catalog import repository as catalog_repository
from src.modules.orders import repository
from src.modules.orders.models import Order, OrderItem
from src.modules.orders.schemas import OrderCreate


def _merge_quantities(payload: OrderCreate) -> dict[int, int]:
    """Suma las cantidades si un mismo producto viene repetido en la orden."""
    quantities: dict[int, int] = {}
    for item in payload.items:
        quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity
    return quantities


def _reservation_error(db: Session, product_id: int) -> AppError:
    """Explica por qué no se pudo reservar el stock de un producto."""
    product = catalog_repository.get_product(db, product_id)
    if product is None:
        return NotFoundError(f'El producto {product_id} no existe')
    if not product.is_active:
        return BadRequestError(f'El producto {product_id} no está disponible')
    return BadRequestError(f'Stock insuficiente para el producto {product_id}')


def create_order(db: Session, user: User, payload: OrderCreate) -> Order:
    """Crea la orden y descuenta el stock de cada producto en una sola transacción.

    Si algún producto no existe, está inactivo o no tiene stock suficiente, el bloque
    revierte todo: no se guarda la orden ni cambia el stock de ningún producto.
    """
    quantities = _merge_quantities(payload)
    try:
        with transaction(db):
            lines: list[OrderItem] = []
            total = Decimal('0.00')
            # Ordenar por id hace que todas las transacciones bloqueen las filas en el
            # mismo orden y evita deadlocks entre compras simultáneas
            for product_id in sorted(quantities):
                quantity = quantities[product_id]
                price = repository.reserve_stock(db, product_id, quantity)
                if price is None:
                    raise _reservation_error(db, product_id)
                lines.append(
                    OrderItem(product_id=product_id, quantity=quantity, unit_price=price),
                )
                total += price * quantity

            order = Order(user_id=user.id, total_amount=total, items=lines)
            return repository.add(db, order)
    except DataError:
        # El total no cabe en NUMERIC(10, 2)
        raise BadRequestError('El total de la orden excede el máximo permitido') from None


def list_orders(db: Session, user: User, limit: int, offset: int) -> list[Order]:
    """Lista las órdenes del usuario; un admin ve las de todos."""
    if user.role == Role.ADMIN:
        return repository.list_all(db, limit, offset)
    return repository.list_for_user(db, user.id, limit, offset)


def get_order(db: Session, user: User, order_id: int) -> Order:
    """Devuelve la orden si es del usuario autenticado o si este es admin."""
    order = repository.get(db, order_id)
    if order is None:
        raise NotFoundError('La orden no existe')
    if order.user_id != user.id and user.role != Role.ADMIN:
        raise ForbiddenError('No tienes permisos para ver esta orden')
    return order
