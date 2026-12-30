from decimal import Decimal

import pytest


@pytest.fixture
def report(store):
    from agent.analysis import analyze

    return analyze(*store.load())


def test_totals(report):
    assert report.before.revenue == Decimal(308282) / 19
    assert report.after.revenue == Decimal("13173.4")
    assert report.before.views == Decimal(74567) / 19
    assert report.after.views == 3865
    assert -28 < report.revenue_change < -17 and abs(report.views_change) < 6


def test_price(report):
    p = report.lookup("SKU-001")
    assert p in report.items[:2]
    assert p.event.day.day == 20 and p.event.old == 99 and p.event.new == 139
    assert p.event.after.orders < p.event.before.orders * Decimal(".30")


def test_hidden(report):
    p = report.lookup("SKU-014")
    assert p in report.items[:2] and p.product.status == "hidden"
    assert p.event.day.day == 22
    assert p.event.before.orders >= 25 and p.event.after.orders == 0


def test_risk(report):
    p = report.lookup("SKU-008")
    assert 2.5 < p.coverage < 3.5 and not p.pending and p.quantity == 138


def test_pending(report):
    p = report.lookup("SKU-019")
    assert p.product.stock == 0 and len(p.pending) == 1 and not p.quantity
