"""Product metadata and atomic stock changes with permanent API history."""

import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime

from .database import Database
from .models import (
    MAX_QUANTITY,
    MovementCreate,
    Pagination,
    ProductCreate,
    ProductPatch,
)


def utcnow() -> datetime:
    return datetime.now(UTC)


class InventoryError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _product(connection: sqlite3.Connection, product_id: int) -> dict:
    row = connection.execute(
        "SELECT id, sku, name, quantity, created_at FROM products WHERE id = ?",
        (product_id,),
    ).fetchone()
    if row is None:
        raise InventoryError(404, "Product not found.")
    return dict(row)


def _insert_movement(
    connection: sqlite3.Connection,
    product_id: int,
    adjustment: int,
    reason: str,
    resulting_quantity: int,
    created_at: str,
) -> dict:
    inserted = connection.execute(
        "INSERT INTO movements "
        "(product_id, adjustment, reason, resulting_quantity, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (product_id, adjustment, reason, resulting_quantity, created_at),
    )
    return {
        "id": inserted.lastrowid,
        "product_id": product_id,
        "adjustment": adjustment,
        "reason": reason,
        "resulting_quantity": resulting_quantity,
        "created_at": created_at,
    }


class InventoryService:
    def __init__(self, database: Database, *, clock: Callable[[], datetime] = utcnow):
        self.database = database
        self.clock = clock

    def _timestamp(self) -> str:
        now = self.clock()
        if (
            not isinstance(now, datetime)
            or now.tzinfo is None
            or now.utcoffset() is None
        ):
            raise ValueError("Clock must return an aware datetime.")
        return now.astimezone(UTC).isoformat()

    def create_product(self, data: ProductCreate) -> dict:
        created_at = self._timestamp()
        with self.database.connection(write=True) as connection:
            if connection.execute(
                "SELECT 1 FROM products WHERE sku = ?", (data.sku,)
            ).fetchone():
                raise InventoryError(409, "SKU already exists.")
            inserted = connection.execute(
                "INSERT INTO products (sku, name, quantity, created_at) "
                "VALUES (?, ?, ?, ?)",
                (data.sku, data.name, data.quantity, created_at),
            )
            product_id = inserted.lastrowid
            if data.quantity > 0:
                _insert_movement(
                    connection,
                    product_id,
                    data.quantity,
                    "initial stock",
                    data.quantity,
                    created_at,
                )
            return _product(connection, product_id)

    def get_product(self, product_id: int) -> dict:
        with self.database.connection() as connection:
            return _product(connection, product_id)

    def list_products(self, query: Pagination) -> dict:
        with self.database.connection() as connection:
            total = connection.execute("SELECT count(*) FROM products").fetchone()[0]
            rows = connection.execute(
                "SELECT id, sku, name, quantity, created_at FROM products "
                "ORDER BY id LIMIT ? OFFSET ?",
                (query.limit, query.offset),
            ).fetchall()
            return {
                "items": [dict(row) for row in rows],
                "total": total,
                "limit": query.limit,
                "offset": query.offset,
            }

    def rename_product(self, product_id: int, data: ProductPatch) -> dict:
        with self.database.connection(write=True) as connection:
            updated = connection.execute(
                "UPDATE products SET name = ? WHERE id = ?", (data.name, product_id)
            )
            if updated.rowcount != 1:
                raise InventoryError(404, "Product not found.")
            return _product(connection, product_id)

    def record_movement(self, product_id: int, data: MovementCreate) -> dict:
        created_at = self._timestamp()
        with self.database.connection(write=True) as connection:
            product = _product(connection, product_id)
            # Both operands are at most 31 bits, so the sum cannot overflow SQLite.
            updated = connection.execute(
                "UPDATE products SET quantity = quantity + ? "
                "WHERE id = ? AND quantity + ? BETWEEN 0 AND ?",
                (data.adjustment, product_id, data.adjustment, MAX_QUANTITY),
            )
            if updated.rowcount != 1:
                raise InventoryError(409, "Stock adjustment exceeds allowed quantity.")
            return _insert_movement(
                connection,
                product_id,
                data.adjustment,
                data.reason,
                product["quantity"] + data.adjustment,
                created_at,
            )

    def list_movements(self, product_id: int, query: Pagination) -> dict:
        with self.database.connection() as connection:
            _product(connection, product_id)
            total = connection.execute(
                "SELECT count(*) FROM movements WHERE product_id = ?", (product_id,)
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT id, product_id, adjustment, reason, resulting_quantity, "
                "created_at FROM movements WHERE product_id = ? "
                "ORDER BY id LIMIT ? OFFSET ?",
                (product_id, query.limit, query.offset),
            ).fetchall()
            return {
                "items": [dict(row) for row in rows],
                "total": total,
                "limit": query.limit,
                "offset": query.offset,
            }
