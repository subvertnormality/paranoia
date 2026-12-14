import json
from pathlib import Path

import pytest

from paranoia_local import server
from paranoia_local.engines import Review


class SpyEngine:
    default_model = "spy-model"

    def __init__(self, name: str = "codex") -> None:
        self.name = name

    def run(self, prompt, cwd, model, effort, web_search, runner=None, timeout=None):
        return Review(text=f"REVIEW via {self.name}", session_ref="s1", raw="")

    def resume(
        self, session_ref, prompt, cwd, model, effort, web_search,
        runner=None, timeout=None, **kwargs,
    ):
        return Review(text="REBUT via " + self.name, session_ref=session_ref, raw="")


@pytest.fixture
def spy_get_engine(monkeypatch):
    requested: list[str] = []

    def fake_get_engine(name: str) -> SpyEngine:
        requested.append(name)
        if name not in ("codex", "claude"):
            raise ValueError(f"unknown engine {name!r}")
        return SpyEngine(name)

    monkeypatch.setattr(server, "get_engine", fake_get_engine)
    return requested


class TestToolListing:
    def test_all_five_tools_present(self) -> None:
        names = {t.name for t in server.TOOLS}
        assert names == {"critique_branch", "critique_plan", "query", "rebut", "arbitrate"}

    def test_arbitrate_requires_its_three_inputs(self) -> None:
        tool = next(t for t in server.TOOLS if t.name == "arbitrate")
        assert set(tool.inputSchema["required"]) == {
            "repo_path", "decision", "stakes"
        }

    def test_arbitrate_exposes_no_single_engine_override(self) -> None:
        """A single engine/model override would degrade arbitration to one vendor, or
        send one vendor's model name to the other CLI."""
        tool = next(t for t in server.TOOLS if t.name == "arbitrate")
        props = tool.inputSchema["properties"]
        assert "engine" not in props and "model" not in props
        assert set(props["models"]["properties"]) == {"codex", "claude"}
        assert props["research"]["default"] is True

    def test_arbitrate_schema_describes_context_as_verbatim_and_advocacy_gated(self) -> None:
        tool = next(t for t in server.TOOLS if t.name == "arbitrate")
        description = tool.inputSchema["properties"]["context"]["description"]
        assert "Preserved byte-for-byte" in description
        assert "attester rejects context advocacy" in description
        assert "exact server-validated field passage" in description
        assert "Neutralized" not in description

    def test_arbitrate_schema_allows_substantive_option_detail_asymmetry(self) -> None:
        tool = next(t for t in server.TOOLS if t.name == "arbitrate")
        statement = tool.inputSchema["properties"]["options"]["items"]["properties"]["statement"]
        assert statement["maxLength"] == 1200
        assert "Substantive detail may differ" in statement["description"]
        assert "2x" not in statement["description"]

    def test_arbitrate_schema_defers_normalized_hint_reason_limit_to_runtime(self) -> None:
        tool = next(t for t in server.TOOLS if t.name == "arbitrate")
        reason = tool.inputSchema["properties"]["files"]["items"]["properties"]["reason"]
        assert "maxLength" not in reason
        assert "surrounding whitespace is removed" in reason["description"]

    def test_critique_branch_requires_repo_path(self) -> None:
        tool = next(t for t in server.TOOLS if t.name == "critique_branch")
        assert "repo_path" in tool.inputSchema["required"]

    def test_review_schemas_explain_default_on_beta_patch_proposals(self) -> None:
        # Beta (docs/beta-tiered-review-plan.md): omission is automatic, not a default.
        for name in ("critique_branch", "critique_plan"):
            tool = next(t for t in server.TOOLS if t.name == name)
            schema = tool.inputSchema["properties"]["propose_patch"]
            description = schema["description"]
            assert "default" not in schema
            assert "BETA default-on" in description
            assert "blocked census or blocked cold final" in description
            assert "NOT-NEEDED" in description
            assert "correction-phase reviews report an inert UNAVAILABLE" in description
            assert "false makes zero proposal calls" in description
            assert "rejects unsupported modes" in description
            assert "qualification harness" not in description
            assert tool.inputSchema["properties"]["review_model_policy"]["enum"] == [
                "tiered", "strongest",
            ]
            assert set(tool.inputSchema["properties"]["effort_by_model"]["properties"]) == {
                "astra", "sol", "fable", "opus",
            }
            assert "BETA (tiered-review-beta-1)" in tool.description

    def test_rebut_requires_session_and_rebuttal(self) -> None:
        tool = next(t for t in server.TOOLS if t.name == "rebut")
        req = tool.inputSchema["required"]
        assert "session_ref" in req and "rebuttal" in req
        deps = tool.inputSchema["dependentRequired"]
        assert deps["lineage"] == ["class_id", "debt_id", "lineage_mode"]
        assert deps["class_id"] == ["lineage", "debt_id", "lineage_mode"]
        assert deps["debt_id"] == ["lineage", "class_id", "lineage_mode"]
        assert deps["lineage_mode"] == ["lineage", "class_id", "debt_id"]


class TestDispatch:
    def test_routes_query(self, repo: Path, tmp_path: Path, spy_get_engine) -> None:
        out = server.dispatch(
            "query",
            {"question": "is it safe?", "repo_path": str(repo)},
            default_engine_name="codex", log_dir=tmp_path, now=lambda: "t",
        )
        assert "REVIEW via codex" in out

    def test_uses_default_engine(self, repo: Path, tmp_path: Path, spy_get_engine) -> None:
        server.dispatch(
            "query", {"question": "q", "repo_path": str(repo)},
            default_engine_name="claude", log_dir=tmp_path, now=lambda: "t",
        )
        assert spy_get_engine == ["claude"]

    def test_per_call_engine_override(self, repo: Path, tmp_path: Path, spy_get_engine) -> None:
        out = server.dispatch(
            "query", {"question": "q", "repo_path": str(repo), "engine": "claude"},
            default_engine_name="codex", log_dir=tmp_path, now=lambda: "t",
        )
        assert spy_get_engine == ["claude"]
        assert "REVIEW via claude" in out

    def test_unknown_tool_returns_error_text(self, tmp_path: Path, spy_get_engine) -> None:
        out = server.dispatch(
            "critique_everything", {}, default_engine_name="codex",
            log_dir=tmp_path, now=lambda: "t",
        )
        assert "[paranoia-local error]" in out
        assert "unknown tool" in out.lower()

    def test_handler_valueerror_becomes_error_text(self, tmp_path: Path, spy_get_engine) -> None:
        # query with no question → handler raises ValueError → dispatch returns error text
        out = server.dispatch(
            "query", {}, default_engine_name="codex", log_dir=tmp_path, now=lambda: "t",
        )
        assert "[paranoia-local error]" in out

    def test_rebut_dispatch_excludes_reused_proposal_author_until_independent_review(
        self, repo: Path, tmp_path: Path, spy_get_engine, monkeypatch,
    ) -> None:
        # The production dispatch also consults its default root. This fixture
        # owns both roots so unrelated operator audits cannot exhaust the scan.
        monkeypatch.setattr(server, "DEFAULT_LOG_DIR", tmp_path / "default")
        author = "proposal-author"
        (tmp_path / "proposal.json").write_text(json.dumps({
            "tool": "critique_branch_patch_proposal",
            "author_session_ref": author, "proposal_session_ref": author,
            "proposal_attempt_ledger": [{
                "role": "patch-proposal", "returncode": 0,
                "session_ref": author,
            }],
        }))
        (tmp_path / "census.json").write_text(json.dumps({
            "tool": "critique_branch", "engine": "codex",
            "error": False, "returncode": 0,
            "session_ref": "review-session",
            "attempt_ledger": [{
                "role": "behaviour", "outcome": "completed", "returncode": 0,
                "session_ref": author, "engine": "codex",
            }],
        }))
        arguments = {
            "repo_path": str(repo), "session_ref": author,
            "rebuttal": "The finding is incorrect.",
        }
        refused = server.dispatch(
            "rebut", arguments, default_engine_name="claude",
            log_dir=tmp_path, now=lambda: "t",
        )
        assert "proposal-only" in refused
        assert spy_get_engine == []

        explicitly_refused = server.dispatch(
            "rebut", {**arguments, "engine": "codex"},
            default_engine_name="claude", log_dir=tmp_path, now=lambda: "t-explicit",
        )
        assert "proposal-only" in explicitly_refused
        assert spy_get_engine == []

        (tmp_path / "stale-rebut.json").write_text(json.dumps({
            "tool": "rebut", "engine": "codex", "error": False,
            "returncode": 0, "session_ref": author,
        }))
        still_refused = server.dispatch(
            "rebut", arguments, default_engine_name="claude",
            log_dir=tmp_path, now=lambda: "t-promoted",
        )
        assert "proposal-only" in still_refused
        assert spy_get_engine == []

        # A runner trace is the durable fallback when the supplemental receipt
        # could not be written or the provider returned a different/no handle.
        (tmp_path / "proposal.json").unlink()
        (tmp_path / "proposal-run.json").write_text(json.dumps({
            "tool": "run", "attempts": [{
                "role": "patch-proposal", "provider_outcome": "completed",
                "returncode": 0, "requested_session": author,
                "session_ref": "different-proposal-session", "engine": "codex",
            }],
        }))
        for explicit in (None, "codex"):
            fallback_refused = server.dispatch(
                "rebut", {**arguments, "engine": explicit} if explicit else arguments,
                default_engine_name="claude", log_dir=tmp_path,
                now=lambda: "t-run-fallback",
            )
            assert "proposal-only" in fallback_refused
        assert spy_get_engine == []

        (tmp_path / "independent.json").write_text(json.dumps({
            "tool": "query", "engine": "codex", "error": False,
            "returncode": 0, "session_ref": author,
        }))
        accepted = server.dispatch(
            "rebut", arguments, default_engine_name="claude",
            log_dir=tmp_path, now=lambda: "t2",
        )
        assert "REBUT via codex" in accepted
        assert spy_get_engine == ["codex"]

    def test_bad_engine_name_returns_error_text(self, repo: Path, tmp_path: Path, spy_get_engine) -> None:
        out = server.dispatch(
            "query", {"question": "q", "repo_path": str(repo), "engine": "gemini"},
            default_engine_name="codex", log_dir=tmp_path, now=lambda: "t",
        )
        assert "[paranoia-local error]" in out


class TestBuildServer:
    def test_builds_named_server(self) -> None:
        srv = server.build_server(default_engine_name="codex")
        assert srv.name == "paranoia-local"


def test_review_workflow_is_discoverable_with_and_without_initialization():
    srv = server.build_server(default_engine_name="claude")
    descriptions = {tool.name: tool.description for tool in server.TOOLS}
    views = [descriptions["critique_plan"] + descriptions["critique_branch"]]
    options = srv.create_initialization_options()
    if hasattr(options, "instructions"):
        assert options.instructions
        views.append(options.instructions)
    for surface in [views[-1], descriptions["critique_plan"], descriptions["critique_branch"]]:
        assert "only when requested or already authorized for this task" in surface
    for view in views:
        for cue in ("critique_plan", "critique_branch", "independent checks",
                    "passing control", "needs no plan", "include_uncommitted: true",
                    "defer committed review", "round 1", "Candidate:",
                    "outcome PASS", "Review alone grants no edits", "required final",
                    "one-shot", "docs/llm-reference.md"):
            assert cue in view
    assert "REVIEW-PAUSED" in server._CALLER_GUIDANCE
    assert "CHECKPOINT DUE" in server._CALLER_GUIDANCE


def test_arbitration_mode_schema_matrix():
    import jsonschema
    schema = next(t.inputSchema for t in server.TOOLS if t.name == "arbitrate")
    validator = jsonschema.Draft202012Validator(schema)
    from paranoia_local import arbitrate_handler
    assert set(schema["properties"]) == arbitrate_handler.OPEN_ARGUMENTS
    for typo in ({"optons": []}, {"closed_option": True}):
        assert not validator.is_valid(dict(repo_path="/repo", decision="Choose", stakes="test", **typo))
    for closed in ("omitted", False, True, None, 1, "false"):
        for count in range(-1, 6):
            args = dict(repo_path="/tmp/repo", decision="Choose.", stakes="unstated")
            if closed != "omitted":
                args["closed_options"] = closed
            if count >= 0:
                args["options"] = [dict(id=f"opt-{i}", statement=f"Use {i}.") for i in range(count)]
            assert validator.is_valid(args) == (
                (closed == "omitted" or closed is False) and count <= 4
                or closed is True and 2 <= count <= 4
            )


def test_open_model_overrides_are_cli_values():
    import jsonschema
    schema = next(t.inputSchema for t in server.TOOLS if t.name == "arbitrate")
    validator = jsonschema.Draft202012Validator(schema)
    args = dict(repo_path="/tmp/repo", decision="Choose.", stakes="unstated")
    assert not validator.is_valid({**args, "options": [{"id": "x\n", "statement": "One."}]})
    for model in ["bad\u200bmodel", "--help", "-p", " -x", "a\0b", "", "x"*1025, None]:
        for fields in ({"cleaner_model": model}, {"models": {"codex": model}},
                       {"models": {"claude": model}}):
            assert not validator.is_valid({**args, **fields})
