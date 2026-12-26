"""Replay retained live evidence; historical provider exchanges remain immutable."""
import hashlib
import ast
import json
from pathlib import Path
import subprocess

import pytest

from paranoia_local import proposal_disposition as pd

ROOT = Path(__file__).resolve().parents[1]


# The issue 139 receipt exercised branch proposals. These top-level nodes belong
# exclusively to plan claim verification and its verified-plan timing envelope.
_PLAN_CLAIM_NODES = {
    "critique_plan", "_verify_plan_claims", "_CapturedClaimEngine", "_EvidencePhaseReview",
    "_claim_session_issue", "_mark_claim_validation_invalid",
    "_ValidationReview",
    "_plan_evidence_batch_limit", "_plan_capture_reserve",
    "PLAN_SOURCES_PER_CAPTURE_RESERVE", "MIN_PLAN_EVIDENCE_BATCHES",
    "PLAN_CLAIMS_PER_EVIDENCE_BATCH", "PLAN_EVIDENCE_VALIDATION_CORRECTIONS",
    "MAX_PLAN_CAPTURE_SOURCES", "MAX_PLAN_BINDING_BATCHES", "MAX_PLAN_ATTESTATION_BATCHES",
    "MAX_PLAN_EVIDENCE_MODEL_CALLS", "PLAN_EVIDENCE_MAX_NON_MODEL_RESERVE_SEC",
    "PLAN_EVIDENCE_REQUIRED_WORK_SEC", "PLAN_EVIDENCE_TOTAL_TIMEOUT_SEC",
    "PLAN_REVIEW_CLIENT_MARGIN_SEC", "PLAN_REVIEW_CLIENT_TIMEOUT_SEC",
}


def _branch_proposal_handler_ast(raw):
    tree = ast.parse(raw)
    kept = []
    for node in tree.body:
        name = None
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
            name = node.name
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                name = target.id
        if name not in _PLAN_CLAIM_NODES:
            kept.append(node)
    tree.body = kept
    return ast.dump(tree, include_attributes=False)


def _before_outcome_review(root):
    """Pin both sides of the exact review changes before replaying the older receipt.

    The native run cannot qualify new reviewer behaviour. Keep the previous
    proposal-route checks against their original inputs and reject any drift
    in the current files, including unrelated edits inside changed functions.
    Any edit to these five files needs review and a refreshed combined digest.
    This checks the exact before/after bytes, not current proposal behaviour.
    """
    base = "ca0649fbd3a3c69cb8d4eb0c702a7c45651c7655"
    historical = {}
    binding = hashlib.sha256()
    for name in ("handlers.py", "server.py", "patch_proposals.py", "review_census.py", "prompts.py"):
        path = f"src/paranoia_local/{name}"
        historical[path] = subprocess.check_output(["git", "show", f"{base}:{path}"], cwd=root)
        binding.update(hashlib.sha256(historical[path]).digest())
        binding.update(hashlib.sha256((root / path).read_bytes()).digest())
    assert binding.hexdigest() == "64bc09d74bbdfeb71cdbdae53ffaa26df62eb2467140c53bb237092099ab6cfb"
    return historical


def _historical_census_consolidation_source(source):
    text = source.decode("utf-8")
    helpers = [
        node for node in ast.parse(text).body
        if isinstance(node, ast.FunctionDef) and node.name == "_census_source_coverage"
    ]
    assert len(helpers) == 1
    helper = ast.get_source_segment(text, helpers[0])
    # The retained proposal run predates the source checklist. Reverse its exact
    # wiring while preserving every other branch handler node in the comparison.
    changes = (
        (helper + "\n\n\ndef _staged_call(", "def _staged_call("),
        (
            "        sources = census.CensusSources.capture(manifests)\n"
            '        source_coverage = "\\n\\n" + _census_source_coverage(sources.source_ids)\n',
            "        sources = census.CensusSources.capture(manifests)\n",
        ),
        (
            'prior_concessions=prior_concessions)}"\n'
            '                f"{source_coverage}",\n'
            '                consolidation_body,',
            'prior_concessions=prior_concessions)}",\n'
            '                consolidation_body,',
        ),
        (
            'prompts.staged_consolidation_instructions(mode, plan_contract=plan_contract)\n'
            '                    + source_coverage\n',
            'prompts.staged_consolidation_instructions(mode, plan_contract=plan_contract)\n',
        ),
        (
            "                maximum=min(\n"
            "                    rc.MAX_STAGED_PROMPT_CHARS,\n"
            "                    rc.MAX_CONSOLIDATION_PROMPT_CHARS + len(source_coverage),\n"
            "                ),",
            "                maximum=rc.MAX_CONSOLIDATION_PROMPT_CHARS,",
        ),
    )
    for current, historical in changes:
        assert text.count(current) == 1
        text = text.replace(current, historical, 1)
    return text.encode("utf-8")


def _historical_codex_no_web_source(source):
    text = source.decode("utf-8")
    classes = [node for node in ast.parse(text).body
               if isinstance(node, ast.ClassDef) and node.name == "CodexEngine"]
    assert len(classes) == 1
    names = {"build_argv", "build_resume_argv"}
    methods = [node for node in classes[0].body
               if isinstance(node, ast.FunctionDef) and node.name in names]
    assert len(methods) == 2 and {node.name for node in methods} == names
    segments = {node.name: ast.get_source_segment(text, node) for node in methods}
    disabled = '        else:\n            argv += ["-c", \'web_search="disabled"\']\n'
    for name, segment in segments.items():
        suffix = '        argv.append("-")'
        if name == "build_argv":
            suffix += '  # read prompt from stdin'
        current = ('        if web_search:\n'
                   '            argv += ["-c", "tools.web_search=true"]\n'
                   + disabled + suffix)
        assert segment.count(current) == 1, name
        assert text.count(segment) == 1, name
        historical = segment.replace(current, current.replace(disabled, "", 1), 1)
        text = text.replace(segment, historical, 1)
    return text.encode("utf-8")


@pytest.mark.parametrize("name", ["build_argv", "build_resume_argv"])
def test_no_web_history_projection_rejects_relocated_branch(name):
    source = (ROOT / "src/paranoia_local/engines.py").read_text()
    cls = next(node for node in ast.parse(source).body
               if isinstance(node, ast.ClassDef) and node.name == "CodexEngine")
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == name)
    segment = ast.get_source_segment(source, method)
    disabled = '        else:\n            argv += ["-c", \'web_search="disabled"\']\n'
    assert segment.count(disabled) == 1
    moved = segment.replace(disabled, "", 1).replace('        argv = [', disabled + '        argv = [', 1)
    with pytest.raises(AssertionError):
        _historical_codex_no_web_source(source.replace(segment, moved, 1).encode("utf-8"))

@pytest.mark.parametrize("name,current", [
    ("proposal_disposition_acceptance_2026-10-01.json", False),
    ("proposal_disposition_acceptance_2026-10-01-integration.json", False),
    ("proposal_disposition_acceptance_2026-10-01-delivery.json", False),
    ("lfs_proposal_acceptance_2026-10-01.json", False),
    ("lfs_proposal_acceptance_2026-10-01-delivery.json", True),
])
def test_native_proposal_disposition_acceptance(name, current):
    record = json.loads((ROOT / "docs" / name).read_text(encoding="utf-8"))
    expected_kind = ("issue139-native-lfs-proposal" if name.startswith("lfs_")
                     else "issue138-native-proposal-disposition")
    assert record["kind"] == expected_kind
    assert record["outcome"] == "passed"
    revision = record["source"]["revision"]
    runner = "scripts/run_proposal_disposition_acceptance.py"
    def blob(path):
        return subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=ROOT)
    assert hashlib.sha256(blob(runner)).hexdigest() == record["runner_sha256"]
    for path, digest in record["source"]["files"].items():
        assert hashlib.sha256(blob(path)).hexdigest() == digest
    # Bind the critical route while preserving the trace's historical model.
    # Default model and effort, their descriptions, and exact no-web flag additions may differ.
    # Reversals bind each original command builder. Arbitration-only instruction
    # constants are outside this proposal route; all other prompt AST stays exact.
    # The retained run does not qualify these later changes as new native evidence.
    if current:
        historical = _before_outcome_review(ROOT)
        for path in ("handlers.py", "class_closure.py", "proposal_disposition.py", "server.py",
                     "patch_proposals.py", "engines.py", "review_census.py", "prompts.py",
                     "proposal_checkout.py"):
            relative = f"src/paranoia_local/{path}"
            source = historical[relative] if relative in historical else (ROOT / relative).read_bytes()
            if path == "class_closure.py":
                # The older proposal run predates the shared literal-key boundary.
                start = source.index(b"    # State files also participate")
                stop = source.index(b"    d = lineage_dir(root)", start)
                assert hashlib.sha256(source[start:stop]).hexdigest() == "4ee7c3b3d9a2d5dcc132bceae3c0a840c119b0f5ee3f7444be12e254f700a881"
                source = source[:start] + source[stop:]
                # Reconstruct only the two class instructions and their docstring.
                source = source.replace(
                    b"Report all severities every round. If a ",
                    b"The ROUND severity floor does not apply to them. If a ",
                ).replace(
                    b"Report all severities every round. Where ",
                    b"The ROUND severity floor does not apply to any entry here, and where ",
                ).replace(
                    b"reporting at every\n    severity and precedence",
                    b"exemption from the\n    round floor and precedence",
                )
            if path == "handlers.py":
                source = _historical_census_consolidation_source(source)
                assert _branch_proposal_handler_ast(source) == _branch_proposal_handler_ast(blob(relative))
                continue
            if path == "engines.py":
                source = source.replace(b"Claude creator/research/decider", b"Claude research/decider", 1)
                source = source.replace(
                    b'default_model = "claude-fable-5-2"',
                    b'default_model = "claude-fable-5-1"',
                    1,
                )
                source = source.replace(
                    b'default_model = "gpt-6.3-astra"',
                    b'default_model = "gpt-6-astra"',
                    1,
                ).replace(b'ATTESTER_MODEL = "gpt-6.3-astra"', b'ATTESTER_MODEL = "gpt-6-astra"', 1)
                source = source.replace(b'correction_model = "gpt-6.2-sol"', b'correction_model = "gpt-6.1-sol"', 1)
                for current, frozen in (
                    (b'correction_model = "claude-opus-5-6"', b'correction_model = "claude-opus-5-5"'),
                    (b'CLEANER_MODEL = "claude-opus-5-6"', b'CLEANER_MODEL = "claude-opus-5"'),
                    (b"For Fable exhaustion, claude-opus-5-6 is", b"For Fable exhaustion, claude-opus-5 is"),
                ):
                    assert source.count(current) == 1
                    source = source.replace(current, frozen, 1)
                source = source.replace(
                    b'# `.paranoia.toml` sets `effort`. Other model families keep the tool\'s own default.\n'
                    b'MODEL_FAMILY_EFFORT = {"fable": "medium", "astra": "high", "opus": "high", "sol": "high"}',
                    b'# `.paranoia.toml` sets `effort`. Fable and Astra review at medium; Opus and Sol,\n'
                    b'# the fallbacks when those are unavailable, run at high. Any other model keeps the\n'
                    b'# tool\'s own default.\n'
                    b'MODEL_FAMILY_EFFORT = {"fable": "medium", "astra": "medium", "opus": "high", "sol": "high"}',
                    1,
                )
                # The frozen proposal run predates binding-only shell isolation.
                binding_flags = (
                    b'        if self.role == ROLE_BINDING:\n'
                    b'            flags += ["--disable", "shell_tool", "--disable", "unified_exec"]\n'
                    b'            flags += ["--disable", "view_image"]\n'
                )
                assert source.count(binding_flags) == 1
                jsonl = b'        for line in stdout.split("\\n"):'
                assert source.count(jsonl) == 1
                source = source.replace(jsonl, b'        for line in stdout.splitlines():', 1)
                for guard in (
                    b'        binding_activity = False\n',
                    b'                if self.role == ROLE_BINDING and item.get("type") not in (\n'
                    b'                    "agent_message", "reasoning", "error",\n'
                    b'                ):\n'
                    b'                    binding_activity = True\n',
                    b'        if binding_activity:\n'
                    b'            error = True\n'
                    b'            failure_detail = failure_detail or "Unexpected tool or non-message activity during binding"\n',
                ):
                    assert source.count(guard) == 1
                    source = source.replace(guard, b"", 1)
                source = _historical_codex_no_web_source(source.replace(binding_flags, b"", 1))
            elif path == "server.py":
                source = source.replace(b"claude-fable-5-2", b"claude-fable-5-1")
                source = source.replace(b"gpt-6.3-astra", b"gpt-6-astra")
                source = source.replace(b"gpt-6.2-sol", b"gpt-6.1-sol")
                source = source.replace(b"default claude-opus-5-6)", b"default claude-opus-5)", 1)
                source = source.replace(b"claude-opus-5-6", b"claude-opus-5-5")
                source = source.replace(b"Fable uses medium,", b"Fable and Astra use medium,", 1)
                source = source.replace(
                    b"Astra, Opus and Sol use high. Any other model",
                    b"Opus and Sol use high; any other model",
                    1,
                )
                source = source.replace(b"fable medium, astra/sol/opus high", b"astra/fable medium, sol/opus high", 1)
                source = source.replace(
                    b"scaffold. The reviewer reads the repo",
                    b"scaffold, lower reasoning effort. The reviewer reads the repo",
                    1,
                )
            elif path == "prompts.py":
                def proposal_route_ast(raw):
                    tree = ast.parse(raw)
                    excluded = {"ARBITRATION_DISCOVERY_INSTRUCTIONS", "ARBITRATION_BINDING_INSTRUCTIONS"}
                    seen = set()
                    for node in tree.body:
                        if isinstance(node, ast.Assign) and len(node.targets) == 1:
                            target = node.targets[0]
                            if isinstance(target, ast.Name) and target.id in excluded:
                                assert isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
                                seen.add(target.id)
                                node.value = ast.Constant("arbitration-only instruction outside proposal route")
                    assert seen == excluded
                    return ast.dump(tree, include_attributes=False)
                assert proposal_route_ast(source) == proposal_route_ast(blob(relative))
                continue
            assert hashlib.sha256(source).hexdigest() == record["source"]["files"][relative]
    if name.startswith("lfs_"):
        fixture = record["lfs_fixture"]
        payload = b"inert dataset\x00\xff\n" * 16384
        assert fixture["size"] == len(payload)
        assert fixture["sha256"] == hashlib.sha256(payload).hexdigest()
        assert fixture["git_lfs_version"].startswith("git-lfs/")
        assert fixture["status"] == ""
        assert fixture["pointer"] == (
            "version https://git-lfs.github.com/spec/v1\n"
            f"oid sha256:{fixture['sha256']}\nsize {fixture['size']}\n"
        )
        assert "APPLICATION-SUITABILITY: CURRENT" in record["rounds"][0]["result"]
    rounds = record["rounds"]
    assert [r["round"] for r in rounds] == [1, 2, 3]
    receipt = rounds[0]["durable_lineage"]["proposal_receipt"]
    pd.validate_receipt(receipt)
    assert receipt["audit"] in rounds[0]["audits"]
    assert "PATCH-PROPOSAL: PROPOSED" in rounds[0]["result"]
    for round_record in rounds:
        main = [a for name, a in round_record["audits"].items() if "patch_proposal" not in name]
        assert len(main) == 1
        assert round_record["result"].endswith(main[0]["rendered_trailer"])
        assert round_record["durable_lineage"]["review_state"]["last_round"] == round_record["round"]
        assert main[0]["engine"] == "codex"
        assert main[0]["attempt_ledger"]
        assert all(a["outcome"] == "completed" for a in main[0]["attempt_ledger"])
        expected = ({"receipt": receipt, "status": "applied", "departed_targets": {}}
                    if round_record["round"] == 2 else None)
        assert main[0]["proposal_disposition"] == expected
        if expected:
            assert pd.render(expected) in round_record["result"]
        else:
            assert "PROPOSAL-DISPOSITION:" not in round_record["result"]
    assert rounds[1]["arguments"]["prior_proposal_disposition"] == {
        "proposal_audit": receipt["audit"], "status": "applied", "departed_targets": {},
    }
    assert rounds[2]["durable_lineage"]["review_state"]["phase"] == "clear"
    assert "CONVERGENCE: NOT-BLOCKED" in rounds[2]["result"]
