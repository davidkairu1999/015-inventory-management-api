# Project 015 — Inventory Management API

**Local application verification: PASS. Publication and shared integration: pending verification.**
Personal documentation review, walkthrough and independent practice remain pending.

## Implemented endpoints and behavior

- GET /health, generated /openapi.json and local /docs.
- POST/GET /products, GET /products/{id} and name-only PATCH /products/{id}; unique normalized immutable SKUs and strict nonnegative integer stock.
- POST/GET /products/{id}/movements with nonzero signed adjustments, reasons, UTC timestamps and resulting quantities.
- Positive initial stock records one movement in the creation transaction; zero stock records none. Conditional updates reject insufficient stock and overflow without partial history.
- Ascending-ID pages with matching totals, limit 1–100 and offset 0–10,000; movement history is not editable through the API.

## Database, architecture and safety

Thin FastAPI routes and bounded Pydantic models call an inventory service using parameterized SQL. Products and immutable API movement history are related by foreign keys. Scoped BEGIN IMMEDIATE transactions combine conditional quantity updates with movement insertion; explicit owned-database checks and sanitized HTTP errors bound local operation.

- Keep SKUs immutable and allow name-only patches; route every stock adjustment through a movement operation.
- Use BEGIN IMMEDIATE and a conditional SQL update, then insert history before commit; enforce foreign keys on every connection.
- Represent positive initial stock with one movement and zero initial stock without a zero-valued event.
- Require exclusive owned-database initialization, bind the launcher to 127.0.0.1, cap bodies at 16 KiB and use synthetic inventory only.

## Actual quality evidence

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 61 passed |
| Statement coverage | 408/455 = 89.67% |
| Branch coverage | 68/90 = 75.56% |
| Combined coverage | 87.34% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

Tests cover positive initial history and zero-stock omission, normalized unique SKUs, strict integer bounds, underflow/overflow rejection without history changes, immutable API history, synchronized competing last-unit decrements (201 and 409), movement-insert and late-transaction rollback, pagination and restart persistence.


Actual clean installed-wheel HTTP demo verified normalized SKU creation with initial stock history, +3 and -2 adjustments, exact resulting quantities, insufficient-stock rejection (409) without quantity change, name-only editing, direct stock-edit rejection (422), duplicate SKU conflict and nonzero adjustment validation. Additional installed assertions checked stable history pagination and zero starting stock without a movement.

See [verification.md](verification.md), [actual HTTP transcript](demo.txt) and
[demonstration image](demo.png). These results use synthetic data only.

## Learning artifacts and reserved challenge

Read [architecture.md](architecture.md) and [learning-guide.md](learning-guide.md).
The guide contains source-reading order, explanations, prediction/debugging
exercises and interview questions.

Reserved change: **Add configurable low-stock thresholds and a low-stock reporting endpoint.** It is deliberately not implemented.
No personal learning completion is claimed.

## Draft résumé evidence

Built a local FastAPI inventory API with normalized product identifiers, conditional stock updates and transactional movement history that prevents overselling and preserves rollback consistency. Verified with 61 automated tests, including synchronized competing decrements and transaction rollback, plus a clean installed-wheel loopback demo; personal learning remains pending.

Review this wording against personal understanding before using it. It describes
implemented evidence, not personal mastery or production experience.

## Limitations and release status

Trusted local synthetic use only; no authentication, public backend, real inventory records, stock deletion, movement editing, idempotency keys, reservations, automatic migrations, backups or retained-data quota. Retrying a committed movement can apply it again. API history is not a tamper-evident ledger. SQLite serializes writers; file checks do not eliminate hostile filesystem races. Low-stock thresholds and reporting remain unimplemented.

Intended authorized repository: [davidkairu1999/015-inventory-management-api](https://github.com/davidkairu1999/015-inventory-management-api).
No local application blocker remains. Actual publication, matching CI, portfolio
deployment/live checks and index synchronization will be recorded after verification.
