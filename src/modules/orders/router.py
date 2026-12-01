from typing import Annotated

from fastapi import APIRouter, Query, status

from src.db.session import DbSession
from src.modules.auth.dependencies import CurrentUser
from src.modules.orders import service
from src.modules.orders.models import Order
from src.modules.orders.schemas import OrderCreate, OrderRead

router = APIRouter(prefix='/orders', tags=['Orders'])


@router.post('', response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate, user: CurrentUser, db: DbSession) -> Order:
    return service.create_order(db, user, payload)


@router.get('', response_model=list[OrderRead])
def list_orders(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Order]:
    return service.list_orders(db, user, limit, offset)


@router.get('/{order_id}', response_model=OrderRead)
def get_order(order_id: int, user: CurrentUser, db: DbSession) -> Order:
    return service.get_order(db, user, order_id)
