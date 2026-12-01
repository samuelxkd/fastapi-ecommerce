"""Importa todos los modelos para que queden registrados en `Base.metadata`."""

from src.modules.auth.models import User
from src.modules.catalog.models import Category, Product
from src.modules.orders.models import Order, OrderItem

__all__ = ['Category', 'Order', 'OrderItem', 'Product', 'User']
