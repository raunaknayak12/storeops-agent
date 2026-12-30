from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from agent.actions import Action, Price, Restock, Status
from agent.analysis import Item
from agent.client import Store, StoreError, UncertainError
from agent.policies import policy
from agent.schemas import Order
from store_api.models import PriceUpdateResponse, StatusUpdateResponse


@dataclass(frozen=True)
class Result:
    state: Literal["verified", "failed", "unknown", "blocked", "skipped", "declined"]
    detail: str
    observed: str | Decimal | int | None = None


def refresh(store, a, item):
    p = store.product(a.product_id)
    orders = store.orders(a.product_id) if isinstance(a, Restock) else []
    pending = [o for o in orders if o.status == "open"]
    state, reason = policy(a, p, pending)
    store.trace.log("recheck", product=a.product_id, state=state, reason=reason)
    if p != item.product or (isinstance(a, Restock) and pending != item.pending):
        return Result("skipped", "state changed since approval"), orders
    return (None if state == "eligible" else Result(state, reason)), orders


class StaleError(StoreError):
    pass


def submit(store, a, reason, item):
    def recheck():
        stop, _ = refresh(store, a, item)
        if stop:
            raise StaleError(stop.detail)

    path = f"/products/{a.product_id}/{a.action}"
    if isinstance(a, Restock):
        order = store.request(
            "/restock-orders",
            Order,
            method="POST",
            recheck=recheck,
            body={"product_id": a.product_id, "quantity": a.value, "reason": reason},
        )
        return order.id
    contract = PriceUpdateResponse if isinstance(a, Price) else StatusUpdateResponse
    value = float(a.value) if isinstance(a, Price) else a.value
    response = store.request(
        path, contract, method="PATCH", recheck=recheck, body={a.action: value, "reason": reason}
    )
    if not response.accepted:
        raise StoreError("not accepted")
    return None


def verify_order(store, a, previous, identifier, reason):
    old = {o.id for o in previous}
    matches = [
        o
        for o in store.orders(a.product_id)
        if o.id not in old
        and o.product_id == a.product_id
        and o.quantity == a.value
        and o.status == "open"
        and (o.id == identifier if identifier else o.reason == reason)
    ]
    if len(matches) == 1:
        return Result("verified", f"open order {matches[0].id}", matches[0].quantity)
    return Result("unknown", f"{len(matches)} matching orders. Check before reordering.")


def verify_product(store, a, item, ambiguous, attempt):
    delays = (2, 0.5, 1) if isinstance(a, Status) else (0,)
    for delay in delays:
        store.wait(delay)
        current = store.product(a.product_id)
        if current.id != a.product_id:
            return Result("unknown", "wrong product returned")
        observed = getattr(current, a.action)
        if observed == a.value:
            return Result("verified", "confirmed by product read", observed)
        if current != item.product:
            return Result("unknown", "unexpected state after write", observed)
    if ambiguous or isinstance(a, Status):
        return Result("unknown", "update not confirmed", observed)
    if attempt:
        return Result("failed", "unchanged after retry", observed)
    print(f"{a.product_id} price unchanged at {observed}. Rechecking before one retry.")
    store.trace.log("silent_failure", expected=a.value, observed=observed)
    return None


def execute(store: Store, a: Action, item: Item) -> Result:
    reason = f"StoreOps {store.trace.id} evidence {a.evidence_id}"
    for attempt in range(2):
        ambiguous = False
        identifier = None
        try:
            stop, orders = refresh(store, a, item)
            if stop:
                return stop
            identifier = submit(store, a, reason, item)
        except StaleError as exc:
            return Result("skipped", str(exc))
        except UncertainError as exc:
            store.trace.log("reconcile", detail=str(exc))
            ambiguous = True
        except StoreError as exc:
            return Result("failed", str(exc))
        try:
            if isinstance(a, Restock):
                return verify_order(store, a, orders, identifier, reason)
            result = verify_product(store, a, item, ambiguous, attempt)
            if result:
                return result
        except StoreError as exc:
            return Result("unknown", str(exc))
    raise AssertionError
