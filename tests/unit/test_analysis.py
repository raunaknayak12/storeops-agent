from decimal import Decimal

import pytest


@pytest.fixture
def data(store):
    return store.load()


def test_unequal(data):
    from agent.analysis import analyze

    r = analyze(*data)
    assert (r.before.days, r.after.days) == (19, 10)


def test_conversion(data):
    from agent.analysis import analyze

    assert analyze(*data).after.conversion == Decimal(197500) / 38650


def test_zero(data):
    from agent.analysis import analyze

    for m in data[1]:
        m.orders = m.page_views = m.revenue = 0
    r = analyze(*data)
    assert r.before.conversion is None and r.items[0].coverage is None


@pytest.mark.parametrize("problem", ["missing", "duplicate", "reference"])
def test_incomplete(data, problem):
    from agent.analysis import analyze

    rows = data[1]
    if problem == "missing":
        rows.pop()
    elif problem == "duplicate":
        rows.append(rows[0])
    else:
        rows[0].product_id = "unknown"
    with pytest.raises(ValueError):
        analyze(*data)


def test_cap(data):
    from agent.analysis import analyze

    data[0][7].supplier_max_restock = 20
    assert analyze(*data).lookup("SKU-008").quantity == 20


def test_signed(data):
    from agent.analysis import analyze

    r = analyze(*data)
    assert any(i.loss < 0 for i in r.items)
    assert sum(i.loss for i in r.items) == pytest.approx(r.before.revenue - r.after.revenue)
