from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from math import ceil

from pydantic import TypeAdapter

from agent.schemas import Metric, Money, Order, Product


@dataclass(frozen=True)
class Window:
    start: date = date(2026, 11, 1)
    transition: date = date(2026, 11, 20)
    end: date = date(2026, 11, 30)
    warning: int = 4
    target: int = 7

    def __post_init__(self):
        if not self.start < self.transition < self.end or not 0 < self.warning <= self.target:
            raise ValueError("invalid dates or inventory settings")


@dataclass
class Period:
    days: int
    revenue: Decimal
    views: Decimal
    orders: Decimal
    conversion: Decimal | None


def summarize(rows: list[Metric], days: int) -> Period:
    views = sum(m.page_views for m in rows)
    orders = sum(m.orders for m in rows)
    return Period(
        days,
        sum((m.revenue for m in rows), Decimal(0)) / days,
        Decimal(views) / days,
        Decimal(orders) / days,
        Decimal(100 * orders) / views if views else None,
    )


def change(a, b):
    return (b - a) * 100 / a if a else None


@dataclass
class Comparison:
    id: str
    day: date
    field: str
    old: Decimal | str
    new: Decimal | str
    before: Period
    after: Period


def compare(rows, events):
    valid = [e for e in events if rows[0].date < e.timestamp.date() <= rows[-1].date]
    if not valid:
        return None
    e = max(valid, key=lambda e: e.timestamp)
    day = e.timestamp.date()
    before = [m for m in rows if m.date < day]
    after = [m for m in rows if m.date >= day]
    old, new = e.old_value, e.new_value
    if e.field == "price":
        old, new = map(TypeAdapter(Money).validate_python, (old, new))
    elif not {old, new} <= {"active", "hidden"}:
        raise ValueError("inconsistent visibility history")
    return Comparison(
        e.id, day, e.field, old, new, summarize(before, len(before)), summarize(after, len(after))
    )


@dataclass
class Item:
    product: Product
    loss: Decimal
    event: Comparison | None
    demand: Decimal
    coverage: Decimal | None
    pending: list[Order]
    quantity: int
    risk: bool


@dataclass
class Report:
    window: Window
    before: Period
    after: Period
    items: list[Item]
    revenue_change: Decimal | None
    views_change: Decimal | None

    def lookup(self, key):
        return next(i for i in self.items if i.product.id == key)


def periods(rows, w):
    return (
        summarize([m for m in rows if m.date < w.transition], (w.transition - w.start).days),
        summarize([m for m in rows if m.date > w.transition], (w.end - w.transition).days),
    )


def item(product, rows, events, orders, w):
    before, after = periods(rows, w)
    total = sum(m.orders for m in rows)
    demand = Decimal(total) / len(rows)
    coverage = Decimal(product.stock * len(rows)) / total if total else None
    pending = [o for o in orders if o.status == "open"]
    risk = product.stock == 0 or (coverage is not None and coverage < w.warning)
    required = max(0, ceil(Decimal(w.target * total) / len(rows)) - product.stock)
    qty = min(required, product.supplier_max_restock or 0) if risk and not pending else 0
    return Item(
        product,
        before.revenue - after.revenue,
        compare(rows, events),
        demand,
        coverage,
        pending,
        qty,
        risk,
    )


def validate(products, metrics, events, orders, w):
    keys = {p.id for p in products}
    for group in (products, events, orders):
        if len(group) != len({x.id for x in group}):
            raise ValueError("duplicate record identifier")
    if not keys or any(x.product_id not in keys for x in [*metrics, *events, *orders]):
        raise ValueError("empty catalog or unknown product reference")
    rows = sorted((m for m in metrics if w.start <= m.date <= w.end), key=lambda m: m.date)
    if len({(m.product_id, m.date) for m in rows}) != len(rows):
        raise ValueError("duplicate product-day")
    if len(rows) != len(keys) * ((w.end - w.start).days + 1):
        raise ValueError("missing product-days")
    return rows


def analyze(products, metrics, events, orders, window=Window()):
    rows = validate(products, metrics, events, orders, window)
    before, after = periods(rows, window)
    items = []
    for p in products:
        groups = ([x for x in group if x.product_id == p.id] for group in (rows, events, orders))
        items.append(item(p, *groups, window))
    if abs(sum(i.loss for i in items) - (before.revenue - after.revenue)) > Decimal("1e-15"):
        raise ValueError("contributions do not reconcile")
    return Report(
        window,
        before,
        after,
        sorted(items, key=lambda i: -i.loss),
        change(before.revenue, after.revenue),
        change(before.views, after.views),
    )
