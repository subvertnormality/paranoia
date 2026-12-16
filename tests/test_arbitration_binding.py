"""Arbitration routing, provider boundaries and decision parity."""
import json
from pathlib import Path

import pytest

from paranoia_local import arbitrate_handler as ah, arbitration_research as ar
from paranoia_local import engines as eng, external_sources as es

from .conftest import commit_all
from .test_arbitrate_handler import (
    Agent, BASE, ENGINES, ScriptedResearchEngine, open_agent, trailer_field,
)

QUOTE = "All writes are safe except bulk requests."
DISCOVERY = ar.DISCOVERY_MARKER + "\n" + json.dumps({"claims": [{
    "kind": "behavior", "proposition": "Bulk writes are excluded from the safety guarantee.",
    "candidate": {"url": "https://docs.example.com/api", "title": "API",
                  "publisher": "Example", "source_kind": "primary",
                  "authority_basis": "Example defines its API", "relation": "supports_claim"},
}]})
BINDING = ar.BINDING_MARKER + "\n" + json.dumps({"bindings": [{
    "claim_index": 0, "usable": True, "location": "API", "passage": QUOTE, "reason": None,
}]})


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(ah, "_preflight", lambda engines: None)
    monkeypatch.setattr(eng, "require_evidence_profile", lambda engine: "test")
    monkeypatch.setattr(es, "capture_all", lambda candidates, **kw: [
        es.Capture(c, c.url, 200, "text/plain", "a"*64, "b"*64, QUOTE) for c in candidates
    ])


class Recorder(ScriptedResearchEngine):
    def __init__(self, name, *rows):
        super().__init__(name, [eng.Review(text, ref, text) for text, ref in rows])
        self.calls = []

    def run(self, prompt, cwd, model, effort, web, **kw):
        self.calls.append((None, model, effort, web, prompt))
        return super().run(**kw)

    def resume(self, ref, prompt, cwd, model, effort, web, **kw):
        self.calls.append((ref, model, effort, web, prompt))
        return super().resume(**kw)


def lane(engine, policy):
    packet = ah.Packet("Choose.", "Local.", "", [], {"a": "A", "b": "B"}, "skipped", "skipped")
    return ah._research_one(engine=engine, model="chosen", effort="low", packet=packet,
                            options=("A", "B"), forbidden=(), binding_policy=policy)


@pytest.mark.parametrize("vendor", ["codex", "claude"])
@pytest.mark.parametrize("policy", ["economy", "fresh", "balanced", "session"])
def test_repair_routes(vendor, policy, tmp_path):
    ref = "original" if policy == "session" else None
    engine = Recorder(vendor, (DISCOVERY, "original"), ("invalid", ref or "worker"),
                      (BINDING, ref or "repair"))
    result = lane(engine, policy)
    expected = {
        "economy": ("gpt-6.1-terra" if vendor == "codex" else "sonnet", "medium"),
        "balanced": ("gpt-6.2-sol" if vendor == "codex" else "claude-opus-5-5", "high"),
    }.get(policy, ("chosen", "low"))
    assert [call[:4] for call in engine.calls] == [
        (None, "chosen", "low", True), (ref, *expected, False), (ref, "chosen", "low", False)]
    for call, attempt in zip(engine.calls, result.attempts, strict=True):
        assert call[:3] == (attempt["intended_session_ref"], attempt["model"], attempt["effort"])
    correction = engine.calls[2][-1]
    assert result.attempts[1]["error"] in correction
    assert (QUOTE in correction) == (ref is None)
    initial = engine.calls[1][-1]
    assert "Keep material qualifications and exceptions" in initial
    if ref is None:
        packet = initial.split("===== TASK INPUT =====", 1)[1]
        assert correction.split("===== TASK INPUT =====", 1)[1] == packet
        assert QUOTE in json.loads(packet)["rows"][0]["capture"]["line_numbered_text"]
    binder = eng.get_engine(vendor).for_role(eng.ROLE_BINDING)
    args = (tmp_path, expected[0], expected[1], False)
    argv = binder.build_resume_argv(ref, *args) if ref else binder.build_argv(*args)
    if vendor == "codex":
        assert 'web_search="disabled"' in argv
        assert argv[argv.index("features.view_image=false")-1] == "-c"
        for feature in ("shell_tool", "unified_exec"):
            assert argv[argv.index(feature)-1] == "--disable"
    else:
        assert argv[argv.index("--tools")+1] == ""


@pytest.mark.parametrize("kind", ["command_execution", "collab_tool_call", "mcp_tool_call", "web_search"])
def test_codex_binding_rejects_activity_even_after_success(kind):
    raw = "\n".join(json.dumps(row) for row in [
        {"type": "thread.started", "thread_id": "s"},
        {"type": "item.started", "item": {"type": kind}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": BINDING}},
        {"type": "turn.completed"},
    ])
    engine = eng.get_engine("codex")
    assert not engine.for_role(eng.ROLE_DISCOVERY).parse_output(raw).error
    result = engine.for_role(eng.ROLE_BINDING).parse_output(raw)
    assert result.error and "activity" in result.failure_detail and result.raw == raw


def test_binding_quota_recovery():
    engine = Recorder("claude", (DISCOVERY, "original"))
    engine.reviews.append(eng.Review("You've reached your Sonnet limit", None, "raw",
                                     error=True, returncode=1))
    with pytest.raises(ah.ResearchFailure, match="binding_policy='fresh'") as failed:
        lane(engine, "economy")
    assert failed.value.record["calls"] == 2
    assert failed.value.record["attempts"][-1]["model"] == "sonnet"


@pytest.mark.parametrize("policy,rows", [
    ("economy", [(BINDING, None)]), ("economy", [(BINDING, "original")]),
    ("economy", [("invalid", "worker"), (BINDING, "worker")]),
    ("session", [(BINDING, "different")]),
])
def test_protocol_failure_stops(policy, rows):
    engine = Recorder("codex", (DISCOVERY, "original"), *rows)
    with pytest.raises(ah.ResearchFailure) as failed:
        lane(engine, policy)
    assert failed.value.record["kind"] == "protocol"
    assert failed.value.record["calls"] == len(rows) + 1


@pytest.mark.parametrize("closed", [False, True])
def test_public_routes_preserve_voting(repo, tmp_path, closed):
    (repo / "other.py").write_text("A = 1\nB = 2\nC = 3\n")
    commit_all(repo, "other")
    request = dict(BASE, repo_path=str(repo), order_seed="fixed", clean=False, research=True,
                   closed_options=closed, models={"codex": "alpha", "claude": "beta"})
    def unexpected(**kw):
        pytest.fail("provider called on invalid input")
    assert "binding_policy" in ah.arbitrate(dict(request, binding_policy="bad"), engines=ENGINES,
        log_dir=tmp_path, run_agent=unexpected, run_research=unexpected)
    snapshots = []
    for policy in ("session", "economy"):
        if policy == "session":
            request["binding_policy"] = policy
        else:
            del request["binding_policy"]
        def researcher(**kw):
            name = kw["engine"].name
            ref = "original" if policy == "session" else "worker"
            engine = Recorder(name, (DISCOVERY, "original"), (BINDING, ref))
            result = ah._research_one(**{**kw, "engine": engine})
            assert engine.calls[0][1] == request["models"][name]
            assert result.attempts[1]["binding_policy"] == policy
            return result
        agent = Agent(lambda e, r: "opt-float" if e == "codex" and r == 1 else "opt-decimal",
                      extra={(e, r): {"decisive": "app.py:4" if (e == "codex") == (r == 1)
                                      else "other.py:3"} for e in request["models"] for r in (1, 2)})
        report = ah.arbitrate(request, engines=ENGINES, log_dir=tmp_path / policy,
                              run_research=researcher, run_agent=open_agent(agent, []))
        audit = json.loads(Path(trailer_field(report, "AUDIT")).read_text())
        assert audit["selected"] == "opt-decimal" and len(audit["rounds"]) == 2, report[:550]
        assert all(c["model"] == request["models"][c["engine"]] and not c["web_search"]
                   and QUOTE in c["body"] for c in agent.calls)
        snapshots.append([(r[e]["prompt"], r[e]["selected"]) for r in audit["rounds"]
                          for e in request["models"]])
    assert snapshots[0] == snapshots[1]
