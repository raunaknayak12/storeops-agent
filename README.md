# StoreOps Agent

Investigate a revenue decline in the Express Analytics mock store, review proposed changes one at a time and verify the resulting store state. The CLI computes the evidence in Python and uses one optional Gemini request to select and prioritize supported actions.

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

## Live Gemini recommendations

The default model is `gemini-3.5-flash-lite`. The existing OpenAI SDK sends requests to [Google’s compatibility endpoint](https://aistudio.google.com/docs/openai). Only `GEMINI_API_KEY` supplies the credential. The CLI does not load files automatically.

For no-cost testing, confirm **Free tier** and **Set up billing** on your [AI Studio project](https://aistudio.google.com/projects) and check [model eligibility](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite). Leave billing disabled. The CLI cannot enforce the project tier. Use only mock data because even a live dry run sends selected store evidence to Google. Leave `STORE_MODEL` unset for the tested default.

In PowerShell 7, use a masked prompt in the second terminal. Run the first line, paste the key at the prompt, then run the remaining lines.

```powershell
$key = Read-Host "Gemini key" -AsSecureString
try {
    $env:GEMINI_API_KEY = [Net.NetworkCredential]::new('', $key).Password
    uv run python -m agent.cli --dry-run
} finally {
    Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
    $key.Dispose()
}
```

Follow the [live verification steps](docs/WALKTHROUGH.md#live-provider-check) before repeating the block without `--dry-run`. A missing key, unavailable provider or invalid proposal leaves the report available and disables writes.

Use `--help` for the store URL, trace directory, date windows and inventory thresholds. The default store is http://127.0.0.1:8100. Run all tests with `uv run python -m pytest`. No separate server or key is needed for tests.

## Verified live results

Two live Gemini runs returned three evidence-backed recommendations each. The dry run made zero writes. In the interactive run the manager approved a price change and replenishment, and declined reactivation. Independent reads confirmed both changes. See the [verification record](docs/TESTING.md#live-gemini-verification) and [sanitized results](docs/gemini-runs.json).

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
