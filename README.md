# Project 015 — Inventory Management API

A local FastAPI service for synthetic products, bounded integer quantities and
stock-movement history. Each adjustment updates the quantity and records its
movement in one SQLite transaction, preventing partial history and overselling.

Quality and release evidence are recorded in [verification](docs/verification.md)
and the [project report](docs/project-report.md). Personal documentation review,
source walkthrough and independent practice remain **pending**.

## Install and run

Use Python 3.12 from the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
inventory-api --version
mkdir -p .local-data
inventory-api init-db --database "$PWD/.local-data/inventory.sqlite3"
inventory-api serve --database "$PWD/.local-data/inventory.sqlite3" --port 8015
```

Initialization exclusively creates a new owned database; existing files, including
empty files, are refused. Later starts use `serve` with the same path. Serving
never creates a missing database or adopts an unrelated one. The launcher binds
only to `127.0.0.1`, defaults to port `8015` and accepts ports `1024`–`65535`.
Stop with Ctrl-C. The module entry point is `python -m inventory_api`.

Local documentation: <http://127.0.0.1:8015/docs>.
Generated schema: <http://127.0.0.1:8015/openapi.json>.
Runtime dependencies are FastAPI, Pydantic and Uvicorn; SQLite is from Python's
standard library. The development requirements pin the dependency environment.

For a separate wheel installation:

```bash
python -m build --no-isolation
python3.12 -m venv .qa/wheel-venv
.qa/wheel-venv/bin/python -m pip install --constraint requirements-dev.txt dist/project100_inventory_management_api-1.0.0-py3-none-any.whl
.qa/wheel-venv/bin/python -m inventory_api --version
```

## Synthetic example

In another terminal, using a fresh database:

```bash
curl -i http://127.0.0.1:8015/health
curl -i -X POST http://127.0.0.1:8015/products \
  -H 'Content-Type: application/json' \
  -d '{"sku":"DEMO-001","name":"Synthetic Widget","quantity":5}'
curl -i -X PATCH http://127.0.0.1:8015/products/1 \
  -H 'Content-Type: application/json' -d '{"name":"Renamed Synthetic Widget"}'
curl -i -X POST http://127.0.0.1:8015/products/1/movements \
  -H 'Content-Type: application/json' \
  -d '{"adjustment":-2,"reason":"Synthetic dispatch"}'
curl -i http://127.0.0.1:8015/products/1
curl -i 'http://127.0.0.1:8015/products/1/movements?limit=10&offset=0'
```

Use the returned product ID for a database that already contains records. Initial
quantity five creates an initial-stock movement; the removal leaves quantity
three and adds another movement. [The demonstration transcript](docs/demo.txt)
contains actual execution, not fabricated example output.

## API contract

| Method and path | Behavior | Success |
| --- | --- | --- |
| `GET /health` | Checks database access | `200` |
| `POST /products` | Creates a product and any positive initial movement | `201` |
| `GET /products` | Lists products | `200` |
| `GET /products/{id}` | Returns a product | `200` |
| `PATCH /products/{id}` | Updates its name only | `200` |
| `POST /products/{id}/movements` | Applies an adjustment and records it atomically | `201` |
| `GET /products/{id}/movements` | Lists that product's movement history | `200` |

Creation accepts `sku`, `name` and optional `quantity` (default zero). SKUs are
printable ASCII, trimmed and uppercased, then matched against
`[A-Z0-9][A-Z0-9_-]{0,31}`. Normalized SKUs are unique and immutable. Names contain
1–200 printable characters after trimming. Products return `id`, `sku`, `name`,
`quantity` and UTC `created_at`.

Quantities are strict JSON integers from zero to `2,147,483,647`; booleans, strings
and floats are rejected. Positive initial quantity creates one movement with the
same creation instant. Zero initial quantity creates no movement because every
movement must be nonzero. Clients change stock only through the movement endpoint;
patch accepts a required non-null `name`, with no SKU or quantity update.

A movement accepts `adjustment`, a nonzero strict integer between
`-2,147,483,647` and `2,147,483,647`, and `reason`, printable trimmed text of 1–200
characters. Its response contains `id`, `product_id`, `adjustment`, `reason`,
`resulting_quantity` and UTC `created_at`. A result below zero or above the maximum
is rejected without changing quantity or history. Existing history is not edited
or deleted through the API. Unknown request fields are rejected.

Lists return `items`, `total`, `limit` and `offset`, ordered by ascending ID.
`limit` defaults to 20 and permits 1–100; `offset` defaults to zero and permits
0–10,000. `total` counts matching rows before pagination. An existing product can
have an empty movement page; a missing product returns `404`. No list filters are
implemented. Resource IDs are positive signed 64-bit SQLite identifiers.
List routes reject parameters other than `limit` and `offset`; non-list routes
accept no query parameters.

Errors use `{"error":{"code":"...","message":"..."}}`: missing products
return `404`; duplicate SKUs, insufficient stock and stock overflow return `409`;
invalid inputs return `422`. Bodies over 16 KiB return `413`, unavailable storage
returns `503` and unexpected failures return generic `500`. Public errors do not
echo submitted values, SQL or filesystem paths.

## Verify and understand the design

```bash
mkdir -p .qa
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=inventory_api --cov-branch --cov-report=term-missing --cov-report=json --cov-report=xml
python -m pip check
python -m pip_audit --disable-pip --no-deps -r requirements-dev.txt
python -m build --no-isolation
python scripts/verify_wheel.py
# Optional: capture a fresh synthetic demonstration.
python scripts/demo.py --output .qa/demo.txt
```

Actual test counts, coverage, dependency checks, installed-wheel smoke results and
published CI are recorded in verification. The
[architecture](docs/architecture.md) explains conditional updates, transaction
rollback and connection lifecycle. The [learning guide](docs/learning-guide.md)
provides source order, prediction/debugging exercises and interview questions.

This is a trusted local synthetic-data MVP with no authentication, real business
or supplier records, public backend, stock deletion, movement reversal workflow,
idempotency keys, reservations, automatic migration, backups or total-storage
quota. Retrying a successful movement can apply it again; callers must not assume
exactly-once HTTP delivery. SQLite serializes writers. File checks reduce accidental
misuse and do not eliminate hostile local filesystem races.

The independent challenge—**configurable low-stock thresholds and a low-stock
reporting endpoint**—remains unimplemented. All personal learning remains pending.
Project code is under the [MIT license](LICENSE).
