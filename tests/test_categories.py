from collections.abc import Callable

from fastapi.testclient import TestClient


def test_list_categories_is_public(
    client: TestClient, create_category: Callable[..., dict],
) -> None:
    create_category('Herramientas')
    create_category('Pinturas')

    response = client.get('/categories')

    assert response.status_code == 200
    assert [category['name'] for category in response.json()] == ['Herramientas', 'Pinturas']


def test_get_category_by_id(client: TestClient, create_category: Callable[..., dict]) -> None:
    category = create_category('Herramientas', 'Manuales y eléctricas')

    found = client.get(f"/categories/{category['id']}")
    missing = client.get('/categories/999')

    assert found.status_code == 200
    assert found.json() == category
    assert missing.status_code == 404
    assert missing.json()['detail'] == 'La categoría no existe'


def test_create_category_with_duplicated_name_returns_409(
    client: TestClient,
    admin_headers: dict[str, str],
    create_category: Callable[..., dict],
) -> None:
    create_category('Herramientas')

    response = client.post('/categories', json={'name': 'Herramientas'}, headers=admin_headers)

    assert response.status_code == 409


def test_update_category_only_changes_sent_fields(
    client: TestClient,
    admin_headers: dict[str, str],
    create_category: Callable[..., dict],
) -> None:
    category = create_category('Herramientas')

    response = client.put(
        f"/categories/{category['id']}", json={'description': 'Manuales'}, headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json() == {
        'id': category['id'], 'name': 'Herramientas', 'description': 'Manuales',
    }


def test_update_category_rejects_invalid_changes(
    client: TestClient,
    admin_headers: dict[str, str],
    create_category: Callable[..., dict],
) -> None:
    create_category('Herramientas')
    category = create_category('Pinturas')
    url = f"/categories/{category['id']}"

    null_name = client.put(url, json={'name': None}, headers=admin_headers)
    duplicated_name = client.put(url, json={'name': 'Herramientas'}, headers=admin_headers)
    missing = client.put('/categories/999', json={'description': 'x'}, headers=admin_headers)

    assert null_name.status_code == 422
    assert duplicated_name.status_code == 409
    assert missing.status_code == 404


def test_delete_category(
    client: TestClient,
    admin_headers: dict[str, str],
    create_category: Callable[..., dict],
) -> None:
    category = create_category('Herramientas')
    url = f"/categories/{category['id']}"

    deleted = client.delete(url, headers=admin_headers)

    assert deleted.status_code == 200
    assert deleted.json() == {'message': 'Categoría eliminada'}
    assert client.get(url).status_code == 404
    assert client.delete(url, headers=admin_headers).status_code == 404


def test_delete_category_with_products_returns_409(
    client: TestClient,
    admin_headers: dict[str, str],
    create_product: Callable[..., dict],
) -> None:
    product = create_product()

    response = client.delete(f"/categories/{product['category_id']}", headers=admin_headers)

    assert response.status_code == 409
