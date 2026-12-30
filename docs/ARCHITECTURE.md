# How StoreOps makes decisions

One CLI session owns one HTTPX store client, one trace and at most one model request. The original FastAPI service owns all store state. The agent has no administrative tools.

## Evidence

The store models in `agent/schemas.py` extend the starter contracts. Prices, cost and sales use Decimal. The analysis requires one row per product per calendar day, including the transition day. Unknown references, duplicate identifiers or missing rows stop the investigation. This conservative choice can suppress useful actions on unaffected products.

The two comparison windows exclude the transition day. Each period divides total revenue and views by its own calendar length. Conversion divides all orders by all views. A zero denominator displays as unavailable. Each product contributes baseline daily revenue minus recent daily revenue. Gains have negative signs. The signed sum must agree with store loss within decimal arithmetic tolerance before display rounding.

The report compares orders and conversion on either side of the latest in-window change for each product, counting the change date in the second group. A price reversal requires a recorded increase, a daily revenue loss, lower subsequent orders and the matching current price. Visibility review requires a matching active-to-hidden event and falling orders and revenue. Multiple overlapping changes, seasonality and intraday timing remain potential confounders.

Stock uses all days including the transition. One order consumes one unit. Below four days of coverage, proposed units equal the lesser of supplier capacity and the positive gap between seven days of demand rounded up and stock. Open orders suppress replenishment. Missing limits and zero demand produce no order. These estimates ignore lead times and safety stock.

## Authority and fault handling

The OpenAI SDK targets the fixed Gemini compatibility URL with an explicit Gemini credential. The default model is `gemini-3.5-flash-lite`. There is no OpenAI provider fallback. Project tier and available quota are external to the application.

The model receives a small list of evidence-backed choices. It can prioritize or omit actions. Pydantic checks operation, value, priority and evidence. Each product can appear once. The CLI uses measured evidence and fixed explanations to avoid repeating unsupported model claims.

The manager sees values, tradeoffs and policy results before consent. The trace binds the decision to the run, product snapshot and exact proposal. Fresh product and relevant order reads guard each write, including retries after rate limits. A changed snapshot withdraws consent. Rerun for fresh proposals.

| Observation | Behavior |
| --- | --- |
| 429 | Wait for integer Retry-After or back off. Two retries within a five-minute store budget. |
| Failed read | Retry transport errors and server errors twice. Stop on invalid data or validation rejection. |
| Price unchanged | Recheck and try once more. Two silent failures produce a failed result. |
| Visibility queued | Read after two seconds, then after another 0.5 and 1 seconds if needed. |
| Restock accepted | Require a new open order with matching ID, SKU and quantity. Stock stays unchanged. |
| Lost write response | Reconcile by reading. For a lost order ID, match the unique run reference in the order reason. Unclear results remain unknown. |

A final read cannot make check-and-write atomic. A production API should support conditional updates, order idempotency keys and durable reconciliation across runs. Trace files omit headers, provider replies, store notes and raw metric rows. The example additionally replaces the full catalog with its size.
