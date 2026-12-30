# Verification record

Local environment used Windows, CPython 3.13.17 and uv 0.14.0. The API and six upstream tests are unchanged from commit 3bb629f. The Windows environment blocked the pytest console launcher, so the runs used the virtual environment's Python module entry point.

## Final local regression

The following runs used the same virtual environment at implementation revision `f785e60`. Each command exited 0. The four layers are included in the combined count.

| Command | Observed result |
| --- | --- |
| `python -m pytest -q tests/test_store_api.py --tb=short` | 6 passed in 0.29 s |
| `python -m pytest -q tests/unit --tb=short` | 39 passed in 2.72 s |
| `python -m pytest -q tests/integration --tb=short` | 19 passed in 3.25 s |
| `python -m pytest -q tests/e2e --tb=short` | 8 passed in 17.51 s |
| `python -m pytest -q tests --tb=short` | 72 passed in 23.11 s |
| `ruff check .` and `ruff format --check .` | Lint passed and 34 files formatted |
| `uv pip check` and `uv audit --frozen` | 31 compatible packages. OSV reported no known vulnerabilities at review time. |

Mustel MCP was unavailable. No external penetration tests were performed.

The final suite comprises 6 starter, 39 unit, 19 integration and 8 subprocess tests. Run `uv sync --extra dev`, then `uv run python -m pytest -q`. Add a directory such as `tests/e2e` to isolate a layer. Unit cases use store fixtures for validated input. Integration uses a reset FastAPI TestClient. End-to-end cases create a loopback server, drive stdin, inspect JSON and independently query the resulting state.

## Development record

Tests preceded implementation in feature groups. Initial missing-module failures establish that the interface was absent. They do not demonstrate a separate behavioral failure for every individual feature. CLI formatting and trace finalization were primarily covered through subprocess tests.

| Group and representative checks | Observed first run | Passing rerun |
| --- | --- | --- |
| Client, test_budget, test_deadline, test_collections, test_types, test_rate_limit | 3 failures and 4 setup errors | 7 passed |
| Analysis, test_unequal, test_signed, test_incomplete, test_totals, test_price, test_hidden, test_risk, test_pending | 8 failures and 5 setup errors | 20 cumulative |
| Validation and consent, test_price_policy, test_supplier, test_model, test_duplicate, test_approval | 13 failures and 10 setup errors | 43 cumulative |
| Execution, test_price_retry, test_delay, test_single_order, test_stale, test_ambiguous | 7 setup errors | 50 cumulative |
| CLI, test_no_writes, test_price, test_visibility, test_mixed | 7 failed | 7 passed |

The SDK tests use a simulated completion, timeout and invalid response. No live-provider smoke test was run because a key was unavailable. The CLI tests use explicit simulation or a missing key. They do not measure live model quality.

## Observed issues and corrections

| Reproduction | Observed impact | Correction and check |
| --- | --- | --- |
| test_priority_required omitted priority | A default silently assigned high priority | Require priority. Provider, policy and action selection passed 30 checks together. |
| test_retry_visible exercised the default silent drop | The manager could only find the retry in JSON | Print the mismatch before retry. Targeted test passed. |
| test_changed_during_rate_limit changed the price to $145 during backoff | An old approval overwrote a newer price | Refresh before resubmission. The regression now preserves $145 and reports skipped. |

## Defensive review

The following observations apply to the local demo. No implementation changes were made in this review.

| Severity and status | Source and evidence | Impact and suggested follow-up |
| --- | --- | --- |
| Low, reproduced with synthetic data | `agent/schemas.py:30–33`, `agent/analysis.py:60–64`. Add a second price event for SKU-001 dated 2026-11-21T12:30:00 without an offset alongside the original UTC event. Both parse, then selecting the latest raises TypeError. | Investigation stops before any write. Require timezone-aware timestamps or reject inconsistent history with an actionable message. The supplied fixture uses UTC. |
| Medium, potential concurrency risk | `agent/execution.py:20–56,98–117`. Fresh checks precede separate writes. The store has no atomic version check or idempotency key. | Concurrent sessions could overwrite a newer price or place duplicate orders. Use conditional updates and server-side order deduplication before multi-user use. |
| Low, potential operational risk | `agent/orchestrator.py:48–54`, `agent/reasoning.py:95–112`. Analysis-only fallback can exit 0 and the provider event precedes the request. | Automation could report a false live pass. Require usage and a validated plan in the trace, or add an explicit verification mode. |
| Low, potential data exposure | `agent/tracing.py:24–30`, `agent/reasoning.py:60–86`. Local traces include inventory, costs and order IDs. | Treat these files as private, restrict local access and apply retention limits before using real data. |

The model receives selected fields. The agent validates proposals against exact candidates, rejects duplicate products, enforces price policy and requires explicit consent. Retry counts are bounded. Standard input is trusted, so run the CLI only in a controlled terminal. The starter API is a local simulator with unauthenticated write and admin routes. Keep it on loopback.
