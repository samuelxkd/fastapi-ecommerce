from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.modules.catalog.models import Product
from src.modules.orders.models import Order


def reserve_stock(db: Session, product_id: int, quantity: int) -> Decimal | None:
    """Descuenta stock con una sola sentencia atómica y devuelve el precio vigente.

    El WHERE comprueba a la vez que el producto exista, esté activo y tenga stock
    suficiente, y RETURNING entrega el precio del mismo instante. Si no se actualiza
    ninguna fila devuelve None: no hay lectura previa que pueda quedar desactualizada,
    así que dos compras simultáneas nunca descuentan más stock del disponible.
    """
    statement = (
        update(Product)
        .where(
            Product.id == product_id,
            Product.is_active.is_(True),
            Product.stock >= quantity,
        )
        .values(stock=Product.stock - quantity)
        .returning(Product.price)
    )
    return db.execute(statement).scalar_one_or_none()


def add(db: Session, order: Order) -> Order:
    """Inserta la orden con sus ítems sin confirmar; el servicio controla la transacción."""
    db.add(order)
    db.flush()
    # Trae los valores que genera la base de datos, como created_at
    db.refresh(order)
    return order


def get(db: Session, order_id: int) -> Order | None:
    return db.get(Order, order_id)


def list_for_user(db: Session, user_id: int, limit: int, offset: int) -> list[Order]:
    statement = (
        select(Order)
        .where(Order.user_id == user_id)
        .order_by(Order.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(statement))


def list_all(db: Session, limit: int, offset: int) -> list[Order]:
    statement = select(Order).order_by(Order.id).limit(limit).offset(offset)
    return list(db.scalars(statement))
