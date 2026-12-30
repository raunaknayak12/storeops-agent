import pytest


@pytest.fixture
def plan(store):
    from agent.analysis import analyze
    from agent.reasoning import candidates

    return candidates(analyze(*store.load()))


@pytest.mark.parametrize(
    "price,stock,cost,expected",
    [
        ("89", 1, 90, "blocked"),
        ("90", 1, 90, "eligible"),
        ("130", 1, 50, "eligible"),
        ("70", 1, 50, "eligible"),
        ("130.01", 1, 50, "blocked"),
        ("69.99", 1, 50, "blocked"),
        ("99", 0, 50, "blocked"),
        ("100", 1, 50, "skipped"),
        ("0", 1, 0, "blocked"),
    ],
)
def test_price_policy(store, price, stock, cost, expected):
    from agent.actions import Price
    from agent.policies import policy

    p = store.product("SKU-001")
    p.price, p.stock, p.unit_cost = 100, stock, cost
    assert (
        policy(
            Price(action="price", product_id=p.id, value=price, priority="high", evidence_id="E"),
            p,
            [],
        )[0]
        == expected
    )


def test_supplier(plan, store):
    from agent.policies import policy

    a = next(a for a in plan if a.action == "restock")
    p = store.product(a.product_id)
    p.supplier_max_restock = 1
    assert policy(a, p, [])[0] == "blocked"


@pytest.mark.parametrize("answer,ok", [("Y", True), ("yes", True), ("n", False), ("", False)])
def test_approval(answer, ok, monkeypatch):
    from agent.policies import approve

    monkeypatch.setattr("builtins.input", lambda _: answer)
    assert approve() == ok


@pytest.mark.parametrize(
    "field,value",
    [
        ("action", "delete"),
        ("product_id", "XYZ"),
        ("evidence_id", "other"),
        ("value", "NaN"),
        ("unexpected", 1),
        ("value", "110"),
    ],
)
def test_model(plan, field, value):
    import json

    from agent.reasoning import validate

    row = plan[0].model_dump(mode="json")
    row[field] = value
    with pytest.raises(ValueError):
        validate(json.dumps({"actions": [row]}), plan)


@pytest.mark.parametrize("raw", ["{", '{"actions":[{}]}'])
def test_malformed(plan, raw):
    from agent.reasoning import validate

    with pytest.raises(ValueError):
        validate(raw, plan)


def test_duplicate(plan):
    import json

    from agent.reasoning import validate

    with pytest.raises(ValueError):
        validate(json.dumps({"actions": [plan[0].model_dump(mode="json")] * 2}), plan)
