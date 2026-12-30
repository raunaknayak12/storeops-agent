# Review a run

## Deterministic demonstration

Start a fresh store and run `uv run python -m agent.cli --simulate`. Answer **y**, **n**, **y**. The [recorded trace](example.json) comes from this sequence on an isolated local server with default faults. The model was simulated. Requests went through the actual starter API.

1. Find `analysis`. November 1–19 averaged $16,225.37 daily. November 21–30 averaged $13,173.40. Views fell 1.52% and conversion declined by 1.06 percentage points. Gains of $822.31 per day partially offset the losses.
2. Follow CHG-003 under `evidence`. Average orders fell from 32.05 to 7 after the price rose. A move back to $99 cuts the current price by 28.78% and leaves $57 above cost. Look for approval, a product refresh, the first PATCH, a $139 read, `silent_failure`, a second policy check and the $99 read.
3. CHG-004 shows a prior seller averaging 30.05 orders per day before hiding and none afterward. The manager declined pending a review of why the listing was hidden. No status PATCH followed.
4. SKU-008 had 105 units and 1,040 orders in 30 days. Seven days require 243 units rounded up. The gap of 138 fits the 400-unit cap. The final GET confirms RO-003 for 138 units. SKU-019 already has RO-002 for 300 units.
5. Check the summary for two verified changes and one decline. Independent reads confirmed the price, hidden listing and order quantity.

For permanent failure, run `uv run python -m pytest tests/e2e -k "test_price and True" -v`. This launches a disposable server. Both price writes silently fail. The CLI exits with code 1, the store still shows $139 and the trace reports zero verified actions. The test passes when it observes that failure.

## Live provider check

Compare the [two verified Gemini runs](gemini-runs.json) with the simulated example above. Live ranking may change. Match each prompt by product and exact value before approving.

Start a fresh store in one terminal with `uv run store-api`. Confirm the selected project still shows Free tier in AI Studio. In another terminal, use the [PowerShell example](../README.md#live-gemini-recommendations) to supply `GEMINI_API_KEY` to the agent process and run the following command without `--simulate`.

```sh
uv run python -m agent.cli --dry-run
```

1. Check the local trace for `simulation=false`, `dry_run=true`, a Gemini model event for `gemini-3.5-flash-lite`, positive usage and validated proposals in policy events. An `analysis_only` event means the live check did not pass, even with exit code zero. A model event alone records intent.
2. Compare each action, SKU, amount and evidence ID to `evidence.facts.choices`. Priority and order may differ. Subtract model-event milliseconds from usage-event milliseconds for elapsed SDK time including client setup. This is a client-side measurement.
3. Confirm every store request was a GET. Compare products, change history and orders with snapshots taken before the run. Keep raw traces local.
4. Only after these checks, run `uv run python -m agent.cli` and review the new proposals individually. Use yes only for an approved action. Read the affected product and orders independently, respecting Retry-After on 429 responses. An open order does not change physical stock.
