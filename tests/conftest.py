import pytest
from fastapi.testclient import TestClient

from store_api.app import create_app


@pytest.fixture
def api():
    with TestClient(create_app()) as client:
        client.post("/admin/reset").raise_for_status()
        client.post("/admin/faults", json={"rate_limit_every": 0}).raise_for_status()
        yield client
        client.post("/admin/reset").raise_for_status()


@pytest.fixture
def store(api):
    from agent.client import Store
    from agent.tracing import Trace

    return Store(api, Trace())
