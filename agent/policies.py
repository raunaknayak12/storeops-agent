from decimal import Decimal

from agent.actions import Action, Price, Restock
from agent.schemas import Order, Product


def price_rule(a, p):
    if p.price <= 0 or a.value <= 0:
        return "blocked", "positive prices required"
    if a.value < p.unit_cost:
        return "blocked", "below cost"
    if abs(a.value - p.price) > Decimal("0.30") * p.price:
        return "blocked", "movement exceeds 30%"
    if a.value < p.price and not p.stock:
        return "blocked", "no stock for discount"
    if a.value == p.price:
        return "skipped", "already priced"
    return "eligible", "cost, movement and stock checks passed"


def policy(a: Action, p: Product, pending: list[Order]):
    if a.product_id != p.id:
        return "blocked", "wrong product"
    if isinstance(a, Price):
        return price_rule(a, p)
    if isinstance(a, Restock):
        if pending:
            return "skipped", "order pending"
        if a.value > (p.supplier_max_restock or 0):
            return "blocked", "supplier limit missing or exceeded"
    elif p.status == a.value:
        return "skipped", "already satisfied"
    return "eligible", "conditions met"


def approve():
    try:
        return input("Apply this change? [y/N] ").strip().lower() in {"y", "yes"}
    except EOFError:
        return False
