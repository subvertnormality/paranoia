import json
from dataclasses import replace

import pytest

from paranoia_local import handlers as h, server
from tests.test_issue150 import Provider, capture_fixture, fixture, public


@pytest.mark.parametrize("engine,policy,worker,effort", [
    ("codex", None, "gpt-6.1-terra", "medium"),
    ("claude", None, "sonnet", "medium"),
    ("codex", "fresh", "test", "high"),
    ("codex", "balanced", "gpt-6.2-sol", "high"),
    ("codex", "economy", "gpt-6.1-terra", "medium"),
    ("claude", "balanced", "claude-opus-5-6", "high"),
    ("claude", "economy", "sonnet", "medium"),
])
@pytest.mark.parametrize("invalid", [False, True])
def test_public_route(repo, tmp_path, monkeypatch, engine, policy, worker, effort, invalid):
    plan, claims, texts = fixture(count=2, expanded=1)
    capture_fixture(monkeypatch, texts)
    shared = dict(plan=plan, claims=claims, binding_options={"binding_policy": policy} if policy else {})
    monkeypatch.setattr(Provider, "name", engine)
    calls = []
    original = Provider.run

    def run(self, prompt, cwd, model, level, web, **kwargs):
        calls.append((self.role, model, level, web))
        reply = original(self, prompt, cwd, model, level, web, **kwargs)
        if self.role == h.eng.ROLE_BINDING:
            assert cwd != repo and not web
            return replace(reply, session_ref=f"batch-{len(calls)}",
                           text="invalid" if invalid and model == worker and
                           "Previous binding rejected" not in prompt else reply.text)
        return reply

    monkeypatch.setattr(Provider, "run", run)
    _, state, audit = public(monkeypatch, repo, tmp_path, shared)
    assert state["debt"] is None
    assert all(h.pc._captured_support(row) for row in state["claims"].values())
    assert calls[0] == (h.eng.ROLE_DISCOVERY, "test", "high", True)
    expected = [(h.eng.ROLE_BINDING, worker, effort, False)]
    if invalid:
        expected.append((h.eng.ROLE_BINDING, "test", "high", False))
    assert calls[1:-2] == expected * 2
    assert calls[-2:] == [(h.eng.ROLE_TEXT, "test", "high", False)] * 2
    ledger = audit["attempt_ledger"]
    first = [r for r in ledger if r["role"] == "claim-binding"]
    assert [(r["model"], r["effort"]) for r in first] == [(worker, effort)] * 2
    retries = [r for r in ledger if r["role"] == "claim-binding-validation-retry"]
    assert [r["model"] for r in retries] == (["test"] * 2 if invalid else [])
    assert not shared.get("resumed")
    if invalid:
        prompts = [p for role, p, _ in shared["calls"] if role == h.eng.ROLE_BINDING]
        assert all("expected exactly one" in p and "binding_target" in p for p in prompts[1::2])


def test_worker_cannot_reuse_discovery_session(repo, tmp_path, monkeypatch):
    plan, claims, texts = fixture(count=1, expanded=0)
    capture_fixture(monkeypatch, texts)
    _, state, audit = public(monkeypatch, repo, tmp_path, dict(
        plan=plan, claims=claims, binding_options={"binding_policy": "economy"}))
    assert "reused" in state["debt"]["reason"]
    assert audit["attempt_ledger"][1]["outcome"] == "validation-invalid"


@pytest.mark.parametrize("failure", ["omitted", "rejected", "execution"])
def test_worker_cannot_clear_unsupported_claim(repo, tmp_path, monkeypatch, failure):
    plan, claims, texts = fixture(count=1, expanded=0)
    capture_fixture(monkeypatch, texts)
    original = Provider.run

    def run(self, *args, **kwargs):
        reply = original(self, *args, **kwargs)
        if self.role == h.eng.ROLE_BINDING:
            if failure == "execution":
                return replace(reply, error=True, returncode=1)
            if failure == "omitted":
                reply = replace(reply, text=h.PLAN_BINDING_MARKER + '\n{"bindings":[]}')
            return replace(reply, session_ref="isolated")
        if self.role == h.eng.ROLE_TEXT:
            marker, body = reply.text.split("\n", 1)
            parsed = json.loads(body)
            parsed["attestations"][0]["passage_entailment"] = False
            return replace(reply, text=marker + "\n" + json.dumps(parsed))
        return reply

    monkeypatch.setattr(Provider, "run", run)
    shared = dict(plan=plan, claims=claims, binding_options={"binding_policy": "economy"})
    _, state, audit = public(monkeypatch, repo, tmp_path, shared)
    assert h.pc.is_blocked(state)
    assert not shared.get("resumed")
    assert audit["claim_model_calls"] == (3 if failure == "rejected" else 2)


def test_policy_is_explicit_for_plan_and_arbitration(repo, tmp_path):
    schemas = {tool.name: tool.inputSchema["properties"] for tool in server.TOOLS}
    assert schemas["critique_plan"]["binding_policy"]["enum"] == [
        "session", "fresh", "balanced", "economy"]
    assert schemas["arbitrate"]["binding_policy"]["default"] == "economy"
    assert schemas["arbitrate"]["binding_policy"]["enum"] == schemas["critique_plan"]["binding_policy"]["enum"]
    assert all("binding_policy" not in schema for name, schema in schemas.items()
               if name not in ("critique_plan", "arbitrate"))
    for policy in ("invalid", "economy"):
        with pytest.raises(ValueError, match="binding"):
            h.critique_plan(dict(repo_path=str(repo), plan_text="Plan", binding_policy=policy,
                                 claim_verification=False), engine=h.eng.CodexEngine(),
                            log_dir=tmp_path / "logs")
