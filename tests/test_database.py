"""Owned relational storage, integer constraints and connection lifecycle."""

import os
import sqlite3

import pytest

from inventory_api.database import (
    APPLICATION_ID,
    SCHEMA_VERSION,
    Database,
    DatabaseError,
    initialize_database,
)

CREATED = "2026-12-02T12:00:00+00:00"


def test_owned_schema_and_connection_lifecycle(db_path):
    database = Database(db_path)
    assert db_path.stat().st_mode & 0o777 == 0o600
    for write in (False, True):
        with database.connection(write=write) as connection:
            assert (
                connection.execute("PRAGMA application_id").fetchone()[0]
                == APPLICATION_ID
            )
            assert (
                connection.execute("PRAGMA user_version").fetchone()[0]
                == SCHEMA_VERSION
            )
            assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert connection.in_transaction
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_schema WHERE type='table' "
                    "AND name NOT GLOB 'sqlite_*'"
                )
            }
            assert tables == {"products", "movements"}
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")


def test_foreign_key_and_stock_constraints_rollback_invalid_rows(db_path):
    database = Database(db_path)
    with pytest.raises(sqlite3.IntegrityError):
        with database.connection(write=True) as connection:
            connection.execute(
                "INSERT INTO movements(product_id,adjustment,reason,"
                "resulting_quantity,created_at) VALUES(?,?,?,?,?)",
                (99999, 1, "Synthetic restock", 1, CREATED),
            )
    with database.connection(write=True) as connection:
        connection.execute(
            "INSERT INTO products(sku,name,quantity,created_at) VALUES(?,?,?,?)",
            ("SYNTHETIC-01", "Practice notebook", 0, CREATED),
        )
    for invalid in (-1, 2**31, 1.5, "not-a-count"):
        with pytest.raises(sqlite3.IntegrityError):
            with database.connection(write=True) as connection:
                connection.execute("UPDATE products SET quantity=?", (invalid,))
    with database.connection() as connection:
        assert connection.execute("SELECT quantity FROM products").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM movements").fetchone()[0] == 0


def test_unrelated_databases_are_never_adopted_and_schema_markers_are_required(
    tmp_path, db_path
):
    unrelated = tmp_path / "unrelated.sqlite3"
    with sqlite3.connect(unrelated) as connection:
        connection.execute("CREATE TABLE unrelated(value TEXT)")
    unrelated.chmod(0o600)
    before = unrelated.read_bytes()
    with pytest.raises(DatabaseError):
        initialize_database(unrelated)
    with pytest.raises(DatabaseError):
        Database(unrelated)
    assert unrelated.read_bytes() == before
    with sqlite3.connect(db_path) as connection:
        connection.execute(f"PRAGMA application_id={APPLICATION_ID + 1}")
    with pytest.raises(DatabaseError):
        Database(db_path)


def test_unsafe_links_permissions_and_file_replacement_are_refused(tmp_path, db_path):
    database = Database(db_path)
    link = tmp_path / "linked.sqlite3"
    link.symlink_to(db_path)
    with pytest.raises(DatabaseError):
        Database(link)
    hard = tmp_path / "hard.sqlite3"
    os.link(db_path, hard)
    with pytest.raises(DatabaseError):
        Database(db_path)
    hard.unlink()
    db_path.chmod(0o644)
    with pytest.raises(DatabaseError):
        Database(db_path)
    db_path.chmod(0o600)
    db_path.rename(db_path.with_suffix(".preserved"))
    initialize_database(db_path)
    with pytest.raises(DatabaseError):
        with database.connection():
            pass


def test_read_scopes_are_query_only_and_unknown_schema_objects_are_refused(db_path):
    database = Database(db_path)
    with database.connection() as connection:
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("CREATE TABLE forbidden(value TEXT)")
    with sqlite3.connect(db_path) as connection:
        connection.execute("CREATE TABLE unrecognized(value TEXT)")
    with pytest.raises(DatabaseError, match="schema"):
        Database(db_path)
