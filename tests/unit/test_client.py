import httpx
import pytest


@pytest.mark.parametrize("code,count", [(429, 3), (503, 3), (422, 1)])
def test_budget(code, count, monkeypatch):
    from agent.client import Store, StoreError
    from agent.tracing import Trace

    monkeypatch.setattr("agent.client.sleep", lambda _: None)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(code, json={"detail": "invalid"})

    with (
        httpx.Client(base_url="http://test", transport=httpx.MockTransport(handler)) as client,
        pytest.raises(StoreError),
    ):
        Store(client, Trace()).orders("X")
    assert len(calls) == count


def test_deadline(store):
    from agent.client import StoreError

    store.deadline = 0
    with pytest.raises(StoreError):
        store.orders("X")
