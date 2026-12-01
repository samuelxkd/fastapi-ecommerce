from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.session import Base


class OrderStatus(StrEnum):
    PENDING = 'pending'
    PAID = 'paid'
    CANCELLED = 'cancelled'


ALLOWED_STATUSES = ', '.join(f"'{status.value}'" for status in OrderStatus)


class Order(Base):
    __tablename__ = 'orders'
    __table_args__ = (
        CheckConstraint(f'status IN ({ALLOWED_STATUSES})', name='status_valid'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    status: Mapped[str] = mapped_column(
        String(50),
        default=OrderStatus.PENDING.value,
        server_default=OrderStatus.PENDING.value,
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # selectin carga los ítems con una segunda consulta; así una orden siempre llega completa
    items: Mapped[list['OrderItem']] = relationship(
        back_populates='order',
        cascade='all, delete-orphan',
        lazy='selectin',
        order_by='OrderItem.id',
    )


class OrderItem(Base):
    __tablename__ = 'order_items'
    __table_args__ = (
        # Un producto no puede repetirse dentro de la misma orden
        UniqueConstraint('order_id', 'product_id'),
        CheckConstraint('quantity > 0', name='quantity_positive'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'))
    product_id: Mapped[int] = mapped_column(ForeignKey('products.id'), index=True)
    quantity: Mapped[int]
    # Precio del producto al momento de la compra
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    order: Mapped[Order] = relationship(back_populates='items')
