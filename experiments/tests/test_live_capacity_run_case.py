"""Hermetic offline contract tests for ``run_live_capacity.run_case``.

``one_request`` is replaced with an in-memory async stub, so no endpoint is
contacted and no case from ``main()`` is constructed. Importing the module is
safe: ``main()`` sits behind an ``if __name__ == "__main__"`` guard.
"""
from __future__ import annotations

import asyncio

import pytest

from experiments import run_live_capacity


def _stub_one_request(monkeypatch, outcomes):
    """Return a call recorder; preload one canned result/exception per prompt."""
    calls = []

    async def fake_one_request(model, prompt, max_tokens, timeout_s):
        index = len(calls)
        calls.append((model, prompt, max_tokens, timeout_s))
        outcome = outcomes[index]
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(run_live_capacity, "one_request", fake_one_request)
    return calls


@pytest.mark.asyncio
async def test_run_case_keeps_successes_and_normalizes_failures(monkeypatch):
    success = {
        "model": "lfm",
        "prompt": "p1",
        "content": "answer",
        "usable": True,
        "error": None,
    }
    calls = _stub_one_request(monkeypatch, [success, ValueError("boom")])

    result = await run_live_capacity.run_case("lfm-x2", "lfm", ["p1", "p2"], 128, 60.0)

    assert set(result) == {"case", "model", "n", "wall_s", "results"}
    assert result["case"] == "lfm-x2"
    assert result["model"] == "lfm"
    assert result["n"] == 2
    assert isinstance(result["wall_s"], float) and result["wall_s"] >= 0.0
    assert result["results"][0] is success
    assert result["results"][1] == {
        "model": "lfm",
        "error": "ValueError: boom",
        "usable": False,
    }
    assert calls == [("lfm", "p1", 128, 60.0), ("lfm", "p2", 128, 60.0)]


@pytest.mark.asyncio
async def test_run_case_with_no_prompts_makes_no_requests(monkeypatch):
    calls = _stub_one_request(monkeypatch, [])

    result = await run_live_capacity.run_case("empty", "ling", [], 256, 30.0)

    assert set(result) == {"case", "model", "n", "wall_s", "results"}
    assert result["case"] == "empty"
    assert result["model"] == "ling"
    assert result["n"] == 0
    assert result["results"] == []
    assert isinstance(result["wall_s"], float) and result["wall_s"] >= 0.0
    assert calls == []


@pytest.mark.asyncio
async def test_run_case_wait_for_timeout_is_fail_closed(monkeypatch):
    async def slow_one_request(model, prompt, max_tokens, timeout_s):
        await asyncio.sleep(0.05)
        return {"model": model, "prompt": prompt, "content": "late", "usable": True}

    monkeypatch.setattr(run_live_capacity, "one_request", slow_one_request)

    result = await run_live_capacity.run_case("timeout", "ling", ["p1"], 256, 0.01)

    assert result["n"] == 1
    assert result["results"][0]["model"] == "ling"
    assert result["results"][0]["error"].startswith("TimeoutError:")
    assert result["results"][0]["usable"] is False
