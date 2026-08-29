# game-data-qa

[![CI](https://github.com/FlorinaBrahimi/game-data-validation-qa/actions/workflows/ci.yml/badge.svg)](https://github.com/FlorinaBrahimi/game-data-validation-qa/actions/workflows/ci.yml)
![coverage](https://img.shields.io/badge/coverage-99%25-brightgreen)
![tests](https://img.shields.io/badge/tests-41%20passing-brightgreen)

A **data-validation test framework** — the kind of checks a data QA / data
test engineer runs against any system with a transaction ledger and a
materialized current-state table — applied to a synthetic gaming dataset:
player accounts, a virtual-currency transaction ledger, a seasonal
leaderboard, an item catalog, and per-player inventory.

Unlike the other repos in this portfolio, this one has **zero external
SDK dependency** (no arcpy, no HTTP API) — every check here is real,
unmocked, pure-Python logic, which is also realistic: most of a data
tester's job is exactly this kind of self-contained validation logic, not
wrapping someone else's client library.

## What this actually checks

| Layer | What it catches | Module |
|---|---|---|
| **Schema contracts** | Wrong types, missing required fields, out-of-range values, invalid enum values, malformed IDs | `contracts.py` (generic engine) + `contracts_gaming.py` (the domain schema) |
| **Referential integrity** | A transaction/leaderboard/inventory row pointing at a player or item that doesn't exist | `referential.py` |
| **Business rules** | Duplicate transaction IDs, a SPEND recorded with a positive amount (or an EARN with a negative one), a player's balance going negative when their ledger is replayed in order | `business_rules.py` |
| **Balance reconciliation** | The classic ledger-vs-account-state drift: does `sum(transactions)` actually equal the player's reported balance | `reconciliation.py` |
| **Statistical anomaly detection** | A transaction amount that's a wild outlier for its type (grouped z-score) — a data-integrity signal, not a cheat-detection system; see the module docstring for why that distinction matters | `anomaly.py` |

`workflow.run_workflow()` runs all five layers against one directory of
CSV tables and rolls the results into one `DataQAResult`.

## Fixtures are generated, not hand-typed

`tests/generate_fixtures.py` builds two fixture datasets:

- **`clean`**: transactions are generated and *replayed* to produce each
  player's final balance (not picked independently and hoped to match),
  so it's genuinely self-consistent by construction — reconciled
  balances, no negative balances, every foreign key resolves, no
  statistical outliers. `test_workflow.py` asserts this fixture passes
  the entire pipeline cleanly.
- **`dirty`**: starts from the clean dataset and plants exactly one
  instance of each defect above, so the workflow test can assert on
  specific, known finding categories rather than "something failed".

Regenerate them with `python3 tests/generate_fixtures.py` (deterministic,
seeded — CI does this itself before running tests, as an extra check that
the generator hasn't drifted from what's committed).

## Running the tests

```bash
pip install -e ".[dev]"
python3 tests/generate_fixtures.py
pytest --cov=game_data_qa --cov-report=html --cov-report=xml --junitxml=test-results.xml
open htmlcov/index.html
```

## Running a real validation pass

```python
from game_data_qa.workflow import run_workflow

result = run_workflow("path/to/data_export/")  # expects players.csv,
                                                  # transactions.csv, leaderboard.csv,
                                                  # catalog.csv, inventory.csv

print(result.succeeded)
for issue in result.overall.issues:
    print(issue.severity, issue.check, issue.message)
```

## CI & coverage

`.github/workflows/ci.yml` regenerates the fixtures and runs the full test
suite on every push/PR, on Python 3.10 and 3.12. Each run fails the build
below 90% coverage (`--cov-fail-under=90`) and uploads an HTML coverage
report, a Cobertura `coverage.xml`, and a JUnit `test-results.xml` as
workflow artifacts.
