# Learning guide — Inventory Management API

Documentation review, personal walkthrough and independent practice remain
**pending**. Explain the invariants and tests yourself before treating the project
as personally completed.

## New concepts

| Concept | Example |
| --- | --- |
| Invariant | Quantity stays within its nonnegative integer range |
| Conditional update | SQL changes stock only if the resulting value is permitted |
| Atomicity | Quantity and its movement commit or roll back together |
| History | Each nonzero change records why it occurred and the resulting quantity |
| Concurrency | Two requests cannot both consume the final unit |
| Immutability | Existing movements cannot be edited through the API |
| Delivery versus transaction | An atomic adjustment can still be repeated by a client retry |

A transaction is useful because two related writes are not automatically one
operation. Updating a quantity without its history would hide a change; recording
history without updating quantity would describe a change that never happened.

## Source-reading order

1. Run the README's synthetic product and movement sequence; inspect status codes
   and history using an isolated database.
2. Read `src/inventory_api/models.py`: identify normalized SKUs, strict integer
   bounds and the name-only patch contract.
3. Read `database.py`: draw the product/movement foreign key and inspect constraints
   and indexes.
4. Read `service.py`: trace positive versus zero initial stock, then a stock
   removal through conditional update, history insertion and commit.
5. Read `app.py`: connect missing, conflict and validation outcomes to HTTP codes.
6. Read `http_support.py` and `cli.py`: explain request limits, sanitized errors,
   explicit initialization and the loopback boundary.
7. Read tests, wheel verification and demonstration scripts. Find the rollback and
   synchronized competing-decrement cases before reading verification results.

## Prediction exercises

Predict status, quantity and movement count before trying each synthetic case.

1. Create one product at quantity zero and another at quantity five. How many
   initial movements should each have?
2. Create SKUs that differ only by case or surrounding spaces. Can both exist?
3. Submit quantity as a string, boolean or float. Why should all fail validation?
4. Patch a name, then try patching quantity or SKU. Which fields are editable?
5. Add three units, remove two, and sum the history. Does it explain current stock?
6. Submit a zero adjustment. Why is this different from initial quantity zero?
7. Remove more than the available quantity. What must remain unchanged?
8. Add one unit when quantity is already at its maximum. What response is expected?
9. Let two requests remove the only remaining unit. Predict successful and failed
   operations and the final movement count.
10. Repeat a successful movement after pretending its response was lost. Why might
    stock change again despite correct transaction handling?

## Debugging exercises

Use temporary synthetic databases and restore the baseline after each exercise.

1. **Missing history:** locate the transaction around quantity update and movement
   insert. Identify what would go wrong if they committed independently.
2. **Rollback:** inspect a test that fails movement insertion after the quantity
   update. Check quantity and history through a separate connection.
3. **Overselling:** describe a read-then-write interleaving that oversells without
   a condition/transaction. Compare it with the implemented SQL.
4. **Integer bounds:** trace request validation and the database condition
   separately. Explain why both exist and how overflow is rejected.
5. **Initial stock:** verify that product creation and its positive initial movement
   use one timestamp and one transaction; zero stock must not invent a zero change.
6. **Concurrent tests:** find synchronization used to start competing requests.
   Explain why a sleep-based assumption is weaker evidence.
7. **Ordering:** find `ORDER BY id` and explain why history does not depend solely
   on wall-clock timestamps.
8. **Installed execution:** inspect the wheel verifier's external working directory
   and installed import assertion. Explain what editable tests alone could miss.

## Interview questions

- What invariant does the conditional stock update enforce?
- Why must stock and history share one transaction?
- How do a failed conditional update and an insertion exception differ?
- Why record positive initial stock but omit a zero movement?
- How do normalized unique SKUs differ from stable numeric product IDs?
- Why is quantity excluded from the patch endpoint?
- What does movement immutability mean at the API boundary?
- Why do concurrent requests not oversell the final unit?
- Why does an atomic transaction not make a retried HTTP request idempotent?
- What limitations remain in this local SQLite design?

## Reserved independent challenge — unimplemented

Add configurable low-stock thresholds and a low-stock reporting endpoint. Decide
whether the threshold is inclusive, how zero behaves and which values are valid.
Define whether thresholds are per-product and how existing products receive a
default. Document any schema upgrade without discarding existing history.

Keep reports bounded and deterministically ordered. Add focused tests for below,
equal and above threshold; zero stock; invalid configuration; filtering/pagination;
and concurrent movements that change report membership. Use synthetic data and
preserve the existing quantity/history transaction invariant.

Run the quality and installed-wheel checks and explain your change before marking
independent practice complete. The current API does not implement this challenge.

| Personal activity | Status |
| --- | --- |
| Documentation review | Pending |
| Source walkthrough | Pending |
| Independent low-stock change | Pending |

**Implemented** describes a verified engineering release. **Completed** requires
genuine verification of all personal learning activities.

Primary references: [SQLite transactions](https://www.sqlite.org/lang_transaction.html),
[foreign keys](https://www.sqlite.org/foreignkeys.html),
[Python sqlite3](https://docs.python.org/3.12/library/sqlite3.html) and
[Pydantic strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/).
