# Verification record

Local environment used Windows, CPython 3.13.17 and uv 0.14.0. The API and six upstream tests are unchanged from commit 3bb629f. The Windows environment blocked the pytest console launcher, so the runs used the virtual environment's Python module entry point.

## Final local regression

These runs used the same virtual environment after the Gemini migration. Each command exited 0. The four layers are included in the combined count.

| Command | Observed result |
| --- | --- |
| `python -m pytest -q tests/test_store_api.py --tb=short` | 6 passed in 0.26 s |
| `python -m pytest -q tests/unit --tb=short` | 40 passed in 2.63 s |
| `python -m pytest -q tests/integration --tb=short` | 19 passed in 3.20 s |
| `python -m pytest -q tests/e2e --tb=short` | 8 passed in 18.06 s |
| `python -m pytest -q tests --tb=short` | 73 passed in 24.16 s |
| `ruff check .` and `ruff format --check .` | Lint passed and 34 files formatted |
| `uv pip check` and `uv audit --frozen` | 31 compatible packages. The earlier OSV check on the unchanged lockfile reported no known vulnerabilities. |

Mustel MCP was unavailable. No external penetration tests were performed.

The final suite comprises 6 starter, 40 unit, 19 integration and 8 subprocess tests. Run `uv sync --extra dev`, then `uv run python -m pytest -q`. Add a directory such as `tests/e2e` to isolate a layer. Unit cases use store fixtures for validated input. Integration uses a reset FastAPI TestClient. End-to-end cases create a loopback server, drive stdin, inspect JSON and independently query the resulting state.

## Development record

Tests preceded implementation in feature groups. Initial missing-module failures establish that the interface was absent. They do not demonstrate a separate behavioral failure for every individual feature. CLI formatting and trace finalization were primarily covered through subprocess tests.

| Group and representative checks | Observed first run | Passing rerun |
| --- | --- | --- |
| Client, test_budget, test_deadline, test_collections, test_types, test_rate_limit | 3 failures and 4 setup errors | 7 passed |
| Analysis, test_unequal, test_signed, test_incomplete, test_totals, test_price, test_hidden, test_risk, test_pending | 8 failures and 5 setup errors | 20 cumulative |
| Validation and consent, test_price_policy, test_supplier, test_model, test_duplicate, test_approval | 13 failures and 10 setup errors | 43 cumulative |
| Execution, test_price_retry, test_delay, test_single_order, test_stale, test_ambiguous | 7 setup errors | 50 cumulative |
| CLI, test_no_writes, test_price, test_visibility, test_mixed | 7 failed | 7 passed |
| Gemini migration, test_simulated_sdk (valid, invalid, timeout) and test_no_openai_fallback | 4 failed, 1 passed against the old adapter | All 5 provider tests passed |

The SDK tests simulate completion, timeout and invalid responses. CLI regression tests run with explicit simulation or no key. Both suites are independent of live quota.

## Live Gemini verification

AI Studio showed **Free tier** and **Set up billing** on the selected project. No billing was enabled. Both CLI runs used `gemini-3.5-flash-lite` on Google's OpenAI-compatible endpoint against separate disposable starter servers. The [sanitized records](gemini-runs.json) preserve validated recommendations and results. They omit credentials, raw model replies, run identifiers and local paths.

| Run | Total tokens | Model stage | End to end | Independent verification |
| --- | ---: | ---: | ---: | --- |
| Dry run | 1,497 | 6.188 s | 7.614 s | Zero writes. Products, history and orders matched prior snapshots. |
| Interactive | 1,553 | 4.698 s | 118.043 s | Two verified, one declined. Duration includes the wait for human decisions. |

Both responses proposed SKU-001 at $99 and SKU-014 active at high priority, then SKU-008 at 138 units at medium priority. All three matched the evidence IDs and allowed values. The model stage measures the interval from the model event to SDK usage, including client setup. Token totals come from the provider. Future outputs and latency can vary.

The manager approved the price, declined reactivation and approved replenishment. An initial unchanged price triggered a single retry. Separate API reads confirmed $99, the hidden listing, and exactly one new open order RO-003 for 138 units. Existing orders including RO-002 were unchanged. The two successful live runs are separate from the 73 automated tests.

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
| Low, potential operational risk | `agent/orchestrator.py:48–54`, `agent/reasoning.py:96–118`. Analysis-only fallback can exit 0 and the provider event precedes the request. | Automation could report a false live pass. Require usage and a validated plan in the trace, or add an explicit verification mode. |
| Low, potential data exposure | `agent/tracing.py:24–30`, `agent/reasoning.py:60–86`. Local traces include inventory, costs and order IDs. | Treat these files as private, restrict local access and apply retention limits before using real data. |

The model receives selected fields. The agent validates proposals against exact candidates, rejects duplicate products, enforces price policy and requires explicit consent. Retry counts are bounded. Standard input is trusted, so run the CLI only in a controlled terminal. The starter API is a local simulator with unauthenticated write and admin routes. Keep it on loopback.
