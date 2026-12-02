# Verification — Project 015

Observed with Python 3.12 and the pinned project-local environment. Evidence recorded at 2026-12-02T06:56:42.078249+00:00.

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

The [actual installed HTTP transcript](demo.txt) and rendered image use synthetic data.
Tests and demonstrations use only in-process or owned loopback services. Dependency
installation and vulnerability auditing are separate network-enabled development steps.
The reproducible quality commands are in README and `.github/workflows/ci.yml`.

Coverage measures in-process execution. Installed subprocess paths are verified
separately and are not added to the percentages. Uncovered defensive/error paths
remain visible in the generated coverage report; no arbitrary target was imposed.
Starlette emits an observed deprecation warning for its HTTPX-based TestClient
compatibility; the pinned supported combination passes and the warning is not
suppressed. Dependency versions are pinned, not hash locked. Audit results describe
known advisories at execution time and do not guarantee future vulnerability absence.

Public release, matching CI and consolidated portfolio/index evidence are recorded
in [project-report.md](project-report.md). Personal documentation review, code
walkthrough and the reserved independent challenge remain pending.
