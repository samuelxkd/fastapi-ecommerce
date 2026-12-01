from collections.abc import Callable
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.modules.orders.models import Order
from src.modules.catalog.models import Product
from src.modules.auth.models import User


def _stock(db: Session, product_id: int) -> int:
    db.expire_all()
    return db.get(Product, product_id).stock


def _order_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Order))


def _order(client: TestClient, headers: dict[str, str], *items: tuple[int, int]):
    return client.post(
        '/orders',
        json={'items': [{'product_id': pid, 'quantity': qty} for pid, qty in items]},
        headers=headers,
    )


def test_create_order_saves_prices_total_and_discounts_stock(
    client: TestClient,
    db: Session,
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    hammer = create_product('Martillo', price='10.50', stock=10)
    saw = create_product('Serrucho', price='25.00', stock=3)

    response = _order(client, user_headers, (hammer['id'], 2), (saw['id'], 3))

    assert response.status_code == 201
    body = response.json()
    user_id = db.scalar(select(User.id).where(User.email == 'user@example.com'))
    assert body['user_id'] == user_id
    assert body['status'] == 'pending'
    assert body['total_amount'] == '96.00'
    assert body['created_at']
    items = sorted(body['items'], key=lambda item: item['product_id'])
    assert [(i['product_id'], i['quantity'], i['unit_price']) for i in items] == [
        (hammer['id'], 2, '10.50'),
        (saw['id'], 3, '25.00'),
    ]
    assert _stock(db, hammer['id']) == 8
    assert _stock(db, saw['id']) == 0


def test_order_total_uses_exact_decimal_math_and_ignores_payload_user_id(
    client: TestClient,
    db: Session,
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    screw = create_product('Tornillo', price='0.10', stock=10)
    brush = create_product('Brocha', price='19.99', stock=5)

    response = client.post(
        '/orders',
        json={
            'user_id': 999,
            'items': [
                {'product_id': screw['id'], 'quantity': 3},
                {'product_id': brush['id'], 'quantity': 2},
            ],
        },
        headers=user_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body['total_amount'] == '40.28'
    assert db.get(Order, body['id']).total_amount == Decimal('40.28')
    assert body['user_id'] == db.scalar(select(User.id).where(User.email == 'user@example.com'))


def test_persistence_error_rolls_back_stock(
    client: TestClient,
    db: Session,
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    product = create_product(stock=5)

    def failing_create(*args, **kwargs):
        raise RuntimeError('Fallo simulado al guardar la orden')

    # El stock ya se descontó (flush) cuando falla el guardado de la orden
    monkeypatch.setattr('src.modules.orders.repository.add', failing_create)
    with pytest.raises(RuntimeError):
        _order(client, user_headers, (product['id'], 2))

    assert _stock(db, product['id']) == 5
    assert _order_count(db) == 0


def test_order_keeps_unit_price_when_product_price_changes(
    client: TestClient,
    admin_headers: dict[str, str],
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    hammer = create_product(price='10.50')
    order = _order(client, user_headers, (hammer['id'], 1)).json()

    client.put(f"/products/{hammer['id']}", json={'price': '99.99'}, headers=admin_headers)
    detail = client.get(f"/orders/{order['id']}", headers=user_headers).json()

    assert detail['items'][0]['unit_price'] == '10.50'
    assert detail['total_amount'] == '10.50'


def test_order_routes_require_authentication(client: TestClient) -> None:
    create = client.post('/orders', json={'items': [{'product_id': 1, 'quantity': 1}]})

    assert create.status_code == 401
    assert client.get('/orders').status_code == 401
    assert client.get('/orders/1').status_code == 401


def test_create_order_validates_items(
    client: TestClient,
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product()

    empty = client.post('/orders', json={'items': []}, headers=user_headers)
    zero_quantity = _order(client, user_headers, (product['id'], 0))

    assert empty.status_code == 422
    assert zero_quantity.status_code == 422


def test_repeated_product_is_merged_into_one_item(
    client: TestClient,
    db: Session,
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product(price='10.00', stock=10)

    response = _order(client, user_headers, (product['id'], 1), (product['id'], 2))

    assert response.status_code == 201
    body = response.json()
    assert [(i['product_id'], i['quantity']) for i in body['items']] == [(product['id'], 3)]
    assert body['total_amount'] == '30.00'
    assert _stock(db, product['id']) == 7


def test_repeated_product_beyond_stock_is_rejected_after_merging(
    client: TestClient,
    db: Session,
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product(stock=2)

    response = _order(client, user_headers, (product['id'], 1), (product['id'], 2))

    assert response.status_code == 400
    assert _stock(db, product['id']) == 2
    assert _order_count(db) == 0


def test_failed_order_does_not_save_order_or_change_stock(
    client: TestClient,
    db: Session,
    admin_headers: dict[str, str],
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    hammer = create_product('Martillo', stock=10)
    saw = create_product('Serrucho', stock=1)
    drill = create_product('Taladro', stock=5)
    client.put(f"/products/{drill['id']}", json={'is_active': False}, headers=admin_headers)

    insufficient = _order(client, user_headers, (hammer['id'], 2), (saw['id'], 2))
    missing = _order(client, user_headers, (hammer['id'], 1), (999, 1))
    inactive = _order(client, user_headers, (hammer['id'], 1), (drill['id'], 1))

    assert insufficient.status_code == 400
    assert 'Stock insuficiente' in insufficient.json()['detail']
    assert missing.status_code == 404
    assert inactive.status_code == 400
    assert _stock(db, hammer['id']) == 10
    assert _stock(db, saw['id']) == 1
    assert _stock(db, drill['id']) == 5
    assert _order_count(db) == 0


def test_list_orders_shows_own_orders_or_all_for_admin(
    client: TestClient,
    auth_headers: Callable[..., dict[str, str]],
    admin_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product(stock=10)
    ana = auth_headers('ana@example.com')
    bob = auth_headers('bob@example.com')
    ana_order = _order(client, ana, (product['id'], 1)).json()
    bob_order = _order(client, bob, (product['id'], 1)).json()

    ana_list = client.get('/orders', headers=ana)
    admin_list = client.get('/orders', headers=admin_headers)

    assert ana_list.status_code == 200
    assert [order['id'] for order in ana_list.json()] == [ana_order['id']]
    assert [order['id'] for order in admin_list.json()] == [ana_order['id'], bob_order['id']]


def test_order_detail_is_visible_to_owner_and_admin_only(
    client: TestClient,
    auth_headers: Callable[..., dict[str, str]],
    admin_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product(stock=10)
    ana = auth_headers('ana@example.com')
    bob = auth_headers('bob@example.com')
    order = _order(client, ana, (product['id'], 2)).json()
    url = f"/orders/{order['id']}"

    owner = client.get(url, headers=ana)
    other_user = client.get(url, headers=bob)
    admin = client.get(url, headers=admin_headers)
    missing = client.get('/orders/999', headers=ana)

    assert owner.status_code == 200
    assert owner.json() == order
    assert other_user.status_code == 403
    assert admin.status_code == 200
    assert missing.status_code == 404


def test_product_in_an_order_cannot_be_deleted(
    client: TestClient,
    admin_headers: dict[str, str],
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product()
    _order(client, user_headers, (product['id'], 1))

    response = client.delete(f"/products/{product['id']}", headers=admin_headers)

    assert response.status_code == 409


def test_list_orders_is_paginated(
    client: TestClient,
    user_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product(stock=10)
    ids = [_order(client, user_headers, (product['id'], 1)).json()['id'] for _ in range(3)]

    first_page = client.get('/orders?limit=2', headers=user_headers).json()
    second_page = client.get('/orders?limit=2&offset=2', headers=user_headers).json()
    invalid = client.get('/orders?limit=0', headers=user_headers)

    assert [order['id'] for order in first_page] == ids[:2]
    assert [order['id'] for order in second_page] == ids[2:]
    assert invalid.status_code == 422
