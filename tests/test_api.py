"""Inventory contracts, arithmetic bounds, immutable history and pagination."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from inventory_api.app import create_app

MAXIMUM = 2**31 - 1


def create_product(client, *, sku="SYNTHETIC-01", quantity=0, name="Practice notebook"):
    response = client.post(
        "/products", json={"sku": sku, "name": name, "quantity": quantity}
    )
    assert response.status_code == 201
    product = response.json()
    assert set(product) == {"id", "sku", "name", "quantity", "created_at"}
    return product


def movement(client, product_id, adjustment, reason="Synthetic adjustment"):
    return client.post(
        f"/products/{product_id}/movements",
        json={"adjustment": adjustment, "reason": reason},
    )


def assert_error(response, status, code):
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


def test_health_docs_and_initial_stock_history(client, clock):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert (
        "/products/{product_id}/movements"
        in client.get("/openapi.json").json()["paths"]
    )
    empty = create_product(client, sku="ZERO-01")
    assert client.get(f"/products/{empty['id']}/movements").json() == {
        "items": [],
        "total": 0,
        "limit": 20,
        "offset": 0,
    }
    product = create_product(
        client, sku="  stock-02  ", quantity=7, name="  Practice pencil  "
    )
    assert product["sku"] == "STOCK-02"
    assert product["name"] == "Practice pencil"
    assert product["quantity"] == 7
    assert datetime.fromisoformat(product["created_at"]) == clock.value
    assert client.get(f"/products/{product['id']}").json() == product
    history = client.get(f"/products/{product['id']}/movements").json()
    assert history["total"] == 1
    initial = history["items"][0]
    assert set(initial) == {
        "id",
        "product_id",
        "adjustment",
        "reason",
        "resulting_quantity",
        "created_at",
    }
    assert initial["product_id"] == product["id"]
    assert initial["adjustment"] == initial["resulting_quantity"] == 7
    assert initial["reason"] == "initial stock"
    assert initial["created_at"] == product["created_at"]


def test_sku_is_unique_after_normalization_and_metadata_patch_keeps_identity(client):
    product = create_product(client, sku="synthetic_01", quantity=3)
    duplicate = client.post(
        "/products", json={"sku": " SYNTHETIC_01 ", "name": "Duplicate"}
    )
    assert_error(duplicate, 409, "conflict")
    history = client.get(f"/products/{product['id']}/movements").json()
    response = client.patch(
        f"/products/{product['id']}", json={"name": "  Updated name  "}
    )
    assert response.status_code == 200
    assert response.json() == product | {"name": "Updated name"}
    assert client.get(f"/products/{product['id']}/movements").json() == history
    assert client.get("/products").json()["total"] == 1


@pytest.mark.parametrize(
    "case",
    [
        "missing-sku",
        "empty-sku",
        "unicode-sku",
        "long-sku",
        "invalid-sku",
        "empty-name",
        "long-name",
        "control-name",
        "negative",
        "overflow",
        "boolean",
        "float",
        "string",
        "extra",
    ],
)
def test_invalid_product_inputs_leave_no_product_or_initial_movement(client, app, case):
    data = {"sku": "SYNTHETIC-01", "name": "Practice notebook", "quantity": 0}
    changes = {
        "empty-sku": ("sku", " "),
        "unicode-sku": ("sku", "café"),
        "long-sku": ("sku", "S" * 33),
        "invalid-sku": ("sku", "bad sku"),
        "empty-name": ("name", " "),
        "long-name": ("name", "n" * 201),
        "control-name": ("name", "name\nother"),
        "negative": ("quantity", -1),
        "overflow": ("quantity", MAXIMUM + 1),
        "boolean": ("quantity", True),
        "float": ("quantity", 1.5),
        "string": ("quantity", "1"),
        "extra": ("low_stock_threshold", 10),
    }
    if case == "missing-sku":
        del data["sku"]
    else:
        key, value = changes[case]
        data[key] = value
    assert_error(client.post("/products", json=data), 422, "invalid_request")
    with app.state.database.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == 0


@pytest.mark.parametrize(
    "data", [{}, {"name": None}, {"name": " "}, {"quantity": 9}, {"sku": "NEW-SKU"}]
)
def test_patch_cannot_change_stock_or_sku_or_accept_empty_name(client, data):
    product = create_product(client, quantity=2)
    assert_error(
        client.patch(f"/products/{product['id']}", json=data), 422, "invalid_request"
    )
    assert client.get(f"/products/{product['id']}").json() == product
    assert client.get(f"/products/{product['id']}/movements").json()["total"] == 1


def test_additions_and_removals_have_immutable_ordered_utc_history(client, clock):
    product = create_product(client, quantity=2)
    clock.value = datetime(2026, 12, 2, 16, tzinfo=timezone(timedelta(hours=3)))
    added = movement(client, product["id"], 5, "  Synthetic restock  ")
    assert added.status_code == 201
    assert added.json()["resulting_quantity"] == 7
    assert added.json()["reason"] == "Synthetic restock"
    created = datetime.fromisoformat(added.json()["created_at"])
    assert created == datetime(2026, 12, 2, 13, tzinfo=UTC)
    assert created.utcoffset() == timedelta(0)
    clock.value += timedelta(minutes=10)
    removed = movement(client, product["id"], -3, "Synthetic checkout")
    assert removed.status_code == 201
    assert removed.json()["resulting_quantity"] == 4
    history = client.get(f"/products/{product['id']}/movements").json()["items"]
    assert [item["adjustment"] for item in history] == [2, 5, -3]
    assert [item["resulting_quantity"] for item in history] == [2, 7, 4]
    assert history[1] == added.json() and history[2] == removed.json()
    assert client.get(f"/products/{product['id']}").json()["quantity"] == 4
    for method in (client.patch, client.delete):
        assert_error(
            method(f"/products/{product['id']}/movements"), 405, "method_not_allowed"
        )
    assert client.get(f"/products/{product['id']}/movements").json()["items"] == history


def test_quantity_bounds_refuse_underflow_and_overflow_without_history(client):
    product = create_product(client)
    identifier = product["id"]
    assert_error(movement(client, identifier, -1), 409, "conflict")
    assert client.get(f"/products/{identifier}/movements").json()["total"] == 0
    assert movement(client, identifier, MAXIMUM).status_code == 201
    before = client.get(f"/products/{identifier}/movements").json()
    assert_error(movement(client, identifier, 1), 409, "conflict")
    assert client.get(f"/products/{identifier}").json()["quantity"] == MAXIMUM
    assert client.get(f"/products/{identifier}/movements").json() == before
    result = movement(client, identifier, -MAXIMUM)
    assert result.status_code == 201 and result.json()["resulting_quantity"] == 0


@pytest.mark.parametrize(
    "case",
    [
        "zero",
        "overflow",
        "underflow",
        "boolean",
        "float",
        "string",
        "empty-reason",
        "long-reason",
        "control-reason",
        "extra",
    ],
)
def test_invalid_movement_inputs_do_not_change_stock(client, case):
    product = create_product(client, quantity=2)
    data = {"adjustment": 1, "reason": "Synthetic restock"}
    changes = {
        "zero": ("adjustment", 0),
        "overflow": ("adjustment", MAXIMUM + 1),
        "underflow": ("adjustment", -MAXIMUM - 1),
        "boolean": ("adjustment", True),
        "float": ("adjustment", 1.5),
        "string": ("adjustment", "1"),
        "empty-reason": ("reason", " "),
        "long-reason": ("reason", "r" * 201),
        "control-reason": ("reason", "first\nsecond"),
        "extra": ("quantity", 20),
    }
    key, value = changes[case]
    data[key] = value
    assert_error(
        client.post(f"/products/{product['id']}/movements", json=data),
        422,
        "invalid_request",
    )
    assert client.get(f"/products/{product['id']}").json() == product
    assert client.get(f"/products/{product['id']}/movements").json()["total"] == 1


def test_lists_are_stable_bounded_and_product_history_is_isolated(client):
    products = [
        create_product(client, sku=f"SYNTHETIC-{index}", quantity=index)
        for index in range(3)
    ]
    for adjustment in (1, 2, -1):
        assert movement(client, products[0]["id"], adjustment).status_code == 201
    response = client.get("/products", params={"limit": 1, "offset": 1})
    assert response.json() == {
        "items": [products[1]],
        "total": 3,
        "limit": 1,
        "offset": 1,
    }
    first = client.get(f"/products/{products[0]['id']}/movements").json()
    assert [item["adjustment"] for item in first["items"]] == [1, 2, -1]
    page = client.get(
        f"/products/{products[0]['id']}/movements", params={"limit": 1, "offset": 1}
    )
    assert page.json() == {
        "items": [first["items"][1]],
        "total": 3,
        "limit": 1,
        "offset": 1,
    }
    assert client.get("/products", params={"offset": 3}).json()["items"] == []
    assert client.get(f"/products/{products[1]['id']}/movements").json()["total"] == 1
    for endpoint in ("/products", f"/products/{products[0]['id']}/movements"):
        for params in (
            {"limit": 0},
            {"limit": 101},
            {"offset": -1},
            {"offset": 10001},
            {"unexpected": "value"},
        ):
            assert_error(client.get(endpoint, params=params), 422, "invalid_request")


def test_missing_products_and_invalid_ids_have_safe_errors(client):
    for endpoint in ("/products/99999", "/products/99999/movements"):
        assert_error(client.get(endpoint), 404, "not_found")
    assert_error(
        client.patch("/products/99999", json={"name": "Missing"}), 404, "not_found"
    )
    assert_error(movement(client, 99999, 1), 404, "not_found")
    assert_error(client.get("/products/0"), 422, "invalid_request")


def test_inventory_and_history_persist_across_application_recreation(
    client, db_path, clock
):
    product = create_product(client, quantity=5)
    assert movement(client, product["id"], -2).status_code == 201
    expected = client.get(f"/products/{product['id']}").json()
    history = client.get(f"/products/{product['id']}/movements").json()
    with TestClient(create_app(db_path, clock=clock)) as reopened:
        assert reopened.get(f"/products/{product['id']}").json() == expected
        assert reopened.get(f"/products/{product['id']}/movements").json() == history
