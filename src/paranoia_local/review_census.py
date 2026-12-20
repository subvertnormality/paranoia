"""Pure protocol for staged structural review.

The model discovers findings; this module only proves that every reported item and
tracked class received one coherent, durable disposition before state can clear.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from . import review_transitions as transitions
from . import class_closure as cc, staged_protocol as sp
from . import review_delta

CHECKLIST = sp.CHECKLIST
LANES = sp.LANES
BLOCKING = sp.BLOCKING
MAX_CLASS_CONTEXT_CHARS = 64_000
MAX_CONCESSION_REASON_CHARS = 4_000
MAX_CONCESSION_ANCHOR_CHARS = 1_000
MAX_CONCESSION_EVIDENCE = 20
MAX_STAGED_PROMPT_CHARS = 5_000_000
MAX_CONSOLIDATION_PROMPT_CHARS = 1_000_000
MAX_REJECTED_PAYLOAD_CHARS = 12_000
MAX_ENGINE_FAILURE_MESSAGE_CHARS = 4_000
PHASES = frozenset({"census", "correction", "final", "clear"})
CENSUS_CACHE_VERSION = 4
PERSISTENCE_REBUT_ROUNDS = 3
PERSISTENCE_CORRECTION_LIMIT = 6
REOPEN_CORRECTION_LIMIT = 3
DEBT_STATUSES = frozenset({"open", "closed"})
STATE_KEYS = frozenset({
    "version", "stakes_digest", "stakes", "phase", "snapshot_digest", "debt",
    "last_round", "format_debt", "validation_debt", "staged_failure",
    "census_cache", "unbound_classes", "unbound_class_ids",
    "correction_control", "plan_line_count", "final_engine", "acceptance",
})
ACCEPTANCE_KEYS = frozenset({
    "version", "release", "engine", "model", "effort", "policy", "custom_override",
    "snapshot_digest",
})
DEBT_KEYS = frozenset({
    "id", "finding_id", "status", "severity", "summary", "evidence", "remedy",
    "source_ids", "class_ids", "first_round", "last_round", "reason", "concession",
})
CONCESSION_KEYS = frozenset({
    "version", "reason", "evidence", "snapshot_digest", "round",
})
REBUT_FAILURE_FIELDS = (
    "format_debt", "validation_debt", "staged_failure", "unbound_classes",
    "unbound_class_ids",
)


class CensusError(ValueError):
    pass


class CheckpointRequired(CensusError):
    """A fully validated decision cannot settle under the correction limit."""

    def __init__(self, message: str, *, snapshot: str, plan_line_count: int | None):
        super().__init__(message)
        self.snapshot = snapshot
        self.plan_line_count = plan_line_count
        self.stage_role = "correction-checkpoint"
        self.failure_kind = "checkpoint"
        self.attempts: list[Attempt] = []
        self.rejected_payloads: list[dict[str, Any]] = []


def settle_rebut_concession(
    state: Mapping[str, Any], *, debt_id: str, class_id: str,
    reason: str, evidence: Sequence[str], blocking_class_ids: Sequence[str],
    engine_name: str, active_classes: Sequence[cc.TrackedClass] = (),
) -> dict[str, Any]:
    """Close one exactly bound debt without applying round-settlement cleanup."""
    if state.get("phase") != "correction":
        raise CensusError("bound rebut concession requires correction phase")
    present_failures = [key for key in REBUT_FAILURE_FIELDS if state.get(key)]
    if present_failures:
        raise CensusError(
            "bound rebut concession refuses unresolved structural state: "
            + ", ".join(present_failures)
        )
    rows = state.get("debt")
    if not isinstance(rows, list):
        raise CensusError("bound rebut concession requires a valid debt register")
    matches = [row for row in rows if isinstance(row, dict) and row.get("id") == debt_id]
    if len(matches) != 1:
        raise CensusError("bound rebut debt_id must name exactly one durable debt")
    target = matches[0]
    if target.get("status") != "open":
        raise CensusError("bound rebut debt_id must name open debt")
    if target.get("class_ids") != [class_id]:
        raise CensusError("bound rebut debt must bind only the supplied class_id")
    closure_evidence = list(evidence)
    if (
        not isinstance(reason, str) or not reason.strip()
        or len(reason) > MAX_CONCESSION_REASON_CHARS
    ):
        raise CensusError("bound rebut concession requires bounded nonempty reason")
    if not closure_evidence or any(
        not isinstance(item, str) or not item.strip()
        or len(item) > MAX_CONCESSION_ANCHOR_CHARS
        for item in closure_evidence
    ) or len(closure_evidence) > MAX_CONCESSION_EVIDENCE:
        raise CensusError("bound rebut concession requires bounded nonempty evidence")
    if len(closure_evidence) != len(set(closure_evidence)):
        raise CensusError("bound rebut concession evidence must be unique")
    snapshot_digest = state.get("snapshot_digest")
    settlement_round = state.get("last_round")
    if (
        not isinstance(snapshot_digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", snapshot_digest) is None
        or type(settlement_round) is not int or settlement_round < 1
    ):
        raise CensusError("bound rebut concession requires authoritative snapshot and round")
    open_bound = {
        cid for row in rows if isinstance(row, dict) and row.get("status") == "open"
        and row.get("severity") in BLOCKING
        for cid in row.get("class_ids", []) if isinstance(cid, str)
    }
    unbound = set(blocking_class_ids) - open_bound
    if unbound:
        raise CensusError(
            "bound rebut concession refuses unbound blocking classes: "
            + ", ".join(sorted(unbound))
        )
    out = deepcopy(dict(state))
    for row in out["debt"]:
        if row.get("id") == debt_id:
            row["status"] = "closed"
            row.pop("reason", None)
            row["last_round"] = settlement_round
            row["concession"] = {
                "version":1, "reason":reason, "evidence":closure_evidence,
                "snapshot_digest":snapshot_digest, "round":settlement_round,
            }
            break
    canonical_prior_concessions(out["debt"], active_classes)
    blocking = [
        row for row in out["debt"]
        if row.get("status") == "open" and row.get("severity") in BLOCKING
    ]
    if blocking:
        set_phase(out, "correction")
    else:
        set_phase(out, "final", final_engine=engine_name)
    return out


@dataclass(frozen=True)
class Attempt:
    role: str
    engine: str
    session_ref: str | None
    outcome: str
    duration_ms: int | None
    usage: dict[str, Any] | None
    response_sha256: str | None = None
    response_excerpt: str | None = None
    sequence: int | None = None
    returncode: int | None = None
    raw_sha256: str | None = None
    raw_excerpt: str | None = None
    failure_detail_sha256: str | None = None
    failure_detail_excerpt: str | None = None
    stderr_sha256: str | None = None
    stderr_excerpt: str | None = None
    validation_issue: str | None = None
    validation_pointer: str | None = None
    rejected_reply_sha256: str | None = None
    rejected_reply_excerpt: str | None = None
    requested_timeout_sec: int | None = None
    provider_duration_ms: int | None = None
    model: str | None = None
    effort: str | None = None

    def json(self) -> dict[str, Any]:
        return vars(self)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogateescape")).hexdigest()


def bounded_diagnostic(text: str, cap: int) -> str:
    """Bound diagnostic text while preserving both the governing head and tail."""
    if len(text) <= cap:
        return text
    marker = "\n… [bounded diagnostic] …\n"
    half = (cap - len(marker)) // 2
    return text[:half] + marker + text[-(cap - len(marker) - half):]


def rendered_diagnostic(text: str) -> str:
    """Render untrusted diagnostics as an inert indented Markdown code block."""
    bounded = bounded_diagnostic(text, sp.MAX_ISSUE_CHARS)
    lines = bounded.splitlines() or [""]
    return "\n".join(f"    {line}" for line in lines)


def trailer_diagnostic(text: Any) -> str:
    """Encode a diagnostic as JSON string content on exactly one trailer line."""
    return json.dumps(str(text), ensure_ascii=True)[1:-1]


MAX_ROUTING_VALUE_CHARS = 200


def routing_value(value: Any) -> str:
    """Render caller/config-controlled routing metadata as one inert trailer token.

    Repository configuration is untrusted data. Bound it, keep it on one line, and
    escape field delimiters so a value can never read as another trailer field or as a
    `CONVERGENCE:` substring.
    """
    bounded = bounded_diagnostic(str(value), MAX_ROUTING_VALUE_CHARS)
    return (
        trailer_diagnostic(bounded)
        .replace(":", "\\u003a").replace(" ", "\\u0020").replace("=", "\\u003d")
    )


def rejected_payload(
    role: str, text: str, *, sequence: int | None = None,
    validation_issue: str | None = None,
) -> dict[str, Any]:
    """Bound one rejected extracted reply; hash every string JSON can decode."""
    if len(text) <= MAX_REJECTED_PAYLOAD_CHARS:
        excerpt = text
    else:
        half = MAX_REJECTED_PAYLOAD_CHARS // 2
        excerpt = (
            text[:half]
            + "\n… [bounded rejected staged output] …\n"
            + text[-half:]
        )
    row = {
        "role":role, "sequence":sequence,
        # Engine JSON extraction can legally produce unpaired surrogates.  This
        # diagnostic digest is deliberately separate from structural digest(),
        # whose historical surrogateescape contract keys durable state.
        "sha256":hashlib.sha256(
            text.encode("utf-8", "surrogatepass")
        ).hexdigest(),
        "excerpt":excerpt,
    }
    if validation_issue is not None:
        row["validation_issue"] = bounded_diagnostic(
            validation_issue, sp.MAX_ISSUE_CHARS,
        )
    return row


def render_error_review(message: str, *, settlement_computed: bool = False) -> str:
    safe = rendered_diagnostic(str(message))
    lifecycle = (
        "A structural settlement was computed, but durable persistence could not be confirmed."
        if settlement_computed else "The staged structural review did not complete settlement."
    )
    return (
        "# STAGED REVIEW FAILED\n\n"
        f"{lifecycle} No durable structural verdict is available.\n\n"
        "## Diagnostic\n\n" + safe
    )


def attempt_trailer(attempts: Sequence[Attempt] | Sequence[dict[str, Any]]) -> str:
    rows = [row.json() if isinstance(row, Attempt) else row for row in attempts]
    retries = sum(str(row.get("role", "")).endswith("-validation-retry") for row in rows)
    invalid = sum(row.get("outcome") == "validation-invalid" for row in rows)
    execution_failed = sum(
        row.get("outcome") not in {"completed", "validation-invalid", "checkpoint"} for row in rows
    )
    return (
        f"STAGED-ATTEMPTS: total={len(rows)} validation-retries={retries} "
        f"validation-invalid={invalid} execution-failed={execution_failed}"
        + (f" checkpoints={sum(row.get('outcome') == 'checkpoint' for row in rows)}"
           if any(row.get("outcome") == "checkpoint" for row in rows) else "")
    )


def normalize_state(raw: Any, *, stakes: str, snapshot: str,
                    code_scope: str | None = None, delta: bool = False) -> dict[str, Any]:
    sd = digest(stakes)
    if not isinstance(raw, dict) or raw.get("version") != 1:
        return {
            "version": 1, "stakes_digest": sd, "stakes": stakes,
            "phase": "census", "snapshot_digest": snapshot, "debt": [],
        }
    validated_debt = validate_persisted_debt(raw.get("debt"))
    retained_history = [
        deepcopy(dict(row)) for row in validated_debt if "concession" in row
    ]
    if raw.get("stakes_digest") != sd:
        return {
            "version": 1, "stakes_digest": sd, "stakes": stakes,
            "phase": "census", "snapshot_digest": snapshot,
            "debt": retained_history,
        }
    out = dict(raw)
    if (
        not isinstance(out.get("phase"), str) or out["phase"] not in PHASES
        or not isinstance(out.get("debt"), list)
    ):
        raise CensusError("invalid persisted review_state")
    if out["phase"] == "final" and not _engine_name_valid(out.get("final_engine")):
        # Pre-owner state cannot establish which reviewer earned the pending final.
        # Re-enter broad review once rather than let any later engine clear it.
        set_phase(out, "census")
    prior_scope = out["acceptance"].get("code_scope") if accepted_clear(out) else None
    scope_changed = prior_scope is not None and prior_scope != code_scope
    if out["phase"] == "clear" and (out.get("snapshot_digest") != snapshot or scope_changed):
        # The existing clear-state transition schedules a fresh cold final.
        # Never carry acceptance from a different evidence packet into it.
        if (code_scope is not None and prior_scope == code_scope
                and not any(key in out for key in ("staged_failure", "validation_debt", "format_debt"))
                and not any(row["status"] == "open" and row["severity"] in sp.BLOCKING
                            for row in validated_debt)):
            _validate_acceptance(out["acceptance"])
            out.pop("acceptance")
            out["snapshot_digest"] = snapshot
        elif delta and cleared_baseline(out, stakes=stakes, snapshot=snapshot) is not None:
            set_phase(out, "correction")
            out["snapshot_digest"] = snapshot
        else:
            set_phase(out, "census")
            out.update(snapshot_digest=snapshot, debt=retained_history)
    return out


def _engine_name_valid(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 120


def _validate_engine_name(value: Any, pointer: str) -> None:
    if not _engine_name_valid(value):
        raise CensusError(f"{pointer}: invalid persisted engine name")


def set_phase(
    state: dict[str, Any], phase: str, *, final_engine: str | None = None,
) -> None:
    """Apply the complete durable phase/owner invariant in one transition."""
    if phase not in PHASES:
        raise CensusError(f"invalid review phase {phase!r}")
    state["phase"] = phase
    if phase == "final":
        _validate_engine_name(final_engine, "/final_engine")
        state["final_engine"] = final_engine
    else:
        state.pop("final_engine", None)
    if phase != "clear":
        # Beta acceptance belongs only to the clear state its cold final created.
        state.pop("acceptance", None)


def accepted_clear(state: Mapping[str, Any]) -> bool:
    """Clear with a cold-final acceptance bound to the exact current snapshot."""
    record = state.get("acceptance")
    return (
        state.get("phase") == "clear"
        and isinstance(record, Mapping)
        and record.get("snapshot_digest") == state.get("snapshot_digest")
    )


def cleared_baseline(raw: Any, *, stakes: str, snapshot: str) -> Mapping[str, Any] | None:
    if (not isinstance(raw, dict) or raw.get("version") != 1 or not accepted_clear(raw)
            or raw.get("stakes_digest") != digest(stakes) or raw.get("snapshot_digest") == snapshot
            or any(key in raw for key in ("staged_failure", "validation_debt", "format_debt"))):
        return None
    acceptance = raw["acceptance"]
    baseline = acceptance.get("delta_baseline")
    if baseline is None:
        return None
    _validate_acceptance(acceptance)
    if "plan_text" in baseline and digest(
        f"{baseline['plan_text']}\0{baseline['repository_snapshot']}"
    ) != raw["snapshot_digest"]:
        raise CensusError("/acceptance/delta_baseline: plan snapshot does not match acceptance")
    if any(row["status"] == "open" and row["severity"] in sp.BLOCKING
           for row in validate_persisted_debt(raw.get("debt"))):
        return None
    return baseline


def _validate_acceptance(value: Any) -> None:
    if not isinstance(value, Mapping) or set(value) - {"code_scope", "delta_baseline"} != ACCEPTANCE_KEYS:
        raise CensusError("/acceptance: invalid persisted acceptance record")
    if "delta_baseline" in value and not review_delta.valid_baseline(value["delta_baseline"]):
        raise CensusError("/acceptance/delta_baseline: invalid persisted delta baseline")
    if "code_scope" in value and (
        not isinstance(value["code_scope"], str) or not re.fullmatch("[a-f0-9]{64}", value["code_scope"])
    ):
        raise CensusError("/acceptance/code_scope: expected a SHA-256 digest")
    if type(value["version"]) is not int or value["version"] != 1:
        raise CensusError("/acceptance/version: invalid persisted acceptance version")
    for key in ("release", "model", "effort", "policy", "snapshot_digest"):
        _persisted_text(value.get(key), f"/acceptance/{key}")
    _validate_engine_name(value.get("engine"), "/acceptance/engine")
    if type(value["custom_override"]) is not bool:
        raise CensusError("/acceptance/custom_override: invalid persisted flag")


def _persisted_text(value: Any, pointer: str, *, optional: bool = False) -> None:
    if value is None and optional:
        return
    if not isinstance(value, str) or not value:
        raise CensusError(f"{pointer}: persisted value must be a nonempty string")


def _persisted_string_list(value: Any, pointer: str) -> None:
    if not isinstance(value, list):
        raise CensusError(f"{pointer}: persisted value must be a list")
    if any(not isinstance(item, str) or not item for item in value):
        raise CensusError(f"{pointer}: persisted members must be nonempty strings")
    if len(value) != len(set(value)):
        raise CensusError(f"{pointer}: persisted members must be unique")


def _validate_concession(
    value: Any, *, pointer: str, row: Mapping[str, Any],
) -> None:
    if not isinstance(value, Mapping) or set(value) != CONCESSION_KEYS:
        raise CensusError(f"{pointer}: invalid persisted concession fields")
    if value.get("version") != 1 or type(value.get("version")) is not int:
        raise CensusError(f"{pointer}/version: invalid concession version")
    reason = value.get("reason")
    if (
        not isinstance(reason, str) or not reason.strip()
        or len(reason) > MAX_CONCESSION_REASON_CHARS
    ):
        raise CensusError(f"{pointer}/reason: invalid concession reason")
    evidence = value.get("evidence")
    if (
        not isinstance(evidence, list) or not 1 <= len(evidence) <= MAX_CONCESSION_EVIDENCE
        or any(
            not isinstance(item, str) or not item.strip()
            or len(item) > MAX_CONCESSION_ANCHOR_CHARS
            for item in evidence
        )
        or len(evidence) != len(set(evidence))
    ):
        raise CensusError(f"{pointer}/evidence: invalid concession evidence")
    snapshot_digest = value.get("snapshot_digest")
    if (
        not isinstance(snapshot_digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", snapshot_digest) is None
    ):
        raise CensusError(f"{pointer}/snapshot_digest: invalid concession snapshot")
    round_no = value.get("round")
    if (
        type(round_no) is not int
        or round_no < 1
        or round_no < row.get("first_round", 0)
        or round_no != row.get("last_round")
    ):
        raise CensusError(f"{pointer}/round: invalid concession round")
    if row.get("status") != "closed" or row.get("severity") not in BLOCKING:
        raise CensusError(f"{pointer}: concession requires closed blocking debt")
    if (
        not isinstance(row.get("class_ids"), list)
        or len(row["class_ids"]) != 1
    ):
        raise CensusError(f"{pointer}: concession debt must bind exactly one class")


def validate_persisted_debt(debt: Any) -> list[Mapping[str, Any]]:
    """Validate the complete durable debt-row boundary before any consumer uses it."""
    if not isinstance(debt, list):
        raise CensusError("invalid persisted review_state debt")
    seen_debt: set[str] = set()
    seen_findings: set[str] = set()
    for index, row in enumerate(debt):
        pointer = f"/debt/{index}"
        if not isinstance(row, Mapping):
            raise CensusError(f"{pointer}: persisted debt row must be an object")
        unexpected = set(row) - DEBT_KEYS
        required = DEBT_KEYS - {"reason", "concession"}
        missing = required - set(row)
        if missing or unexpected:
            raise CensusError(
                f"{pointer}: invalid persisted debt fields: missing {sorted(missing)}, "
                f"unexpected {sorted(unexpected)}"
            )
        debt_id = row.get("id")
        if not isinstance(debt_id, str) or not debt_id:
            raise CensusError(f"{pointer}/id: persisted debt id must be a nonempty string")
        if debt_id in seen_debt:
            raise CensusError(f"{pointer}/id: duplicate persisted debt id {debt_id!r}")
        seen_debt.add(debt_id)
        finding_id = row.get("finding_id")
        _persisted_text(finding_id, f"{pointer}/finding_id")
        if finding_id in seen_findings:
            raise CensusError(
                f"{pointer}/finding_id: duplicate persisted finding id {finding_id!r}"
            )
        seen_findings.add(finding_id)
        status = row.get("status")
        if not isinstance(status, str) or status not in DEBT_STATUSES:
            raise CensusError(f"{pointer}/status: invalid persisted debt status")
        severity = row.get("severity")
        if not isinstance(severity, str) or severity not in cc.SEVERITIES:
            raise CensusError(f"{pointer}/severity: invalid persisted debt severity")
        for key in ("summary", "remedy"):
            _persisted_text(row.get(key), f"{pointer}/{key}")
        for key in ("evidence", "source_ids", "class_ids"):
            _persisted_string_list(row.get(key), f"{pointer}/{key}")
        first_round = row.get("first_round")
        last_round = row.get("last_round")
        if (
            type(first_round) is not int or first_round < 0
            or type(last_round) is not int or last_round < first_round
        ):
            raise CensusError(f"{pointer}: invalid persisted debt round bounds")
        if "reason" in row:
            _persisted_text(row.get("reason"), f"{pointer}/reason")
        if "concession" in row:
            _validate_concession(
                row["concession"], pointer=f"{pointer}/concession", row=row,
            )
    return debt


def prior_concessions(
    debt: Any, active_classes: Sequence[cc.TrackedClass] | Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Project the latest durable concession for each non-superseded active class."""
    rows = validate_persisted_debt(debt)
    active_ids = {
        item.class_id if isinstance(item, cc.TrackedClass) else item.get("class_id")
        for item in active_classes
    }
    if None in active_ids or len(active_ids) != len(active_classes):
        raise CensusError("active concession projection has duplicate or invalid class ids")
    selected: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        concession = row.get("concession")
        class_ids = row.get("class_ids", [])
        if concession is None or len(class_ids) != 1 or class_ids[0] not in active_ids:
            continue
        class_id = class_ids[0]
        previous = selected.get(class_id)
        if previous is None or (
            concession["round"], row["id"]
        ) > (previous["concession"]["round"], previous["id"]):
            selected[class_id] = row
    return {
        class_id:{
            "debt_id":row["id"], "finding_id":row["finding_id"],
            "summary":row["summary"], "remedy":row["remedy"],
            "finding_evidence":list(row["evidence"]),
            "concession":deepcopy(row["concession"]),
        }
        for class_id, row in sorted(selected.items())
    }


def canonical_prior_concessions(
    debt: Any, active_classes: Sequence[cc.TrackedClass] | Sequence[Mapping[str, Any]],
) -> str:
    rendered = json.dumps(
        prior_concessions(debt, active_classes), ensure_ascii=False,
        sort_keys=True, separators=(",", ":"),
    )
    if len(rendered) > MAX_CLASS_CONTEXT_CHARS:
        raise CensusError(
            f"prior concessions are {len(rendered)} characters; maximum is "
            f"{MAX_CLASS_CONTEXT_CHARS}"
        )
    return rendered


def _validate_rejected_payloads(value: Any, pointer: str) -> None:
    if not isinstance(value, list):
        raise CensusError(f"{pointer}: rejected payloads must be a list")
    for index, row in enumerate(value):
        item = f"{pointer}/{index}"
        required = {"role", "sequence", "sha256", "excerpt"}
        allowed = required | {"validation_issue"}
        if not isinstance(row, Mapping) or set(row) - allowed or required - set(row):
            raise CensusError(f"{item}: invalid persisted rejected payload")
        _persisted_text(row.get("role"), f"{item}/role")
        if row.get("sequence") is not None and (
            type(row.get("sequence")) is not int or row["sequence"] < 1
        ):
            raise CensusError(f"{item}/sequence: invalid persisted attempt sequence")
        _persisted_text(row.get("sha256"), f"{item}/sha256")
        if not isinstance(row.get("excerpt"), str):
            raise CensusError(f"{item}/excerpt: persisted excerpt must be a string")
        if "validation_issue" in row and not isinstance(row["validation_issue"], str):
            raise CensusError(f"{item}/validation_issue: persisted issue must be a string")


def _validate_engine_failure(value: Any, pointer: str) -> None:
    required = {
        "returncode", "raw_sha256", "raw_excerpt", "failure_detail_sha256",
        "failure_detail_excerpt", "stderr_sha256", "stderr_excerpt",
    }
    if not isinstance(value, Mapping) or set(value) != required:
        raise CensusError(f"{pointer}: invalid persisted engine failure")
    if value["returncode"] is not None and type(value["returncode"]) is not int:
        raise CensusError(f"{pointer}/returncode: invalid persisted return code")
    for key in required - {"returncode"}:
        if not isinstance(value[key], str):
            raise CensusError(f"{pointer}/{key}: persisted channel must be a string")


def _validate_failure(value: Any, pointer: str, *, legacy_string: bool = False) -> None:
    if legacy_string and isinstance(value, str) and value:
        return
    required = {"role", "kind", "message"}
    allowed = required | {"engine_failure", "rejected_payloads"}
    if not isinstance(value, Mapping) or set(value) - allowed or required - set(value):
        raise CensusError(f"{pointer}: invalid persisted failure record")
    for key in required:
        _persisted_text(value.get(key), f"{pointer}/{key}")
    if "engine_failure" in value:
        _validate_engine_failure(value["engine_failure"], f"{pointer}/engine_failure")
    if "rejected_payloads" in value:
        _validate_rejected_payloads(
            value["rejected_payloads"], f"{pointer}/rejected_payloads"
        )


def validate_persisted_state(
    state: Any, active: Sequence[cc.TrackedClass], *,
    correction_control_source: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and canonicalize the closed version-1 staged-state boundary."""
    required = {"version", "stakes_digest", "stakes", "phase", "snapshot_digest", "debt"}
    if not isinstance(state, Mapping):
        raise CensusError("invalid persisted review_state")
    missing = required - set(state)
    unexpected = set(state) - STATE_KEYS
    if missing or unexpected:
        raise CensusError(
            "invalid persisted review_state fields: "
            f"missing {sorted(missing)}, unexpected {sorted(unexpected)}"
        )
    if type(state.get("version")) is not int or state["version"] != 1:
        raise CensusError("/version: invalid persisted review_state version")
    for key in ("stakes_digest", "snapshot_digest"):
        _persisted_text(state.get(key), f"/{key}")
    if not isinstance(state.get("stakes"), str):
        raise CensusError("/stakes: persisted stakes must be a string")
    if not isinstance(state.get("phase"), str) or state["phase"] not in PHASES:
        raise CensusError("/phase: invalid persisted review_state phase")
    if state["phase"] == "final":
        _validate_engine_name(state.get("final_engine"), "/final_engine")
    elif "final_engine" in state:
        raise CensusError("/final_engine: permitted only while final is required")
    if "acceptance" in state:
        if state["phase"] != "clear":
            raise CensusError("/acceptance: permitted only while structural state is clear")
        _validate_acceptance(state["acceptance"])
    if "last_round" in state and (
        type(state["last_round"]) is not int or state["last_round"] < 1
    ):
        raise CensusError("/last_round: invalid persisted round")
    if "plan_line_count" in state and (
        type(state["plan_line_count"]) is not int or state["plan_line_count"] < 1
    ):
        raise CensusError("/plan_line_count: invalid persisted plan line count")
    validate_persisted_debt(state.get("debt"))
    canonical_prior_concessions(state.get("debt"), active)
    failure_keys = [
        key for key in ("format_debt", "validation_debt", "staged_failure")
        if key in state
    ]
    if len(failure_keys) > 1:
        raise CensusError("persisted review_state has conflicting failure records")
    if "format_debt" in state:
        _validate_failure(state["format_debt"], "/format_debt", legacy_string=True)
    if "validation_debt" in state:
        _validate_failure(
            state["validation_debt"], "/validation_debt", legacy_string=True,
        )
    if "staged_failure" in state:
        _validate_failure(
            state["staged_failure"], "/staged_failure", legacy_string=True,
        )
    if "census_cache" in state:
        cache = state["census_cache"]
        cache_keys = {
            "version", "mode", "snapshot_digest", "stakes_digest", "input_digest",
            "active_classes_digest", "manifests", "member_coverage",
        }
        if not isinstance(cache, Mapping) or set(cache) != cache_keys:
            raise CensusError("/census_cache: invalid persisted cache envelope")
        if type(cache["version"]) is not int or cache["version"] != CENSUS_CACHE_VERSION:
            raise CensusError("/census_cache/version: invalid persisted cache version")
        if (
            not isinstance(cache["mode"], str)
            or cache["mode"] not in {cc.PLAN_MODE, cc.BRANCH_MODE}
        ):
            raise CensusError("/census_cache/mode: invalid persisted cache mode")
        for key in (
            "snapshot_digest", "stakes_digest", "input_digest", "active_classes_digest",
        ):
            _persisted_text(cache.get(key), f"/census_cache/{key}")
        if not isinstance(cache.get("manifests"), list) or any(
            not isinstance(row, Mapping) for row in cache["manifests"]
        ):
            raise CensusError("/census_cache/manifests: invalid persisted manifests")
        received = cache.get("member_coverage")
        if not isinstance(received, Mapping) or len(received) > cc.MAX_ACTIVE_CLASSES:
            raise CensusError("/census_cache/member_coverage: invalid persisted member map")
        for class_id, members in received.items():
            if not isinstance(class_id, str) or not class_id or len(class_id) > 120:
                raise CensusError(
                    "/census_cache/member_coverage: invalid persisted class id"
                )
            _persisted_string_list(
                members, f"/census_cache/member_coverage/{class_id}",
            )
            if not members or len(members) > 100:
                raise CensusError(
                    f"/census_cache/member_coverage/{class_id}: invalid member count"
                )
        if "validation_debt" not in state:
            raise CensusError("/census_cache: cache requires validation_debt")
    if "unbound_class_ids" in state:
        _persisted_string_list(state["unbound_class_ids"], "/unbound_class_ids")
    if "unbound_classes" in state:
        rows = state["unbound_classes"]
        if not isinstance(rows, list):
            raise CensusError("/unbound_classes: persisted value must be a list")
        for index, row in enumerate(rows):
            pointer = f"/unbound_classes/{index}"
            if not isinstance(row, Mapping) or set(row) != {
                "class_id", "severity", "summary", "reason",
            }:
                raise CensusError(f"{pointer}: invalid legacy unbound class")
            for key in ("class_id", "summary", "reason"):
                _persisted_text(row.get(key), f"{pointer}/{key}")
            if (
                not isinstance(row.get("severity"), str)
                or row["severity"] not in cc.SEVERITIES
            ):
                raise CensusError(f"{pointer}/severity: invalid class severity")
    if "unbound_class_ids" in state and "unbound_classes" in state:
        raise CensusError("persisted review_state has conflicting unbound class records")
    source = correction_control_source or state
    control = normalize_correction_control(source, active)
    out = dict(state)
    out["correction_control"] = control
    return out


def plan_correction_blocking_units(
    debt: Any, active_classes: Sequence[Mapping[str, Any]],
) -> tuple[str, ...]:
    """Return stable blocking units for a late plan-correction sweep."""
    rows = validate_persisted_debt(debt)
    blocking_classes = [
        row["class_id"] for row in active_classes
        if row.get("severity") in BLOCKING
        and row.get("status") in cc.UNPROVEN_STATUSES
    ]
    blocking_ids = set(blocking_classes)
    units = [f"class:{class_id}" for class_id in blocking_classes]
    for row in rows:
        debt_id = row["id"]
        class_ids = row.get("class_ids", [])
        if (
            row.get("status") == "open"
            and row.get("severity") in BLOCKING
            and not any(class_id in blocking_ids for class_id in class_ids)
        ):
            units.append(f"debt:{debt_id}")
    return tuple(units)


def _valid_session_ref(value: Any) -> bool:
    if value is None:
        return True
    if not isinstance(value, str) or not 1 <= len(value) <= 256:
        return False
    return all(
        ch not in "\r\n\0" and ord(ch) >= 32 and ord(ch) != 127
        and not 0xD800 <= ord(ch) <= 0xDFFF
        for ch in value
    )


def validated_session_ref(value: Any) -> str | None:
    """Return usable provider session authority without ever persisting poison state."""
    return value if isinstance(value, str) and _valid_session_ref(value) else None


def normalize_correction_control(
    review_state: Mapping[str, Any], active: Sequence[cc.TrackedClass],
) -> dict[str, Any]:
    """Validate the durable correction gate and fill missing active-class rows."""
    expected = {item.class_id for item in active}
    raw = review_state.get("correction_control")
    if raw is None:
        return {
            "version": 1,
            "classes": {
                item.class_id: {
                    "reset_round": None, "reopen_count": 0,
                    "last_session_ref": None,
                }
                for item in active
            },
        }
    if (
        not isinstance(raw, dict) or set(raw) != {"version", "classes"}
        or type(raw.get("version")) is not int or raw["version"] != 1
        or not isinstance(raw.get("classes"), dict)
    ):
        raise CensusError("invalid persisted correction_control")
    actual = set(raw["classes"])
    extra = actual - expected
    if extra:
        raise CensusError(
            "invalid persisted correction_control: inactive class row(s): "
            + ", ".join(sorted(extra))
        )
    rows: dict[str, dict[str, Any]] = {}
    for class_id, row in raw["classes"].items():
        if not isinstance(row, dict) or set(row) != {
            "reset_round", "reopen_count", "last_session_ref",
        }:
            raise CensusError(f"invalid correction_control row for {class_id!r}")
        reset = row["reset_round"]
        count = row["reopen_count"]
        last_round = review_state.get("last_round")
        if reset is not None and (
            type(reset) is not int or reset < 1
            or type(last_round) is not int or reset > last_round
        ):
            raise CensusError(f"invalid correction_control reset_round for {class_id!r}")
        if type(count) is not int or count < 0:
            raise CensusError(f"invalid correction_control reopen_count for {class_id!r}")
        if not _valid_session_ref(row["last_session_ref"]):
            raise CensusError(f"invalid correction_control last_session_ref for {class_id!r}")
        rows[class_id] = dict(row)
    for class_id in sorted(expected - actual):
        rows[class_id] = {
            "reset_round": None, "reopen_count": 0, "last_session_ref": None,
        }
    return {"version": 1, "classes": rows}


def correction_gates(
    active: Sequence[cc.TrackedClass], control: Mapping[str, Any], *, round_no: int,
) -> list[dict[str, Any]]:
    """Project the deterministic correction obligations for this caller round label."""
    rows = control["classes"]
    gates: list[dict[str, Any]] = []
    for item in sorted(active, key=lambda value: value.class_id):
        if not item.blocking:
            continue
        row = rows[item.class_id]
        start = (
            row["reset_round"] + 1
            if row["reset_round"] is not None else item.first_round
        )
        span = round_no - start + 1
        persistence = span > PERSISTENCE_CORRECTION_LIMIT
        reopen = row["reopen_count"] >= REOPEN_CORRECTION_LIMIT
        if persistence or reopen:
            reason = (
                "persistence+reopen" if persistence and reopen
                else "persistence" if persistence else "reopen"
            )
            gates.append({
                "class_id": item.class_id, "reason": reason,
                "span": span, "reopen_count": row["reopen_count"],
            })
    return gates


def advance_correction_control(
    control: Mapping[str, Any], *, after: cc.Lineage,
    round_no: int, phase: str, reopened_class_ids: Sequence[str] = (),
    session_ref: str | None = None, recalibrated: bool = False,
    replacement_successor_ids: Sequence[str] = (),
) -> dict[str, Any]:
    """Advance control only after canonical settlement has succeeded."""
    prior = control["classes"]
    reopened = set(reopened_class_ids)
    replacements = set(replacement_successor_ids)
    current_session = validated_session_ref(session_ref)
    rows: dict[str, dict[str, Any]] = {}
    for item in after.active():
        if item.class_id in replacements:
            row = {"reset_round": round_no, "reopen_count": 0, "last_session_ref": None}
        else:
            row = dict(prior.get(item.class_id, {
                "reset_round": None, "reopen_count": 0, "last_session_ref": None,
            }))
        if item.class_id in reopened:
            row["reopen_count"] += 1
        if phase == "final" and not item.blocking:
            row = {"reset_round": None, "reopen_count": 0, "last_session_ref": None}
        elif recalibrated:
            row = {"reset_round": round_no, "reopen_count": 0, "last_session_ref": None}
        elif item.blocking:
            # Current-attempt authority replaces stale authority even when absent or
            # malformed. A bad provider session must not poison the next lineage load.
            row["last_session_ref"] = current_session
        else:
            # Closed and advisory classes have no correction gate to reset. Keeping
            # their old session would let a later bound rebut manufacture a window.
            row["last_session_ref"] = None
        rows[item.class_id] = row
    return {"version": 1, "classes": rows}


def class_context(blocks: Iterable[str]) -> str:
    text = "\n\n".join(x for x in blocks if x)
    if len(text) > MAX_CLASS_CONTEXT_CHARS:
        raise CensusError(
            f"STATE-OVERSIZED: rendered class context is {len(text)} characters; "
            f"supported maximum is {MAX_CLASS_CONTEXT_CHARS}"
        )
    return text



def minted_record_ids(
    records: Sequence[dict[str, Any]], minted: Sequence[str],
) -> dict[int, str]:
    """Map staged record positions to IDs minted by the canonical class engine."""
    indexes = [i for i, row in enumerate(records) if row.get("op") == "replace"]
    indexes.extend(i for i, row in enumerate(records) if row.get("op") == "new")
    if len(indexes) != len(minted):
        raise CensusError("minted class count does not match class records")
    return dict(zip(indexes, minted, strict=True))


def register_status(
    records: Sequence[dict[str, Any]], minted_by_record: dict[int, str], *, phase: str,
) -> str:
    operations: list[str] = []
    for index, record in enumerate(records):
        op = record.get("op")
        if op == "new":
            operations.append(f"NEW {minted_by_record[index]}")
        elif op == "replace":
            operations.append(
                f"REPLACE {record.get('class_id')} -> {minted_by_record[index]}"
            )
        elif op in {"close", "reopen", "reclassify"}:
            operations.append(f"{op.upper()} {record.get('class_id')}")
    detail = ", ".join(operations) if operations else "NONE"
    return f"staged {phase} parsed — {detail}"


def register_from_records(
    records: Sequence[dict[str, Any]], *, mechanized: bool | None,
) -> cc.Register:
    new: list[cc.NewClass] = []
    transitions: list[cc.Transition] = []
    for row in records:
        if not isinstance(row, dict):
            raise CensusError("class record must be an object")
        op = row.get("op")
        row_mechanized = mechanized if mechanized is not None else (
            "pattern" in row or "pathspec" in row
        )
        if op == "new":
            allowed = (
                {"op", "invariant", "severity", "pattern", "pathspec"}
                if row_mechanized else {"op", "invariant", "severity", "procedure", "members"}
            )
            _exact(row, allowed, "new class record")
            if row.get("severity") not in cc.SEVERITIES:
                raise CensusError("invalid class severity")
            new.append(cc.NewClass(
                invariant=_bounded(row.get("invariant"), 1000, "class invariant"),
                severity=row.get("severity"),
                pattern=_bounded(row.get("pattern"), 2000, "pattern") if row_mechanized else None,
                pathspec=_bounded(row.get("pathspec"), 1000, "pathspec") if row_mechanized else None,
                procedure=None if row_mechanized else _bounded(row.get("procedure"), 2000, "procedure"),
                members=() if row_mechanized else _members(row.get("members")),
            ))
        elif op in {"close", "reopen", "reclassify", "replace"}:
            if op in {"close", "reopen"}:
                _exact(row, {"op", "class_id"}, "class transition record")
            elif op == "reclassify":
                _exact(row, {"op", "class_id", "severity"}, "class transition record")
            else:
                allowed = (
                    {"op", "class_id", "invariant", "severity", "pattern", "pathspec"}
                    if row_mechanized else {"op", "class_id", "invariant", "severity", "procedure", "members"}
                )
                _exact(row, allowed, "class replacement record")
            if op in {"reclassify", "replace"} and row.get("severity") not in cc.SEVERITIES:
                raise CensusError("invalid class severity")
            kind = {"close":"CLOSED", "reopen":"REOPEN", "reclassify":"RECLASSIFY", "replace":"REPLACE"}[op]
            transitions.append(cc.Transition(
                kind=kind, class_id=_bounded(row.get("class_id"), 120, "class id"),
                severity=row.get("severity"),
                invariant=(
                    _bounded(row.get("invariant"), 1000, "class invariant")
                    if op == "replace" else None
                ),
                pattern=(
                    _bounded(row.get("pattern"), 2000, "pattern")
                    if op == "replace" and row_mechanized else None
                ),
                pathspec=(
                    _bounded(row.get("pathspec"), 1000, "pathspec")
                    if op == "replace" and row_mechanized else None
                ),
                procedure=(
                    _bounded(row.get("procedure"), 2000, "procedure")
                    if op == "replace" and not row_mechanized else None
                ),
                members=(
                    _members(row.get("members"))
                    if op == "replace" and not row_mechanized else ()
                ),
            ))
        else:
            raise CensusError(f"unknown class operation {op!r}")
    return cc.Register(tuple(new), tuple(transitions))


def settle_state(state: dict[str, Any], settlement: dict[str, Any], *, phase: str,
                 snapshot: str, round_no: int, engine_name: str) -> dict[str, Any]:
    _validate_engine_name(engine_name, "/final_engine")
    old = {d["id"]: dict(d) for d in state.get("debt", []) if isinstance(d, dict) and d.get("id")}
    for update in settlement.get("debt_updates", []):
        item = old[update["id"]]
        item.update(status=update["status"], evidence=update["evidence"], last_round=round_no)
        if update["status"] == "open":
            item["reason"] = update["reason"]
        else:
            item.pop("reason", None)
    for item in settlement.get("debt", []):
        if item["id"] in old:
            raise CensusError(f"new debt reuses durable id {item['id']!r}")
        row = dict(item)
        row["source_ids"] = [
            source["source_id"] for source in settlement.get("source_dispositions", [])
            if source["governing_id"] == item["finding_id"]
        ]
        row["class_ids"] = [
            assessment["assessment_id"]
            for assessment in settlement.get("assessment_dispositions", [])
            if assessment["governing_id"] == item["finding_id"]
        ]
        class_ref = settlement.get("_finding_class_refs", {}).get(item["finding_id"])
        if class_ref and not class_ref.startswith("record:"):
            row["class_ids"].append(class_ref)
        row["class_ids"] = list(dict.fromkeys(row["class_ids"]))
        row["class_record_indexes"] = (
            [int(class_ref.split(":", 1)[1])]
            if class_ref and class_ref.startswith("record:") else []
        )
        row["first_round"] = round_no; row["last_round"] = round_no
        old[row["id"]] = row
    decision = transitions.after_debt(
        phase=phase, final_engine=state.get("final_engine"), engine=engine_name,
        blocking_debt=any(
            d.get("status") == "open" and d.get("severity") in BLOCKING
            for d in old.values()
        ),
    )
    out = dict(state)
    set_phase(out, decision.phase, final_engine=decision.final_engine)
    out.update(snapshot_digest=snapshot, debt=list(old.values()), last_round=round_no)
    out.pop("format_debt", None)
    out.pop("validation_debt", None)
    out.pop("staged_failure", None)
    out.pop("census_cache", None)
    out.pop("unbound_classes", None)
    out.pop("unbound_class_ids", None)
    return out


def trailer(
    state: dict[str, Any], *,
    failed_outcome: bool = False,
    class_first_rounds: Mapping[str, int] | None = None,
    reopened_class_ids: Sequence[str] = (),
    session_ref: str | None = None,
    round_label: int | None = None,
    correction_gates: Sequence[Mapping[str, Any]] = (),
) -> str:
    open_debt = [d for d in state.get("debt", []) if d.get("status") == "open"]
    debt = [d for d in open_debt if d.get("severity") in BLOCKING]
    phase = state.get("phase", "census")
    lines = [f"STRUCTURAL-PHASE: {phase}", f"STRUCTURAL-DEBT: {len(debt)} blocking open"]
    for gate in correction_gates:
        class_id = gate.get("class_id")
        target_debt = [
            row.get("id") for row in debt
            if class_id in row.get("class_ids", [])
        ]
        rebut = (
            f"; rebut with session_ref={trailer_diagnostic(session_ref)} "
            f"debt_id={trailer_diagnostic(target_debt[0])}"
            if session_ref and class_id in (class_first_rounds or {})
            and len(target_debt) == 1
            else ""
        )
        lines.append(
            f"CORRECTION-GATE: {trailer_diagnostic(gate.get('class_id'))} "
            f"reason={gate.get('reason')} span={gate.get('span')} "
            f"reopen-count={gate.get('reopen_count')} — load-bearing this round"
            f"{rebut}"
        )
    current_round = round_label if isinstance(round_label, int) else state.get("last_round")
    if isinstance(current_round, int) and class_first_rounds:
        debt_first_by_class: dict[str, int] = {}
        for item in open_debt:
            first = item.get("first_round")
            if not isinstance(first, int):
                continue
            for class_id in item.get("class_ids", []):
                if isinstance(class_id, str):
                    debt_first_by_class[class_id] = min(
                        first, debt_first_by_class.get(class_id, first),
                    )
        for class_id in sorted(class_first_rounds):
            first = class_first_rounds.get(class_id)
            if not isinstance(first, int):
                continue
            age = current_round - first + 1
            if age < PERSISTENCE_REBUT_ROUNDS:
                continue
            debt_first = debt_first_by_class.get(class_id)
            target_debt = [
                row.get("id") for row in debt
                if class_id in row.get("class_ids", [])
            ]
            rebut = (
                f"; rebut with session_ref={trailer_diagnostic(session_ref)} "
                f"debt_id={trailer_diagnostic(target_debt[0])}"
                if session_ref and len(target_debt) == 1 else ""
            )
            lines.append(
                f"PERSISTENCE: {trailer_diagnostic(class_id)} currently open; "
                f"round-label span {age} (first raised {first}, now "
                f"{current_round})"
                + (f", current debt open since {debt_first}" if debt_first is not None
                   else ", no governing debt is currently bound")
                + " — repeated correction may be unsatisfiable within this unit's "
                f"scope{rebut}"
            )
    reopened = sorted(dict.fromkeys(
        class_id for class_id in reopened_class_ids if isinstance(class_id, str)
    ))
    if reopened:
        lines.append(
            f"REOPEN-WAVE: {len(reopened)} previously closed class(es) reopened this "
            f"round: {', '.join(trailer_diagnostic(item) for item in reopened)} — "
            "re-arm any prior disposition and reassess scope before another correction"
        )
    validation_debt = state.get("validation_debt") or state.get("format_debt")
    if state.get("staged_failure"):
        failure = state["staged_failure"]
        if isinstance(failure, dict):
            role = failure.get("role", "unknown")
            kind = failure.get("kind", "unknown")
            message = failure.get("message", "staged review failed")
            lines.append(f"STRUCTURAL-ERROR: {trailer_diagnostic(message)}")
            lines.append(f"STRUCTURAL-FAILURE: role={role} kind={kind}")
            lines.append(f"CONVERGENCE: BLOCKED — staged {kind} failure did not settle.")
        else:
            # Version-1 state written before structured failure metadata.
            lines.append(f"STRUCTURAL-ERROR: {trailer_diagnostic(failure)}")
            lines.append("CONVERGENCE: BLOCKED — staged failure did not settle.")
    elif validation_debt:
        if isinstance(validation_debt, dict):
            role = validation_debt.get("role", "consolidation-validation-retry")
            kind = validation_debt.get("kind", "validation")
            message = validation_debt.get("message", "settlement validation rejected")
            lines.append(f"STRUCTURAL-ERROR: {trailer_diagnostic(message)}")
            lines.append(f"STRUCTURAL-FAILURE: role={role} kind={kind}")
        else:
            lines.append(f"STRUCTURAL-ERROR: {trailer_diagnostic(validation_debt)}")
        lines.append("CONVERGENCE: BLOCKED — staged validation debt remains open.")
    elif state.get("unbound_class_ids"):
        lines.append("CONVERGENCE: BLOCKED — class closure remains open.")
    elif phase == "final":
        owner = state.get("final_engine")
        suffix = f" engine={trailer_diagnostic(owner)}" if owner else ""
        lines.append(f"FINAL-REGRESSION: required{suffix}")
        lines.append("CONVERGENCE: BLOCKED — cold final regression is required.")
    elif phase == "clear" and not debt and not accepted_clear(state):
        lines.append(
            "FINAL-REGRESSION: required tier=strongest — no beta cold-final acceptance "
            "is bound to this snapshot"
        )
        lines.append(
            "CONVERGENCE: BLOCKED — an independent strongest-model cold final is required."
        )
    elif phase == "clear" and not debt and failed_outcome:
        lines.append("BETA-ACCEPTANCE: withheld — structural review is clear but outcome acceptance failed.")
        lines.append("CONVERGENCE: BLOCKED — repair the failed contract criteria and review again.")
    elif phase == "clear" and not debt:
        record = state["acceptance"]
        lines.append(
            "BETA-ACCEPTANCE: "
            + ("custom-override (not beta-qualified)" if record["custom_override"]
               else "qualified")
            + f" engine={routing_value(record['engine'])}"
            f" model={routing_value(record['model'])}"
            f" effort={routing_value(record['effort'])}"
            f" policy={routing_value(record['policy'])}"
        )
        lines.append("CONVERGENCE: NOT-BLOCKED — staged structural debt is clear.")
    else:
        lines.append("CONVERGENCE: BLOCKED — staged structural debt remains open.")
    return "\n".join(lines)


# A reference in prose ("see C1.") is not another declaration.
_NAMED_ID = r"(?:AC|C)-?[0-9]+"
_CRITERION = re.compile(
    rf"(?:(?<!\w)(?={_NAMED_ID}:)|(?:^|(?<=\.))[ \t]*(?:[-*] )?)"
    rf"({_NAMED_ID})[:.)](?=[ \t\r]|$)", re.M,
)
_OBSERVATION = re.compile(rf"({_NAMED_ID}|[0-9]+)[:.)](?=\s|$)")
_SENTENCE_END = re.compile(rf"\.\s+(?={_OBSERVATION.pattern})")


def _criterion_text(contract: str) -> str:
    # Quoted prose references are not declarations. Preserve line coordinates,
    # including standalone or Markdown-styled IDs whose meaning is ambiguous.
    def quoted(match: re.Match[str]) -> str:
        content = match[0][1:-1]
        # Only mask IDs following introductory prose in this phrase. Later
        # sentences remain visible to both inventory and duplicate checks.
        boundary = re.search(r"[.!?;]\s", content)
        phrase = content[:boundary.start()] if boundary else content
        first = re.search(rf"\b{_NAMED_ID}\b", phrase)
        if not first or not re.fullmatch(r"[^\W_][\w, \t-]*[ \t]", phrase[:first.start()]):
            return match[0]
        masked = re.sub(rf"\b{_NAMED_ID}\b", " ", phrase)
        return match[0][0] + masked + match[0][1 + len(phrase):]

    # A measurement such as 6" cannot open a quoted span across a declaration.
    return re.sub(r'(?<!\w)(?:"[^"|\n]*"|“[^”|\n]*”|`[^`|\n]*`)(?!\w)', quoted, contract)


def _declaration_text(text: str) -> str:
    # A Markdown table row cites criteria; it never declares one (#198). Blank the
    # row so line coordinates hold. Its IDs stay visible to the ambiguity check.
    return "\n".join("" if line.lstrip().startswith("|") else line for line in text.split("\n"))


def validate_criterion_declarations(contract: str) -> None:
    seen: dict[str, int] = {}
    for number, line in enumerate(_declaration_text(_criterion_text(contract)).split("\n"), 1):
        for label in _CRITERION.findall(line):
            if label in seen:
                raise ValueError(f"Duplicate frozen ID {label} on lines {seen[label]} and {number}. "
                                 "Give each criterion a unique ID before starting round 1.")
            seen[label] = number


def _criterion_ids(contract: str, intent: str) -> list[str]:
    """A caller may identify an existing flat numbered list, never renumber it."""
    contract = _criterion_text(contract)
    named = _CRITERION.findall(_declaration_text(contract))
    # A differently formatted ID must not silently shrink the inventory.
    # Only letters and numbers join tokens. Markdown can use underscores for emphasis.
    possible = re.findall(rf"(?<![^\W_]){_NAMED_ID}(?![^\W_])", contract)
    if set(possible).difference(named):
        return []
    if "Acceptance: numbered items" not in intent.splitlines():
        return named
    if named or "```" in contract or "~~~" in contract:
        return []
    labels = []
    for line in contract.split("\n"):
        if not line.strip():
            continue
        item = re.match(r"([0-9]+)\. +\S", line)
        if item:
            if item[1] != str(len(labels) + 1):
                return []
            labels.append(item[1])
        elif labels or re.match(r"\s*[0-9]+[.):]", line):
            return []
    return labels


def _supported_rows(
    rows: list[dict[str, Any]], contract_text: str, observations: str,
    *, head_id: str | None = None, diagnostics: list[str] | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    """Reconcile report credit without modifying the reviewer's audit rows."""
    labels = Counter(_criterion_ids(contract_text, observations))
    assessed = Counter(row["criterion"] for row in rows)
    notes = diagnostics if diagnostics is not None else []
    if not labels:
        notes.append("No unambiguous frozen IDs. Use the agreed labels or identify a single "
                     "flat numbered plan list with 'Acceptance: numbered items' in diff_intent.")
    for key, count in labels.items():
        if count > 1:
            notes.append(f"Duplicate frozen ID {key}. Owner clarification requires a new contract lineage.")
        if key not in assessed:
            notes.append(f"Missing assessment for {key}. Supply {key}: <observed result> and request reassessment.")
    for key in sorted(assessed.keys() - labels.keys()):
        notes.append("Unknown assessment ID " + " ".join(key.splitlines()) + ". Use the exact frozen ID.")

    def reading(text: str) -> str:
        value = " ".join(text.split()).removesuffix(".")
        return value[:1].lower() + value[1:]

    candidates = []
    supplied: dict[str, list[str]] = {}
    for line in observations.split("\n"):
        line = line.strip()
        if line.lower().startswith("candidate:"):
            candidates.append(line.partition(":")[2].strip())
            continue
        # Consume the tag before looking for a sentence boundary (including C1.).
        start = 0
        while start < len(line):
            tag = _OBSERVATION.match(line, start)
            key = tag[1] if tag else ""
            start = tag.end() if tag else start
            end = _SENTENCE_END.search(line, start)
            supplied.setdefault(key, []).append(reading(line[start:end.start() if end else None]))
            start = end.end() if end else len(line)

    projected = []
    for row in rows:
        key = row["criterion"]
        if row["status"] == "PASS":
            values = supplied.get(key, [])
            if len(labels) == 1 and set(supplied) == {""} and not key.isdigit():
                values = supplied[""]
            value = reading(row["observed"])
            if labels[key] != 1 or assessed[key] != 1:
                gap = "No unique matching frozen criterion and assessment."
            elif not head_id:
                gap = "Commit the candidate and evaluate that revision for outcome credit."
            elif not candidates:
                gap = "Missing Candidate: line. Supply Candidate: <full reviewed commit hash> on its own line."
            elif candidates != [head_id]:
                gap = "Candidate mismatch. Rerun on the reviewed revision and supply exactly one Candidate: hash."
            elif len(values) > 1:
                gap = f"Conflicting or repeated observations. Supply one current {key}: result."
            elif (not values or len(values[0].split()) < 2
                  or re.fullmatch(r"(?:all )?(?:[\d,]+ )?(?:tests? |suite )?passed(?: in .*)?",
                                  values[0], re.I)):
                gap = f"Supply {key}: <specific observed result> in current diff_intent and quote it exactly."
            elif len(values[0]) > sp.MAX_SUMMARY_CHARS:
                gap = (f"Shorten {key} to {sp.MAX_SUMMARY_CHARS} characters or fewer. "
                       "Put supporting details on separate lines.")
            elif values != [value]:
                gap = (f"PASS quote differs from {key}. Check the full observation and evidence. "
                       "If only the quote differs after a clear final, use a higher round "
                       "with unchanged evidence, snapshot and review settings for cold reassessment. "
                       "Omit already applied exempt additions. With matching committed "
                       "scope, correcting diff_intent alone also goes to a fresh final.")
            else:
                gap = None
            if gap:
                row = dict(row, status="UNVERIFIED", gap=gap)
        projected.append(row)
    return projected, bool(labels and labels == assessed and max(labels.values()) == 1)


def _render_outcome(
    settlement: dict[str, Any], state: dict[str, Any] | None,
    contract_text: str, observations: str, head_id: str | None = None,
) -> tuple[str, str]:
    """Describe the current final only. Never update debt or clearance here."""
    assessment = settlement.get("outcome")
    if not assessment:
        return "UNVERIFIED", "Outcome acceptance: UNVERIFIED — no frozen criteria were assessed."
    notes: list[str] = []
    rows, exact = _supported_rows(assessment["criteria"], contract_text, observations,
                                  head_id=head_id, diagnostics=notes)
    qualified = bool(state and accepted_clear(state) and not state["acceptance"]["custom_override"])
    if any(row["status"] == "FAIL" for row in rows):
        status = "FAIL"
    elif (qualified and exact and rows and assessment["complete"] and assessment["constraints_met"]
          and all(row["status"] == "PASS" for row in rows)):
        status = "PASS"
    else:
        status = "UNVERIFIED"
    lines = [f"Outcome acceptance: {status}"]
    lines.extend(notes[:500])  # Same bound as the final's criterion rows.
    if len(notes) > 500:
        lines.append(f"{len(notes) - 500} more coverage issues. Check the full frozen inventory.")
    if status == "UNVERIFIED":
        lines.append("Collect missing evidence before requesting a higher round on this lineage. "
                     "Leave future observations with the project. A gap alone requires no code change.")
    if not qualified:
        lines.append("The candidate lacks a qualified clear final.")
    if not rows or not assessment["complete"] or not assessment["constraints_met"]:
        summary = next(row["summary"] for row in settlement["coverage"]
                       if row["id"] == "tests-acceptance")
        lines.append("Coverage or constraints incomplete — " + " ".join(summary.splitlines()))
    for row in rows:
        line = (f"- {row['status']} · {row['criterion']} — expected {row['expected']} · "
                f"observed {row['observed']} · gap {row['gap']}")
        lines.append(" ".join(line.splitlines()))
    return status, "\n".join(lines)


def render_review(
    settlement: dict[str, Any], state: dict[str, Any] | None = None, *,
    rejected_payloads: Sequence[Mapping[str, Any]] = (),
    branch_final: bool = False, contract_text: str = "", observations: str = "",
    head_id: str | None = None,
) -> str:
    """Restore the stable human response while JSON remains in Review.raw/audit state."""
    findings = list(settlement.get("findings", []))
    if state is not None:
        current = {row.get("id"): dict(row) for row in findings}
        rendered: list[dict[str, Any]] = []
        consumed: set[str] = set()
        for debt in state.get("debt", []):
            if debt.get("status") != "open":
                continue
            fid = debt.get("finding_id")
            row = dict(current.get(fid, {}))
            row.update(debt)
            rendered.append(row)
            consumed.add(fid)
        rendered.extend(row for fid, row in current.items() if fid not in consumed)
        findings = rendered

    def rows(items: list[dict[str, Any]]) -> str:
        if not items:
            return "Nothing notable."
        return "\n".join(
            f"- [{f['severity']}] {f['summary']}"
            + (f" — remains open: {f['reason']}" if f.get("reason") else "")
            + (f" [classes: {', '.join(f['class_ids'])}]" if f.get("class_ids") else "")
            + f" ({', '.join(f['evidence'])})"
            for f in items
        )

    improvements = [
        f"- [{f['severity']}] {f.get('remedy') or f.get('reason') or 'Resolve the cited debt.'}"
        for f in findings
    ]
    gaps = "Nothing notable."
    if rejected_payloads:
        count = len(rejected_payloads)
        gaps = (
            f"The accepted settlement followed {count} earlier rejected staged "
            f"payload{'s' if count != 1 else ''}. None of the rejected payloads' "
            "class or debt operations were applied; only the final accepted payload "
            "settled."
        )
        diagnostics = [
            row.get("validation_issue") for row in rejected_payloads
            if isinstance(row.get("validation_issue"), str)
        ]
        if diagnostics:
            rendered = "\n\n".join(
                rendered_diagnostic(bounded_diagnostic(issue, 1_600))
                for issue in diagnostics[:3]
            )
            gaps += f"\n\nValidation diagnostics:\n\n{rendered}"
    works = "Nothing notable."
    if branch_final:
        status, outcome = _render_outcome(settlement, state, contract_text, observations, head_id)
        if status == "PASS":
            works = outcome
        else:
            gaps = outcome if not rejected_payloads else outcome + "\n\n" + gaps
    return "\n\n".join((
        "## What works\n\n" + works,
        "## What doesn't work\n\n" + rows(findings),
        "## Risks\n\nNothing notable.",
        "## Gaps\n\n" + gaps,
        "## Improvements\n\n" + ("\n".join(improvements) if improvements else "Nothing notable."),
    ))


def anchor_coordinates(anchor: str) -> tuple[str, int, int] | None:
    """Parse one accepted anchor into path and inclusive line coordinates."""
    path, sep, raw_line = anchor.rpartition(":")
    raw_start, dash, raw_end = raw_line.partition("-")
    raw_end = raw_end if dash else raw_start
    if (
        not sep or not raw_start.isdigit() or not raw_end.isdigit()
        or int(raw_start) < 1 or int(raw_end) < int(raw_start)
    ):
        return None
    return path, int(raw_start), int(raw_end)


def resolve_anchors(
    value: Any, *, root: Any, plan_lines: int | None = None,
    trusted_roots: dict[str, Any] | None = None,
) -> None:
    """Resolve every evidence array and report all independent bad anchors together."""
    from pathlib import Path
    base = Path(root).resolve()
    issues: list[str] = []
    for pointer, anchor in _walk_evidence(value):
        # `path:start-end` is accepted alongside `path:line`. The prompt asks
        # reviewers to quote the offending *lines*, so a range is the natural
        # citation for a multi-line defect and engines emit one unprompted.
        coordinates = anchor_coordinates(anchor)
        if coordinates is None:
            issues.append(f"{pointer}: unresolvable evidence anchor {anchor!r}")
            continue
        path, _, line = coordinates
        # Bound-check the END: a range ending inside the file starts inside it.
        if path == "plan":
            if plan_lines is None or line > plan_lines:
                issues.append(f"{pointer}: unresolvable plan anchor {anchor!r}")
            continue
        relative = Path(path)
        if relative.is_absolute() or ".." in relative.parts:
            issues.append(f"{pointer}: unresolvable repository anchor {anchor!r}")
            continue
        if trusted_roots and "repository" in trusted_roots and (
            not relative.parts or relative.parts[0] != "repository"
        ):
            issues.append(
                f"{pointer}: repository evidence anchor requires repository/ prefix: {anchor!r}"
            )
            continue
        anchor_base = base
        if trusted_roots and relative.parts and relative.parts[0] in trusted_roots:
            anchor_base = Path(trusted_roots[relative.parts[0]]).resolve()
            relative = Path(*relative.parts[1:])
            if not relative.parts:
                issues.append(f"{pointer}: unresolvable repository anchor {anchor!r}")
                continue
        target = anchor_base / relative
        try:
            cursor = anchor_base
            for part in relative.parts:
                cursor = cursor / part
                if cursor.is_symlink():
                    raise OSError("symlink evidence anchors are not snapshot paths")
            resolved = target.resolve(strict=True)
            if not resolved.is_relative_to(anchor_base):
                raise OSError("evidence anchor escapes snapshot")
            count = sum(1 for _ in resolved.open("r", encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            issues.append(f"{pointer}: unresolvable repository anchor {anchor!r}")
            continue
        if line > count:
            issues.append(f"{pointer}: out-of-range repository anchor {anchor!r}")
    if issues:
        ordered = sorted(dict.fromkeys(issues))
        shown = ordered[:sp.MAX_ISSUES]
        if len(ordered) > sp.MAX_ISSUES:
            shown.append(
                f"/: {len(ordered) - sp.MAX_ISSUES} additional anchor errors omitted"
            )
        raise CensusError("\n".join(shown)[:sp.MAX_ISSUE_CHARS])


def _walk_evidence(value: Any, pointer: str = ""):
    if isinstance(value, dict):
        for key, child in value.items():
            # Materialized settlement debt mirrors governing-finding evidence;
            # report only the model-owned finding pointer the retry can repair.
            if not pointer and key == "debt":
                continue
            escaped = str(key).replace("~", "~0").replace("/", "~1")
            child_pointer = f"{pointer}/{escaped}"
            if key in {"evidence", "assessment_evidence"} and isinstance(child, list):
                for index, anchor in enumerate(child):
                    yield f"{child_pointer}/{index}", anchor
            else:
                yield from _walk_evidence(child, child_pointer)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _walk_evidence(child, f"{pointer}/{index}")



def _exact(row: Any, keys: set[str], label: str) -> None:
    if not isinstance(row, dict):
        raise CensusError(f"invalid {label} fields: expected an object with {sorted(keys)}")
    actual = set(row)
    if actual != keys:
        raise CensusError(
            f"invalid {label} fields: missing {sorted(keys - actual)}, "
            f"unexpected {sorted(actual - keys)}; expected exactly {sorted(keys)}"
        )


def _bounded(value: Any, cap: int, label: str) -> str:
    if (
        not isinstance(value, str) or not value.strip() or len(value) > cap
        or "\n" in value or "\r" in value
    ):
        raise CensusError(f"{label} must be 1..{cap} characters")
    return value


def _members(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not 1 <= len(value) <= 100:
        raise CensusError("class members must contain 1..100 stable member ids")
    members = tuple(_bounded(item, 120, "class member id") for item in value)
    if len(set(members)) != len(members):
        raise CensusError("class member ids must be unique")
    try:
        cc.validate_member_inventory(members)
    except cc.RegisterError as exc:
        raise CensusError(str(exc)) from exc
    return members
