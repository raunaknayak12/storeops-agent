from datetime import timedelta

from agent.actions import Price, Status
from agent.analysis import change


def fmt(value, suffix=""):
    return "unavailable" if value is None else f"{value:,.2f}{suffix}"


def describe(i):
    e = i.event
    if not e:
        return "No dated change in this window. Cause uncertain."
    b, r = e.before, e.after
    delta = f" ({fmt(change(e.old, e.new), '%')})" if e.field == "price" else ""
    return (
        f"{e.day} {e.field} {e.old} -> {e.new}{delta}. Orders/day {fmt(b.orders)} -> {fmt(r.orders)} "
        f"({b.days} days before, {r.days} from change). Conversion {fmt(b.conversion, '%')} -> {fmt(r.conversion, '%')}."
    )


def inventory(i, w):
    pending = ", ".join(f"{o.id} x{o.quantity}" for o in i.pending) or "none"
    limit = i.product.supplier_max_restock
    print(
        f"{i.product.id}  stock {i.product.stock}, orders/day {fmt(i.demand)}, days left {fmt(i.coverage)}, open orders {pending}"
    )
    if i.quantity:
        print(
            f"  Target {w.target} days. Round demand up after multiplying by {w.target}, subtract stock, cap at {limit} = {i.quantity} units."
        )
    elif i.pending:
        print("  Skip replenishment while order is open.")
    elif not limit:
        print("  No supplier capacity confirmed.")


def report_view(report):
    w, b, r = report.window, report.before, report.after
    day = timedelta(days=1)
    print(
        f"\n{w.start} to {w.transition - day} vs {w.transition + day} to {w.end} (excluding {w.transition})"
    )
    print(
        f"Revenue/day  ${fmt(b.revenue)} -> ${fmt(r.revenue)} ({fmt(report.revenue_change, '%')})"
    )
    print(f"Views/day    {fmt(b.views)} -> {fmt(r.views)} ({fmt(report.views_change, '%')})")
    diff = None if None in (b.conversion, r.conversion) else r.conversion - b.conversion
    print(f"Conversion   {fmt(b.conversion, '%')} -> {fmt(r.conversion, '%')} ({fmt(diff, ' pp')})")
    print("\nDaily revenue losses (USD). Timing alone cannot prove cause.")
    for i in report.items:
        if i.loss > 0:
            print(f"{i.product.id}  ${fmt(i.loss)}  {describe(i)}")
    gains = -sum(i.loss for i in report.items if i.loss < 0)
    print(f"Other gains offset ${fmt(gains)}/day. Net daily loss ${fmt(b.revenue - r.revenue)}.")
    print(
        f"\nInventory risks below {w.warning} days. Assumes one unit/order, no lead time or safety stock."
    )
    for i in report.items:
        if i.risk or i.pending:
            inventory(i, w)


def proposal(a, i, w):
    p = i.product
    print(f"\n[{a.priority}] {p.id} {a.action} -> {a.value}  Evidence {a.evidence_id}")
    if isinstance(a, Price):
        print(describe(i))
        print(
            f"Current ${p.price:.2f} -> ${a.value:.2f} ({fmt(change(p.price, a.value), '%')}), stock {p.stock}, cost ${p.unit_cost:.2f}, margin ${a.value - p.unit_cost:.2f}."
        )
        print(
            "Test the prior price to encourage orders. Recovery is uncertain and unit margin falls."
        )
    elif isinstance(a, Status):
        print(describe(i))
        print(
            f"{p.status} -> {a.value} to restore visibility. Check why it was hidden before approving."
        )
    else:
        inventory(i, w)
        print(
            f"Order cost ${p.unit_cost * a.value:.2f}. Reduce stockout risk if demand holds. Check supplier timing."
        )
