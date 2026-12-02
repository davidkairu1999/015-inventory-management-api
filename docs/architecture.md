# Architecture — Inventory Management API

## Layers and invariants

The main invariant is `0 <= quantity <= 2,147,483,647`. Every committed stock
change must have a corresponding nonzero movement recording the resulting
quantity. Product names may change; SKUs and historical movements remain stable
through the API.

```mermaid
flowchart LR
    Client[Local HTTP client] --> HTTP[FastAPI and bounded Pydantic models]
    HTTP --> Service[Inventory rules]
    Service --> Transaction[Scoped SQLite transaction]
    Transaction --> Product[(Product quantity)]
    Transaction --> History[(Movement history)]
```

`app.py` adapts HTTP, `models.py` defines validation and response shapes,
`service.py` implements inventory operations and parameterized SQL, and
`database.py` owns schema/file verification and connection/transaction cleanup.
`http_support.py` caps bodies and sanitizes errors; `cli.py` supplies explicit
database configuration and a loopback-only launcher. The application factory
accepts an initialized database and an injectable aware clock.

## Data model and initial stock

| Entity | Stored fields and purpose |
| --- | --- |
| Product | Stable ID, unique normalized SKU, name, quantity, UTC creation time |
| Movement | Stable ID, product foreign key, signed nonzero adjustment, reason, resulting quantity and UTC creation time |

SKU normalization is ASCII validation, trimming and uppercasing, followed by
`[A-Z0-9][A-Z0-9_-]{0,31}`. Name/reason text is printable, trimmed and bounded to
200 characters. Integer request fields reject strings, booleans and floats.
Database constraints reinforce numeric and relationship invariants below HTTP
validation. Foreign keys are enabled on every connection.
The `movements_product(product_id, id)` index supports each product's ordered
history lookup.

Creating a product with positive initial stock inserts the product and one
`initial stock` movement in the same transaction, using one timestamp. Creating
zero stock inserts only the product. This keeps every movement nonzero and lets
the sum of its adjustments explain the current quantity for an unchanged valid
history. Names are not stock movements and can be patched separately.

The API exposes no movement update/delete or quantity patch. History is an
append-only application record, not a cryptographically tamper-evident ledger or
a claim that a database administrator cannot alter files.

## Atomic stock adjustment

The service uses `BEGIN IMMEDIATE`, verifies the product and performs a conditional
update that succeeds only when the adjusted quantity remains within bounds. It
then records the movement and resulting quantity before committing.

```text
begin writer transaction
    verify product
    conditionally update bounded quantity
    insert movement with the resulting quantity
commit both changes
```

If stock is insufficient or the upper bound would be exceeded, the transaction
leaves both product and history unchanged and returns `409`. If movement insertion
fails after the update, rollback restores the quantity as well. The arithmetic
uses integers throughout; there is no floating-point stock rounding.
Both operands are bounded to 31-bit magnitudes, so their sum fits within SQLite's
signed 64-bit arithmetic before the narrower business quantity bound is checked.

Two requests for the last unit cannot both succeed. SQLite serializes the write
transactions, and the conditional update evaluates current stored state. One
request consumes the unit; the next fails its quantity condition. This combines
transaction isolation with a database-side invariant check rather than relying
on an earlier HTTP-level read. See [SQLite transactions](https://www.sqlite.org/lang_transaction.html).

This is not request deduplication. If a client loses a successful response and
repeats the movement, the second request is a new adjustment if stock permits it.
The project does not implement idempotency keys or exactly-once delivery.

## Reads, timestamps and lifecycle

Lists use ascending IDs and bounded limit/offset pagination. Count and page
queries share a read transaction, giving a consistent view within one response.
Different requests can observe later writes. Product movement lookup first
distinguishes a missing product from a valid product with no movements.

The injected clock supplies aware datetimes normalized to UTC. Clients cannot
submit creation timestamps. Fake clocks make timestamp assertions deterministic
without sleeps. History ordering uses IDs, not an assumption that a wall clock
can never move backward.

Connections are opened, used and closed within individual synchronous operations.
Reads use `BEGIN` with `query_only`; writes use `BEGIN IMMEDIATE`. Each connection
enables foreign keys and a 5,000 ms busy timeout. Failures roll back before closure.
Python's connection context manager alone does not close the connection, as the
[sqlite3 documentation](https://docs.python.org/3.12/library/sqlite3.html) explains.

## Database and HTTP boundaries

Initialization exclusively creates a new `0600` file and refuses existing targets
or reserved SQLite companion paths. Opening validates Project 015 application ID
`0x5031300F`, schema version `1` and exact schema objects through a read-only
connection. Normal operations recheck file safety and device/inode identity, then
open read/write without implicit creation.

Paths reject `..` and symlink parents. Database/companion files must be regular and
singly linked, and on POSIX current-user-owned with owner-only permissions. These
checks prevent accidental access to unrelated files; the trusted operator must
control the containing directory. Hostile concurrent file replacement is outside
the guarantee.

Bodies are capped at 16 KiB before model validation, including streamed bodies.
Public errors use a consistent JSON envelope and omit request values, SQL and
filesystem details. The launcher binds to `127.0.0.1` and disables access logs.
No real inventory, supplier or school data belongs in these demonstrations.

The service has no authentication, stock reservations, public deployment,
retained-history quota, migration framework or backup facility. SQLite remains a
single-writer database. Configurable low-stock thresholds and a reporting endpoint
are intentionally absent as the reserved learner challenge.
