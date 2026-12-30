import json

import pytest

from agent.analysis import analyze
from agent.reasoning import candidates, recommend, validate


def test_priority_required(store):
    choices = candidates(analyze(*store.load()))
    row = choices[0].model_dump(mode="json", exclude={"priority"})
    with pytest.raises(ValueError):
        validate(json.dumps({"actions": [row]}), choices)


@pytest.mark.parametrize("mode", ["valid", "invalid", "timeout"])
def test_simulated_sdk(store, monkeypatch, mode, tmp_path):
    from types import SimpleNamespace

    import httpx
    from openai import APITimeoutError
    from openai.resources.chat.completions import Completions

    report = analyze(*store.load())
    monkeypatch.setenv("OPENAI_API_KEY", "sentinel-test-key")
    calls = []

    def create(self, **kwargs):
        calls.append(kwargs)
        if mode == "timeout":
            raise APITimeoutError(request=httpx.Request("POST", "https://example.invalid"))
        facts = json.loads(kwargs["messages"][1]["content"])
        action = facts["choices"][0]["proposal"]
        if mode == "invalid":
            action["product_id"] = "invented"
        msg = SimpleNamespace(content=json.dumps({"actions": [action]}))
        return SimpleNamespace(
            usage=SimpleNamespace(total_tokens=71), choices=[SimpleNamespace(message=msg)]
        )

    monkeypatch.setattr(Completions, "create", create)
    if mode == "valid":
        assert recommend(report, store.trace) == candidates(report)[:1]
        assert store.trace.events[-1]["tokens"] == 71
    else:
        with pytest.raises(ValueError):
            recommend(report, store.trace)
    assert len(calls) == 1
    assert "sentinel-test-key" not in store.trace.save(tmp_path).read_text()
