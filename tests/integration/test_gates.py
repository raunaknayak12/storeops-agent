from decimal import Decimal

import pytest

from agent.analysis import analyze
from agent.orchestrator import decide
from agent.reasoning import candidates


@pytest.mark.parametrize("value,stock", [("40", 10), ("181", 10), ("99", 0)])
def test_never_prompt_or_write(store, monkeypatch, value, stock):
    r = analyze(*store.load())
    a = candidates(r)[0].model_copy(update={"value": Decimal(value)})
    item = r.lookup(a.product_id)
    item.product.stock = stock
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("prompted on policy violation"))
    assert decide(store, a, item, False).state == "blocked"
    assert all(e.get("method", "GET") == "GET" for e in store.trace.events)
