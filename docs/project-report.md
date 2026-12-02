# Project 015/100 — Inventory Management API

**Result: PASS. Curriculum status: Implemented. Personal learning: pending.**

This report records verified application publication and the consolidated 011–020 portfolio/index integration. It does not claim personal mastery or completion. Local verification: 2026-12-02T06:56:42.078249+00:00. Live portfolio verification: 2026-12-02T08:04:35.912Z.

## Repository and verified application release

- Public repository: [015-inventory-management-api](https://github.com/davidkairu1999/015-inventory-management-api). Owner: `davidkairu1999`; default branch: `main`.
- Application release SHA: `ddc8aaff4603d8cae1f1a9f899d43978f158b0a0`.
- Matching successful application CI: [run 46828686502](https://github.com/davidkairu1999/015-inventory-management-api/actions/runs/46828686502).
- Published file hashes matched the local release tree; the release working tree was clean and synchronized.

This report is an evidence-only follow-up to that tested application release. The consolidated batch handoff records the final report commit and its matching CI after publication.

## Implemented endpoints and features

- GET /health, generated /openapi.json and local /docs.
- POST/GET /products, GET /products/{id} and name-only PATCH /products/{id}; unique normalized immutable SKUs and strict nonnegative integer stock.
- POST/GET /products/{id}/movements with nonzero signed adjustments, reasons, UTC timestamps and resulting quantities.
- Positive initial stock records one movement in the creation transaction; zero stock records none. Conditional updates reject insufficient stock and overflow without partial history.
- Ascending-ID pages with matching totals, limit 1–100 and offset 0–10,000; movement history is not editable through the API.

## Architecture, data design and safety

Thin FastAPI routes and bounded Pydantic models call an inventory service using parameterized SQL. Products and immutable API movement history are related by foreign keys. Scoped BEGIN IMMEDIATE transactions combine conditional quantity updates with movement insertion; explicit owned-database checks and sanitized HTTP errors bound local operation.

- Keep SKUs immutable and allow name-only patches; route every stock adjustment through a movement operation.
- Use BEGIN IMMEDIATE and a conditional SQL update, then insert history before commit; enforce foreign keys on every connection.
- Represent positive initial stock with one movement and zero initial stock without a zero-valued event.
- Require exclusive owned-database initialization, bind the launcher to 127.0.0.1, cap bodies at 16 KiB and use synthetic inventory only.

## Engineering challenges

- Committing stock quantity and its explanatory movement together, including rollback when history insertion fails.
- Preventing two competing decrements from overselling the final available unit.
- Representing initial stock consistently while requiring every movement to be nonzero and preserving bounded integer arithmetic.

## Actual verification

| Check | Actual result |
|---|---|
| Python / packaging | Python 3.12; independent src package; console and module entry points |
| Automated tests | 61 passed |
| Statement coverage | 408/455 = 89.67% |
| Branch coverage | 68/90 = 75.56% |
| Combined coverage | 87.34% |
| Ruff lint and formatting | Passed |
| Dependency consistency | Passed |
| Pinned dependency audit | Zero known findings across 53 dependencies at execution time |
| Source distribution and wheel | Built successfully |
| Clean installed wheel outside checkout | Passed; isolated import and both entry points |
| Installed loopback HTTP demonstration | Passed, including expected negative outcomes |

Tests cover positive initial history and zero-stock omission, normalized unique SKUs, strict integer bounds, underflow/overflow rejection without history changes, immutable API history, synchronized competing last-unit decrements (201 and 409), movement-insert and late-transaction rollback, pagination and restart persistence.


Actual clean installed-wheel HTTP demo verified normalized SKU creation with initial stock history, +3 and -2 adjustments, exact resulting quantities, insufficient-stock rejection (409) without quantity change, name-only editing, direct stock-edit rejection (422), duplicate SKU conflict and nonzero adjustment validation. Additional installed assertions checked stable history pagination and zero starting stock without a movement.

The [actual HTTP transcript](demo.txt) and [rendered demonstration](demo.png) use synthetic fixtures. Tests use only in-process or owned loopback services. Coverage measures in-process paths; installed subprocess checks are recorded separately. Dependency auditing is time-specific and does not guarantee future vulnerability absence. See [verification.md](verification.md) for reproducible evidence and observed dependency warnings.

## Shared publication evidence

- Portfolio commit: `d1c5e692689a43611433dc12d4ea55333dbfb836`.
- Successful validation/deployment: [run 46837738101](https://github.com/davidkairu1999/davidkairu1999.github.io/actions/runs/46837738101).
- Local checks: npm ci, lint, TypeScript, 73 unit/component tests, production build and 20 browser/accessibility tests passed.
- [Live portfolio](https://davidkairu1999.github.io/#project100): all ten new records rendered Implemented with their verified source links and matching demonstration-image hashes. No browser errors or external browser requests were observed.
- Master index commit: `7d666495f7c0a36f7cf656879f1cf01423058bc4`. [Published index](https://github.com/davidkairu1999/project100-index): remote README bytes matched the local file.
- Curriculum totals: **20 Implemented / 100; 0 Completed / 100**. Project 000 is excluded.
- Original 100 IDs, titles, levels and ordering were preserved, along with earlier progress records and learning flags. Projects 001–010, ancestor/profile repositories, global Git/authentication configuration and unrelated projects were not modified by this batch.

## Learning artifacts and reserved independent practice

Read [architecture.md](architecture.md), [learning-guide.md](learning-guide.md), [verification.md](verification.md) and [demo.txt](demo.txt). The guide contains concepts, source-reading order, prediction/debugging exercises and interview questions.

Reserved challenge: **Add configurable low-stock thresholds and a low-stock reporting endpoint.** This feature is deliberately unimplemented.

Documentation review, personal code walkthrough and independently implemented change remain **pending**; corresponding portfolio flags remain false.

## Draft résumé evidence

Built a local FastAPI inventory API with normalized product identifiers, conditional stock updates and transactional movement history that prevents overselling and preserves rollback consistency. Verified with 61 automated tests, including synchronized competing decrements and transaction rollback, plus a clean installed-wheel loopback demo; personal learning remains pending.

Review this draft against personal understanding before using it. It records implemented evidence, not independent mastery or production experience.

## Limitations and blockers

Trusted local synthetic use only; no authentication, public backend, real inventory records, stock deletion, movement editing, idempotency keys, reservations, automatic migrations, backups or retained-data quota. Retrying a committed movement can apply it again. API history is not a tamper-evident ledger. SQLite serializes writers; file checks do not eliminate hostile filesystem races. Low-stock thresholds and reporting remain unimplemented.

No application, publication or shared-integration blocker remains. Personal learning and the reserved challenge remain pending. Project 021 was not started.
