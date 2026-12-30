import pytest


@pytest.fixture
def run_action(store):
    from agent.analysis import analyze
    from agent.execution import execute
    from agent.reasoning import candidates

    report = analyze(*store.load())

    def run(kind):
        a = next(a for a in candidates(report) if a.action == kind)
        return execute(store, a, report.lookup(a.product_id))

    return run


def writes(store):
    return [e for e in store.trace.events if e["event"] == "request" and e["method"] != "GET"]


@pytest.mark.parametrize(
    "mode,outcome,value", [("first_write", "verified", 99), ("always", "failed", 139)]
)
def test_price_retry(api, store, run_action, mode, outcome, value):
    api.post("/admin/faults", json={"silent_price_fail_mode": mode})
    result = run_action("price")
    assert result.state == outcome and result.observed == value
    assert len(writes(store)) == 2 and api.get("/products/SKU-001").json()["price"] == value


def test_delay(api, store, run_action):
    assert run_action("status").state == "verified"
    assert len(writes(store)) == 1 and api.get("/products/SKU-014").json()["status"] == "active"


def test_single_order(api, store, run_action):
    assert run_action("restock").state == "verified"
    assert run_action("restock").state == "skipped"
    assert len(writes(store)) == 1
    assert api.get("/restock-orders").json()[-1]["quantity"] == 138


def test_stale(store, api, run_action):
    api.post("/admin/faults", json={"silent_price_fail_mode": "off"})
    api.patch("/products/SKU-001/price", json={"price": 140})
    assert run_action("price").state == "skipped" and not writes(store)


@pytest.mark.parametrize("sent", [True, False])
def test_ambiguous(store, api, run_action, monkeypatch, sent):
    import httpx

    original = api.request

    def interrupted(method, *args, **kwargs):
        if method == "POST":
            if sent:
                original(method, *args, **kwargs)
            raise httpx.ReadTimeout("test")
        return original(method, *args, **kwargs)

    monkeypatch.setattr(api, "request", interrupted)
    assert run_action("restock").state == ("verified" if sent else "unknown")
    assert len(writes(store)) == 1


def test_changed_during_rate_limit(store, api, run_action, monkeypatch):
    api.post("/admin/faults", json={"silent_price_fail_mode": "off", "rate_limit_every": 2})

    def change_during_wait(seconds):
        if seconds:
            api.post("/admin/faults", json={"rate_limit_every": 0})
            api.patch("/products/SKU-001/price", json={"price": 145})

    monkeypatch.setattr(store, "wait", change_during_wait)
    result = run_action("price")
    assert result.state == "skipped"
    assert api.get("/products/SKU-001").json()["price"] == 145
