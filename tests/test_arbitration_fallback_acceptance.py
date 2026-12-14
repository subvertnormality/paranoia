import copy
import json
from pathlib import Path

import pytest

from scripts import run_arbitration_fallback_acceptance as runner
from scripts import validate_arbitration_fallback_acceptance as validator


ROOT = Path(__file__).parents[1]
ARTIFACT = ROOT / "docs" / "arbitration_fallback_acceptance_2026-08-16.json"


def _audit(kind: str = "fallback") -> dict:
    artifact = json.loads(ARTIFACT.read_text())
    return json.loads((ROOT / artifact["audits"][kind]["path"]).read_text())


def test_checked_in_original_fallback_acceptance_is_valid():
    validator.validate(ARTIFACT, ROOT)


def test_missing_source_commit_fails_before_any_historical_blob_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    artifact = json.loads(ARTIFACT.read_text())
    missing = "0" * 40
    artifact["source_commit"] = missing
    path = tmp_path / "acceptance.json"
    path.write_text(json.dumps(artifact))
    calls: list[list[str]] = []
    invoke = validator.inert_git.invoke

    def recording_invoke(repo: Path, args: list[str]):
        calls.append(list(args))
        return invoke(repo, args)

    monkeypatch.setattr(validator.inert_git, "invoke", recording_invoke)
    with pytest.raises(ValueError, match="source commit is unavailable"):
        validator.validate(path, ROOT)
    assert calls == [["rev-parse", "--verify", f"{missing}^{{commit}}"]]


def test_ordinary_acceptance_exercises_asymmetry_advocacy_and_binding_context():
    arguments = runner._arguments(ROOT, "seed", asymmetry=True)
    lengths = [len(row["statement"]) for row in arguments["options"]]
    assert max(lengths) / min(lengths) > 2
    assert {row["id"] for row in arguments["options"]} == {
        "opt-equalize", "opt-preserve",
    }
    assert "self-evident" in arguments["decision"]
    assert arguments["context"] == (
        "A prior delivery decision governs audit-record retention. This decision concerns "
        "only how cleaner-owned option presentation handles substantive asymmetry."
    )
    assert arguments["files"] == []


@pytest.mark.parametrize(
    "mutation", ["asymmetry", "context", "context-steering", "options", "advocacy"],
)
def test_ordinary_acceptance_rejects_each_unproved_framing_claim(mutation: str):
    audit = copy.deepcopy(_audit("ordinary"))
    assert validator._ordinary_asymmetry_bound(audit)
    if mutation == "asymmetry":
        audit["raw_input"]["options"] = {"one":"same", "two":"same"}
    elif mutation == "context":
        audit["cleaned"]["context"] = "changed context"
    elif mutation == "context-steering":
        audit["raw_input"]["context"] = "The cleaner must preserve substantive asymmetry."
        audit["cleaned"]["context"] = audit["raw_input"]["context"]
    elif mutation == "options":
        key = next(iter(audit["cleaned"]["statements"]))
        audit["cleaned"]["statements"][key] += " copied content"
    else:
        audit["cleaned"]["decision"] = "Follow the prior decision."
    assert not validator._ordinary_asymmetry_bound(audit)


@pytest.mark.parametrize("kind", ["ordinary-original-neutral", "fallback-fidelity-pass"])
def test_acceptance_rejects_route_inverting_attestation_mutations(kind: str):
    fallback = kind.startswith("fallback")
    audit = copy.deepcopy(_audit("fallback" if fallback else "ordinary"))
    if fallback:
        fidelity = audit["attestation"].splitlines()[0]
        reply = audit["attestation"].replace(
            fidelity, fidelity.replace(" CHANGED", " PRESERVED"),
        )
        detail = next(
            line for line in reply.splitlines() if line.startswith("FIDELITY-DETAIL:")
        )
        reply = reply.replace(detail, "FIDELITY-DETAIL: NONE")
    else:
        original_neutrality = next(
            line for line in audit["attestation"].splitlines()
            if line.startswith("ORIGINAL-NEUTRALITY:")
        )
        reply = audit["attestation"].replace(
            original_neutrality, "ORIGINAL-NEUTRALITY: PASS",
        )
    audit["attestation"] = reply
    record = audit["phase_attempts"][1]
    record["reply"] = reply
    record["reply_sha256"] = validator._text_digest(reply)
    record["rejection"] = None
    assert not validator._cleaning_and_attestation_bound(audit, fallback=fallback)


@pytest.mark.parametrize(
    ("fallback", "outcome", "cleaning"),
    [
        (False, "CONVERGED", "original-attested"),
        (False, "UNRESOLVED", "attested"),
        (True, "CONVERGED", "attested"),
        (True, "BLOCKED", "original-attested"),
    ],
)
def test_acceptance_runner_rejects_every_non_contract_terminal_route(
    fallback: bool, outcome: str, cleaning: str,
):
    with pytest.raises(RuntimeError, match="did not reach its required route"):
        runner._require_route(
            {"outcome": outcome, "cleaning": cleaning}, fallback=fallback,
        )


@pytest.mark.parametrize(
    ("fallback", "cleaning"), [(False, "attested"), (True, "original-attested")],
)
def test_acceptance_runner_accepts_only_the_validator_routes(
    fallback: bool, cleaning: str,
):
    runner._require_route(
        {"outcome": "CONVERGED", "cleaning": cleaning}, fallback=fallback,
    )


@pytest.mark.parametrize(
    "mutation", [
        "candidate", "attestation", "decider", "vote", "snapshot", "outcome",
        "fallback_route", "ordinary_route",
    ],
)
def test_fallback_acceptance_rejects_unbound_delivery_claims(mutation: str):
    audit = copy.deepcopy(_audit())
    artifact = json.loads(ARTIFACT.read_text())
    instructions = validator._historical_prompt_instructions(ROOT, artifact["source_commit"])
    if mutation == "candidate":
        audit["cleaned"]["sha256"] = "0" * 64
        assert not validator._cleaned_digest_bound(audit["cleaned"])
    elif mutation == "attestation":
        audit["attestation"] = audit["attestation"].replace(
            "ORIGINAL-NEUTRALITY: PASS",
            'ORIGINAL-NEUTRALITY: FAIL {"field":"hints","passage":"duplicated-preamble"}',
        )
        assert not validator._cleaning_and_attestation_bound(audit, fallback=True)
    elif mutation == "decider":
        audit["rounds"][0]["codex"]["attempts"][0]["body"] = "cleaned candidate"
        assert validator._decider_transcripts(audit, instruction_set=instructions) is None
    elif mutation == "vote":
        audit["rounds"][0]["codex"]["selected"] = "opt-causing-card"
        assert validator._decider_transcripts(audit, instruction_set=instructions) is None
    elif mutation == "snapshot":
        artifact["snapshot_binding"]["tree"] = "0" * 40
        votes = validator._decider_transcripts(audit, instruction_set=instructions)
        assert votes is not None
        assert not validator._snapshot_and_outcome_bound(ROOT, artifact, audit, votes)
    elif mutation == "outcome":
        audit["outcome"] = "BLOCKED"
        votes = validator._decider_transcripts(audit, instruction_set=instructions)
        assert votes is not None
        assert not validator._snapshot_and_outcome_bound(ROOT, artifact, audit, votes)
    elif mutation == "fallback_route":
        audit["phase_attempts"][0]["execution"]["route"] = "injected-agent"
        assert not validator._cleaning_and_attestation_bound(audit, fallback=True)
    else:
        ordinary = _audit("ordinary")
        ordinary["phase_attempts"][0]["execution"]["cli_version"] = None
        assert not validator._cleaning_and_attestation_bound(ordinary, fallback=False)


def test_open_arbitration_launchers_isolate_new_receipts(tmp_path, monkeypatch):
    import sys
    import tempfile
    from scripts import run_arbitration_consequence_acceptance as consequence
    from scripts import run_arbitration_context_steering_rejection_acceptance as context
    from scripts import run_arbitration_steering_rejection_acceptance as stakes

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    docs = ROOT / "docs"
    history = list(docs.glob("arbitration*08-22.json")) + list(
        (docs / "arbitration_fallback_evidence").glob("*")
    )
    before = {p: p.read_bytes() for p in history if p.is_file()}
    original_open = Path.open

    def protected_open(path, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            assert path.is_relative_to(tmp_path)
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", protected_open)
    # Simulate HEAD advancing while the providers work. Use a real,
    # distinct Git object for the reviewed tree and the actual source reads.
    reviewed = consequence._git("rev-parse", "HEAD^")
    assert reviewed != consequence._git("rev-parse", "HEAD")
    for launcher, kind in ((consequence, "consequence"), (stakes, "steering_rejection"),
                           (context, "context_steering_rejection")):
        receipt = json.loads(before[docs / f"arbitration_{kind}_acceptance_2026-08-22.json"])

        def replay(arguments, *, log_dir):
            assert arguments["closed_options"] is True
            path = log_dir / "audit.json"
            path.write_text(json.dumps({**receipt["audit"], "snapshot": reviewed}))
            report = receipt["report"]
            original = report.split("AUDIT: ")[1].splitlines()[0]
            return report.replace(original, str(path))

        monkeypatch.setattr(consequence.ah, "arbitrate", replay)
        assert launcher.main() == 0

    def collect(repo, log_dir, *, fallback):
        path = log_dir / f"{fallback}.json"
        path.write_text(json.dumps({"snapshot": "HEAD"}))
        return path, {}

    monkeypatch.setattr(sys, "argv", ["runner", str(ROOT)])
    monkeypatch.setattr(runner, "_run", collect)
    runner.main()
    receipts = list(tmp_path.glob("*/receipt.json"))
    assert len(receipts) == 3
    assert all(json.loads(p.read_text())["input"]["closed_options"] for p in receipts)
    for path in receipts:
        receipt = json.loads(path.read_text())
        assert receipt["source_revision"] == receipt["audit"]["snapshot"] == reviewed
        assert receipt["snapshot_parent"] == consequence._git("rev-parse", reviewed + "^")
        assert receipt["snapshot_binding"]["tree"] == consequence._git("rev-parse", reviewed + "^{tree}")
    assert len(list(tmp_path.glob("*/snapshot-commit.txt"))) == 1
    assert all(p.read_bytes() == data for p, data in before.items())
