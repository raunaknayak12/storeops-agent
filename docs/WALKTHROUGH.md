# Review a run

Start a fresh store and run `uv run python -m agent.cli --simulate`. Answer **y**, **n**, **y**. The [recorded trace](example.json) comes from this sequence on an isolated local server with default faults. The model was simulated. Requests went through the actual starter API.

1. Find `analysis`. November 1–19 averaged $16,225.37 daily. November 21–30 averaged $13,173.40. Views fell 1.52% and conversion declined by 1.06 percentage points. Gains of $822.31 per day partially offset the losses.
2. Follow CHG-003 under `evidence`. Average orders fell from 32.05 to 7 after the price rose. A move back to $99 cuts the current price by 28.78% and leaves $57 above cost. Look for approval, a product refresh, the first PATCH, a $139 read, `silent_failure`, a second policy check and the $99 read.
3. CHG-004 shows a prior seller averaging 30.05 orders per day before hiding and none afterward. The manager declined pending a review of why the listing was hidden. No status PATCH followed.
4. SKU-008 had 105 units and 1,040 orders in 30 days. Seven days require 243 units rounded up. The gap of 138 fits the 400-unit cap. The final GET confirms RO-003 for 138 units. SKU-019 already has RO-002 for 300 units.
5. Check the summary for two verified changes and one decline. Independent reads confirmed the price, hidden listing and order quantity.

For permanent failure, run `uv run python -m pytest tests/e2e -k "test_price and True" -v`. This launches a disposable server. Both price writes silently fail. The CLI exits with code 1, the store still shows $139 and the trace reports zero verified actions. The test passes when it observes that failure.

