"""Competing last-unit requests and atomic quantity/history rollback."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier


def create_product(client, quantity=1):
    response = client.post(
        "/products",
        json={"sku": "SYNTHETIC-01", "name": "Practice notebook", "quantity": quantity},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_two_actual_requests_for_last_unit_have_one_winner(client, app, monkeypatch):
    identifier = create_product(client)
    all_ready = Barrier(2)
    original = app.state.database.connection

    @contextmanager
    def synchronized(*, write=False):
        if write:
            all_ready.wait(timeout=10)
        with original(write=write) as connection:
            yield connection

    monkeypatch.setattr(app.state.database, "connection", synchronized)

    def decrement(index):
        return client.post(
            f"/products/{identifier}/movements",
            json={"adjustment": -1, "reason": f"Synthetic requester {index}"},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(decrement, range(2)))
    assert sorted(response.status_code for response in results) == [201, 409]
    assert client.get(f"/products/{identifier}").json()["quantity"] == 0
    history = client.get(f"/products/{identifier}/movements").json()["items"]
    assert [item["adjustment"] for item in history] == [1, -1]
    assert [item["resulting_quantity"] for item in history] == [1, 0]


def test_history_insert_failure_rolls_back_updated_quantity_and_new_product(
    client, app, monkeypatch
):
    identifier = create_product(client, quantity=3)
    original = app.state.database.connection

    class FailMovementInsert:
        def __init__(self, connection):
            self.connection = connection

        def execute(self, statement, parameters=()):
            if "INSERT INTO movements" in statement:
                raise sqlite3.OperationalError("synthetic-private-driver-detail")
            return self.connection.execute(statement, parameters)

    @contextmanager
    def failing(*, write=False):
        with original(write=write) as connection:
            yield FailMovementInsert(connection) if write else connection

    monkeypatch.setattr(app.state.database, "connection", failing)
    responses = [
        client.post(
            f"/products/{identifier}/movements",
            json={"adjustment": -2, "reason": "Synthetic removal"},
        ),
        client.post(
            "/products",
            json={"sku": "SYNTHETIC-02", "name": "Failed new product", "quantity": 2},
        ),
    ]
    for response in responses:
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "database_unavailable"
        assert "synthetic-private" not in response.text
    with original() as connection:
        assert connection.execute(
            "SELECT COUNT(*),SUM(quantity) FROM products"
        ).fetchone()[:] == (1, 3)
        assert connection.execute(
            "SELECT adjustment,resulting_quantity FROM movements"
        ).fetchone()[:] == (3, 3)
        assert connection.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == 1


def test_late_transaction_failure_rolls_back_both_mutations(client, app, monkeypatch):
    identifier = create_product(client, quantity=3)
    original = app.state.database.connection

    @contextmanager
    def failing(*, write=False):
        with original(write=write) as connection:
            yield connection
            if write:
                raise sqlite3.OperationalError("synthetic-private-commit-detail")

    monkeypatch.setattr(app.state.database, "connection", failing)
    response = client.post(
        f"/products/{identifier}/movements",
        json={"adjustment": 2, "reason": "Synthetic restock"},
    )
    assert response.status_code == 503
    assert "synthetic-private" not in response.text
    with original() as connection:
        assert connection.execute("SELECT quantity FROM products").fetchone()[0] == 3
        assert connection.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == 1
