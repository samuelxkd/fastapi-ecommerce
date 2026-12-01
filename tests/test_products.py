from collections.abc import Callable

from fastapi.testclient import TestClient


def test_list_products_is_public(client: TestClient, create_product: Callable[..., dict]) -> None:
    assert client.get('/products').json() == []

    product = create_product()
    response = client.get('/products')

    assert response.status_code == 200
    assert response.json() == [product]


def test_create_product_is_active_by_default(
    client: TestClient,
    admin_headers: dict[str, str],
    create_category: Callable[..., dict],
) -> None:
    category = create_category()

    response = client.post(
        '/products',
        json={'name': 'Martillo', 'price': '10.50', 'stock': 5, 'category_id': category['id']},
        headers=admin_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body['is_active'] is True
    assert body['price'] == '10.50'
    assert body['description'] is None


def test_create_product_with_missing_category_returns_404(
    client: TestClient, admin_headers: dict[str, str],
) -> None:
    response = client.post(
        '/products',
        json={'name': 'Martillo', 'price': '10.50', 'category_id': 999},
        headers=admin_headers,
    )

    assert response.status_code == 404
    assert response.json()['detail'] == 'La categoría no existe'


def test_update_product_only_changes_sent_fields(
    client: TestClient,
    admin_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product(price='10.50', stock=10)

    response = client.put(
        f"/products/{product['id']}", json={'price': '12.00'}, headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json() == {**product, 'price': '12.00'}


def test_update_product_rejects_invalid_changes(
    client: TestClient,
    admin_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product()
    url = f"/products/{product['id']}"

    null_name = client.put(url, json={'name': None}, headers=admin_headers)
    missing_category = client.put(url, json={'category_id': 999}, headers=admin_headers)
    missing_product = client.put('/products/999', json={'stock': 1}, headers=admin_headers)

    assert null_name.status_code == 422
    assert missing_category.status_code == 404
    assert missing_product.status_code == 404


def test_delete_product(
    client: TestClient,
    admin_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product()
    url = f"/products/{product['id']}"

    deleted = client.delete(url, headers=admin_headers)

    assert deleted.status_code == 200
    assert deleted.json() == {'message': 'Producto eliminado'}
    assert client.get('/products').json() == []
    assert client.delete(url, headers=admin_headers).status_code == 404
