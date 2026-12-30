from decimal import Decimal
from time import monotonic, sleep

import httpx
from pydantic import TypeAdapter

from agent.schemas import Event, Metric, Order, Product
from agent.tracing import Trace


class StoreError(Exception):
    pass


class UncertainError(StoreError):
    """A write may have reached the store."""


class Store:
    def __init__(self, http: httpx.Client, trace: Trace):
        self.http = http
        self.trace = trace
        self.deadline = monotonic() + 300

    def wait(self, seconds):
        if not 0 <= seconds < self.deadline - monotonic():
            raise StoreError("request deadline exceeded")
        sleep(seconds)

    def _attempt(self, method, path, params, body):
        try:
            return self.http.request(method, path, params=params, json=body)
        except httpx.TransportError as exc:
            self.trace.log("transport", error=type(exc).__name__)
            if method != "GET":
                raise UncertainError("write transport error") from exc
            return None

    def backoff(self, response, attempt):
        delay = response.headers.get("Retry-After", "") if response is not None else ""
        seconds = float(delay) if delay.isdecimal() else 0.25 * 2**attempt
        self.trace.log("backoff", seconds=seconds)
        self.wait(seconds)

    def request(self, path, contract, *, method="GET", params=None, body=None, recheck=None):
        for attempt in range(3):
            if monotonic() >= self.deadline:
                raise StoreError("deadline exceeded")
            if attempt and recheck:
                recheck()
            self.trace.log(
                "request", method=method, path=path, params=params, body=body, attempt=attempt + 1
            )
            response = self._attempt(method, path, params, body)
            code = response.status_code if response is not None else 0
            self.trace.log("response", code=code)
            if code == 429 or (method == "GET" and (not code or code >= 500)):
                if attempt < 2:
                    self.backoff(response, attempt)
                    continue
                raise StoreError(f"{path} exhausted retries ({code or 'transport'})")
            return self._parse(response, contract, method)
        raise AssertionError

    def _parse(self, response, contract, method):
        if response.status_code >= 500:
            raise UncertainError(f"HTTP {response.status_code}")
        if not response.is_success:
            detail = "validation rejected" if response.status_code == 422 else "request rejected"
            raise StoreError(f"HTTP {response.status_code} {detail}")
        adapter = TypeAdapter(contract)
        try:
            value = adapter.validate_json(response.content)
        except ValueError as exc:
            error = StoreError if method == "GET" else UncertainError
            raise error("invalid response") from exc
        output = adapter.dump_python(value, mode="json")
        # Omit arbitrary store text and the raw daily series.
        if isinstance(value, list) and contract == list[Metric]:
            output = {"rows": len(value), "revenue": sum((m.revenue for m in value), Decimal(0))}
        else:
            output = [
                {
                    k: v
                    for k, v in row.items()
                    if k
                    not in {
                        "name",
                        "category",
                        "actor",
                        "note",
                        "reason",
                        "message",
                        "old_value",
                        "new_value",
                        "created_at",
                    }
                }
                for row in (output if isinstance(output, list) else [output])
            ]
        self.trace.log("output", data=output)
        return value

    def load(self) -> tuple[list[Product], list[Metric], list[Event], list[Order]]:
        return (
            self.request("/products", list[Product]),
            self.request("/metrics", list[Metric]),
            self.request("/change-history", list[Event]),
            self.request("/restock-orders", list[Order]),
        )

    def product(self, key: str) -> Product:
        return self.request(f"/products/{key}", Product)

    def orders(self, key: str) -> list[Order]:
        return self.request("/restock-orders", list[Order], params={"product_id": key})
