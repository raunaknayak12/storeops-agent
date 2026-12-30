import json
import os
import socket
import subprocess
import sys
import time

import httpx
import pytest


@pytest.fixture(scope="module")
def server():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with (
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "store_api.app:app",
                "--port",
                str(port),
                "--log-level",
                "error",
            ]
        ) as proc,
        httpx.Client(base_url=url, trust_env=False) as client,
    ):
        try:
            for _ in range(100):
                try:
                    if client.get("/health").is_success:
                        break
                except httpx.TransportError:
                    time.sleep(0.1)
            else:
                pytest.fail("store startup failed")
            yield client
        finally:
            proc.terminate()
            proc.wait(timeout=10)


@pytest.fixture
def journey(server, tmp_path):
    server.post("/admin/reset").raise_for_status()

    def run(answers, flags=("--simulate",), failure=False):
        if failure:
            server.post(
                "/admin/faults", json={"silent_price_fail_mode": "always"}
            ).raise_for_status()
        before = server.get("/products").json(), server.get("/restock-orders").json()
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "agent.cli",
                "--url",
                str(server.base_url),
                "--trace-dir",
                str(tmp_path),
                *flags,
            ],
            input=answers,
            capture_output=True,
            check=False,
            text=True,
            timeout=45,
            env={**os.environ, "OPENAI_API_KEY": "", "GEMINI_API_KEY": "", "PYTHONUTF8": "1"},
        )
        assert result.returncode == (1 if failure else 0), result.stderr + result.stdout
        server.post("/admin/faults", json={"rate_limit_every": 0}).raise_for_status()
        after = server.get("/products").json(), server.get("/restock-orders").json()
        (path,) = tmp_path.glob("*.json")
        events = json.loads(path.read_text())["events"]
        assert events[-1]["event"] == "summary" and str(path) in result.stdout
        assert "18.81%" in result.stdout and "SKU-019" in result.stdout
        if "--simulate" in flags:
            assert "simulated" in result.stdout
        return result.stdout, events, before, after

    yield run
    server.post("/admin/reset").raise_for_status()


@pytest.mark.parametrize(
    "flags,answers,label",
    [
        (("--simulate", "--dry-run"), "y\n" * 3, "dry run"),
        (("--simulate",), "n\n" * 3, "declined"),
        ((), "y\n" * 3, "analysis only"),
    ],
)
def test_no_writes(journey, flags, answers, label):
    out, events, before, after = journey(answers, flags)
    assert before == after and label in out
    assert all(e.get("method", "GET") == "GET" for e in events)


@pytest.mark.parametrize("failure", [False, True])
def test_price(journey, failure):
    out, events, _, after = journey("y\nn\nn\n", failure=failure)
    assert after[0][0]["price"] == (139 if failure else 99)
    assert len([e for e in events if e.get("method") == "PATCH" and e["attempt"] == 1]) == 2
    assert ("failed" if failure else "verified") in out
    assert events[-1]["counts"]["verified"] == int(not failure)


def test_visibility(journey):
    out, events, _, after = journey("n\ny\nn\n")
    assert after[0][13]["status"] == "active" and "verified" in out
    assert events[-1]["counts"]["verified"] == 1


def test_mixed(journey):
    out, events, before, after = journey("y\nn\ny\n")
    assert after[0][0]["price"] == 99 and after[0][13]["status"] == "hidden"
    assert after[1][:-1] == before[1] and after[1][-1]["product_id"] == "SKU-008"
    assert [e["approved"] for e in events if e["event"] == "approval"] == [True, False, True]
    assert events[-1]["counts"]["verified"] == 2 and "declined" in out


def test_retry_visible(journey):
    out, events, _, _ = journey("yes\nno\nno\n")
    assert "unchanged at 139" in out and "retry" in out
    assert any(e["event"] == "silent_failure" for e in events)
