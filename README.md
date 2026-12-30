# StoreOps Agent

Investigate a revenue decline in the Express Analytics mock store, review proposed changes one at a time and verify the resulting store state. The CLI computes the evidence in Python and uses one optional OpenAI request to select and prioritize supported actions.

## Quick start

Install Python 3.11+ and [uv](https://docs.astral.sh/uv/). From the repository root, start the supplied in-memory store.

```sh
uv sync --extra dev
uv run store-api
```

In a second terminal, preview deterministic recommendations without an API key or store writes.

```sh
uv run python -m agent.cli --simulate --dry-run
```

Remove `--dry-run` for interactive approval. **Simulation replaces the model only. Approved changes affect the running mock store.** Enter y or yes to approve one change. Return declines. Restart the store to restore seed data.

For live recommendations, set `OPENAI_API_KEY` in the shell and optionally `STORE_MODEL` (default `gpt-4.1-mini`). The example environment file lists variables. The CLI does not load it automatically. Start with `uv run python -m agent.cli --dry-run`. Check the [live verification steps](docs/WALKTHROUGH.md#live-provider-check) before running interactively. Missing credentials, provider failures and unsupported recommendations leave the report available and disable writes. Live mode sends compact store evidence to OpenAI, including during a dry run.

Use `--help` for the store URL, trace directory, date windows and inventory thresholds. The default store is http://127.0.0.1:8100. Run all tests with `uv run python -m pytest`. No separate server or key is needed for tests.

## Example from a simulated-model run

The simulated advisor recommended a price restoration, listing review and replenishment. The manager answered **yes, no, yes**. Selected output follows.

```text
Revenue/day  $16,225.37 -> $13,173.40 (-18.81%)
Views/day    3,924.58 -> 3,865.00 (-1.52%)
Conversion   6.17% -> 5.11% (-1.06 pp)

[high] SKU-001 price -> 99.00  Evidence CHG-003
SKU-001 price unchanged at 139. Rechecking before one retry.
SKU-001 verified - confirmed by product read. Expected 99.00, observed 99.
SKU-014 declined - no consent. Expected active, observed unavailable.
SKU-008 verified - open order RO-003. Expected 138, observed 138.

Summary  verified 2  blocked 0  declined 1  skipped 0  failed 0  unknown 0
```

The November 20 price increase and November 22 listing change coincided with the largest losses. A reversal may help, but the history cannot predict recovery. SKU-008 had 3.03 days of supply. SKU-019 already had an open order.

## Review the implementation

- [Walkthrough](docs/WALKTHROUGH.md) and [sanitized trace](docs/example.json)
- [Architecture and tradeoffs](docs/ARCHITECTURE.md)
- [Test results and known limits](docs/TESTING.md)
- [Original starter](https://github.com/ExpressAnalytics/store-ops-starter-kit) and [assignment](ASSIGNMENT_INTERN.md)

Python enforces price limits, checks approval freshness and reads the store after writes. If verification remains uncertain, inspect the trace and store before retrying. The next improvements would be conditional writes, persistent order reconciliation and supplier lead-time estimates.
