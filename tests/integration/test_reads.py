from decimal import Decimal


def test_collections(store):
    data = store.load()
    assert [len(x) for x in data] == [20, 600, 4, 2]


def test_types(store):
    products, metrics, history, orders = store.load()
    assert store.product(products[0].id) == products[0]
    assert isinstance(metrics[0].revenue, Decimal)
    assert history[0].timestamp.year == 2026
    assert store.orders(orders[0].product_id) == orders[:1]


def test_rate_limit(api, store, monkeypatch):
    waits = []
    monkeypatch.setattr("agent.client.sleep", waits.append)
    api.post("/admin/faults", json={"rate_limit_every": 3})
    assert len(store.load()[3]) == 2
    assert waits == [1]
