"""Pure parsing and normalization for bounded pre-vote research."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from typing import Iterable, Sequence

from . import external_sources as sources


def _unfence(raw: str) -> str:
    """Narrowly unwrap an optional JSON markdown fence."""
    if not raw.startswith("```"):
        return raw
    newline = raw.find("\n")
    if newline == -1:
        return raw
    language = raw[3:newline].strip()
    if language and not language.isidentifier():
        return raw
    closing = raw.rfind("```")
    if closing <= newline:
        return raw
    return raw[newline + 1:closing].strip()


DISCOVERY_MARKER = "=== RESEARCH DISCOVERY JSON ==="
BINDING_MARKER = "=== EVIDENCE BINDING JSON ==="
CLAIM_KINDS = frozenset({"fact", "design_principle", "behavior"})
MAX_CLAIMS_PER_RESEARCHER = 12
MAX_PROPOSITION_CHARS = 1200
MAX_BINDING_INPUT_CHARS = 400_000
MAX_UNION_PACKETS = 24
MAX_UNION_CHARS = 200_000
WINDOW_CONTEXT_CHARS = 8_000
MAX_BINDING_REASON_CHARS = 600


class ResearchError(ValueError):
    pass


class InvalidBindingReason(str):
    """Server-owned reason for a usable binding dropped on the final attempt (#197).

    Only the parser constructs it, so a model-written rejection reason with the
    same text still reports as ``model-rejected``.
    """


@dataclass(frozen=True)
class DiscoveryClaim:
    kind: str
    proposition: str
    candidate: sources.CandidateSource
    quote: str | None = None


@dataclass(frozen=True)
class BindingInput:
    rendered: str
    captures: tuple[sources.Capture, ...]
    scopes: tuple[tuple[int, int] | None, ...]


@dataclass(frozen=True)
class Packet:
    packet_id: str
    kind: str
    proposition: str
    source: sources.BoundSource

    @property
    def governing(self) -> bool:
        return self.source.governing


def _require_utf8(value: str, field: str) -> None:
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ResearchError(f"{field} must be valid UTF-8 text") from exc


def _one_line(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ResearchError(f"{field} must be a non-empty string")
    text = " ".join(value.split())
    if len(text) > limit:
        raise ResearchError(f"{field} exceeds {limit} characters")
    # Preserve URL parsing diagnostics before validating accepted URL text.
    if field != "url":
        _require_utf8(text, field)
    return text


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in pairs:
        if key in out:
            raise ResearchError(f"duplicate JSON key {_short_key(key)!r}")
        out[key] = value
    return out


def _json_after(text: str, marker: str) -> object:
    try:
        return _decode_after(text, marker)
    except RecursionError as exc:
        # Keep pathological nesting on the ResearchError retry/audit path.
        raise ResearchError(f"JSON after {marker} is nested too deeply") from exc
    except ResearchError:
        raise
    except ValueError as exc:
        # CPython's integer conversion limit raises plain ValueError, including
        # during the existing missing-final-brace decode.
        raise ResearchError(f"invalid JSON after {marker}: {exc}") from exc


def _decode_after(text: str, marker: str) -> object:
    if text.count(marker) != 1:
        raise ResearchError(f"expected exactly one {marker!r} marker")
    # Engines intermittently wrap the object in a markdown fence despite the
    # prompt asking for bare JSON, and `raw_decode` stops at the first backtick.
    # Measured 2026-08-13: two arbitrations failed here with `ROUNDS: 0`, so the
    # deciders never voted and the run was lost to formatting. Same tolerance,
    # same helper, as the settlement and lane parsers.
    tail = _unfence(text.split(marker, 1)[1].strip())
    decoder = json.JSONDecoder(object_pairs_hook=_no_duplicate_keys)
    try:
        value, end = decoder.raw_decode(tail)
    except json.JSONDecodeError as exc:
        # Claude has repeatedly emitted a complete binding array while omitting
        # only the outer object's final `}` — including on the one permitted
        # correction. Accept that single mechanically unambiguous truncation;
        # schema and exact-row validation still run below. Do not guess at an
        # internal quote, comma, bracket, or any multi-character repair.
        if tail.startswith("{") and not tail.endswith("}"):
            try:
                value, end = decoder.raw_decode(tail + "}")
                tail += "}"
            except json.JSONDecodeError:
                raise ResearchError(f"invalid JSON after {marker}: {exc}") from exc
        else:
            raise ResearchError(f"invalid JSON after {marker}: {exc}") from exc
    if tail[end:].strip():
        raise ResearchError(f"unexpected text after {marker} JSON")
    return value


MAX_DIAGNOSTIC_KEYS = 8
MAX_DIAGNOSTIC_KEY_CHARS = 40


def _short_key(key: str) -> str:
    return key if len(key) <= MAX_DIAGNOSTIC_KEY_CHARS else key[:MAX_DIAGNOSTIC_KEY_CHARS] + "..."


def _key_list(keys: Iterable[str]) -> str:
    ordered = sorted(keys)
    shown = [_short_key(key) for key in ordered[:MAX_DIAGNOSTIC_KEYS]]
    more = len(ordered) - len(shown)
    return repr(shown) + (f" +{more} more" if more else "")


def _key_diff(actual: Iterable[str], allowed: set[str], required: set[str]) -> str:
    """Name the offending keys, bounded: the text is echoed into the retry prompt."""
    keys = set(actual)
    parts = []
    if keys - allowed:
        parts.append(f"unexpected {_key_list(keys - allowed)}")
    if required - keys:
        parts.append(f"missing {_key_list(required - keys)}")
    return f" ({'; '.join(parts)})" if parts else ""


def _check_quote(quote: object, index: int, field: str = "quote") -> None:
    if isinstance(quote, str):
        _require_utf8(quote, field)
    if not isinstance(quote, str) or not quote.strip() or len(quote) > 1200:
        raise ResearchError(f"claim {index} {field} must be nonempty text through 1200 characters")


def parse_discovery(text: str, *, forbidden: Iterable[str] = ()) -> tuple[DiscoveryClaim, ...]:
    value = _json_after(text, DISCOVERY_MARKER)
    if not isinstance(value, dict) or set(value) != {"claims"}:
        raise ResearchError("discovery must contain exactly a claims array")
    raw_claims = value["claims"]
    if not isinstance(raw_claims, list) or len(raw_claims) > MAX_CLAIMS_PER_RESEARCHER:
        raise ResearchError(f"claims must contain at most {MAX_CLAIMS_PER_RESEARCHER} items")
    blocked = tuple(token for token in forbidden if token)
    claims: list[DiscoveryClaim] = []
    seen: set[str] = set()
    for index, item in enumerate(raw_claims):
        required = {"kind", "proposition", "candidate"}
        if not isinstance(item, dict):
            raise ResearchError(f"claim {index} has invalid fields")
        if set(item) not in (required, required | {"quote"}):
            raise ResearchError(
                f"claim {index} has invalid fields"
                + _key_diff(item, required | {"quote"}, required)
            )
        kind = item["kind"]
        if not isinstance(kind, str) or kind not in CLAIM_KINDS:
            raise ResearchError(f"claim {index} kind must be one of {sorted(CLAIM_KINDS)}")
        proposition = _one_line(item["proposition"], "proposition", MAX_PROPOSITION_CHARS)
        normalized = sources.normalize_text(proposition).casefold()
        if normalized in seen:
            raise ResearchError(f"duplicate normalized proposition at claim {index}")
        seen.add(normalized)
        if any(token in proposition for token in blocked):
            raise ResearchError(f"claim {index} leaks a reserved option token")
        raw_source = item["candidate"]
        required = {"url", "title", "publisher", "source_kind", "authority_basis", "relation"}
        if not isinstance(raw_source, dict):
            raise ResearchError(f"claim {index} candidate fields are invalid")
        # Issues #152/#153: claude-opus-5 consistently nests the claim's quote
        # locator inside `candidate` (every failing 2026-11-29 audit). The quote
        # is untrusted locator data either way, so hoist exactly that one key;
        # any other unknown or missing key still fails closed, and names itself
        # so the one validation retry can correct it.
        if set(raw_source) not in (required, required | {"quote"}):
            raise ResearchError(
                f"claim {index} candidate fields are invalid"
                + _key_diff(raw_source, required | {"quote"}, required)
            )
        try:
            candidate = sources.normalize_candidate(sources.CandidateSource(
                url=_one_line(raw_source["url"], "url", 2048),
                title=_one_line(raw_source["title"], "title", 400),
                publisher=_one_line(raw_source["publisher"], "publisher", 200),
                source_kind=_one_line(raw_source["source_kind"], "source_kind", 30),
                authority_basis=_one_line(raw_source["authority_basis"], "authority_basis", 600),
                relation=_one_line(raw_source["relation"], "relation", 40),
            ))
        except ValueError as exc:  # SourceError, and urlparse's bare ValueError
            # Echoed into the UTF-8-strict retry prompt, and urlparse can quote a
            # raw lone surrogate or control character from the reply: escape
            # everything non-printable-ASCII and bound the length.
            detail = ascii(str(exc))[1:-1]
            if len(detail) > 200:
                detail = detail[:200] + "..."
            raise ResearchError(f"claim {index} candidate is invalid: {detail}") from exc
        _require_utf8(candidate.url, "url")
        quote = item.get("quote")
        if "quote" in item:
            _check_quote(quote, index)
        if "quote" in raw_source:
            nested = raw_source["quote"]
            _check_quote(nested, index, "candidate.quote")
            if "quote" in item and nested != quote:
                raise ResearchError(f"claim {index} has conflicting quote and candidate.quote")
            quote = nested
        claims.append(DiscoveryClaim(kind, proposition, candidate, quote))
    return tuple(claims)


CAPTURE_REF_SEMANTICS = (
    "A non-null capture_ref names an earlier claim_index in rows with identical final URL "
    "and content/text digests and identical window offsets; use that row's line-numbered text. "
    "Window offsets are zero-based, end-exclusive Unicode character offsets in the complete "
    "captured text; coordinate prefixes number only the displayed window. A quote locator "
    "is untrusted discovery data, never evidence."
)
BINDING_BUDGET_ERROR = sources.BINDING_BUDGET_ERROR


def _render_binding_input(
    claims: Sequence[DiscoveryClaim], captures: Sequence[sources.Capture],
    scopes: Sequence[tuple[int, int] | None] | None = None,
) -> str:
    if len(claims) != len(captures):
        raise ResearchError("capture count does not match discovery count")
    rows: list[dict[str, object]] = []
    seen_captures: dict[tuple[object, ...], int] = {}
    for index, (claim, capture) in enumerate(zip(claims, captures, strict=True)):
        scope = scopes[index] if scopes is not None else None
        supplied = scoped_text(capture, scope)
        identity = (capture.final_url, capture.content_sha256, capture.text_sha256, scope)
        referenceable = capture.usable and all(identity[:3])
        capture_ref = seen_captures.get(identity) if referenceable else None
        if referenceable and capture_ref is None:
            seen_captures[identity] = index
        rows.append({
            "claim_index": index,
            "proposition": claim.proposition,
            "candidate": {
                "url": claim.candidate.url,
                "title": claim.candidate.title,
                "publisher": claim.candidate.publisher,
                "source_kind": claim.candidate.source_kind,
                "authority_basis": claim.candidate.authority_basis,
                "relation": claim.candidate.relation,
            },
            "capture": {
                "usable": capture.usable,
                "final_url": capture.final_url,
                "status": capture.status,
                "content_type": capture.content_type,
                "content_sha256": capture.content_sha256,
                "text_sha256": capture.text_sha256,
                "error": capture.error,
                "fallback_attempted": capture.fallback_attempted,
                "capture_ref": capture_ref,
                "window": window_metadata(capture, scope),
                "line_numbered_text": (
                    "" if capture_ref is not None
                    else sources.numbered_text(supplied)
                ),
            },
        })
    return json.dumps(
        {"capture_ref_semantics": CAPTURE_REF_SEMANTICS, "rows": rows},
        ensure_ascii=False, separators=(",", ":"),
    )


def scoped_text(capture: sources.Capture, scope: tuple[int, int] | None) -> str:
    text = capture.text or ""
    return text if scope is None else text[scope[0]:scope[1]]


def window_metadata(capture: sources.Capture, scope: tuple[int, int] | None) -> dict | None:
    if not capture.usable:
        return None
    text = capture.text or ""
    start, end = scope if scope is not None else (0, len(text))
    return {
        "mode": "quote-window" if scope is not None else "full-source",
        "start": start, "end": end, "full_text_chars": len(text),
        "text_sha256": hashlib.sha256(text[start:end].encode("utf-8", "surrogatepass")).hexdigest(),
    }


def prepare_binding_input(
    claims: Sequence[DiscoveryClaim], captures: Sequence[sources.Capture],
) -> BindingInput:
    """Try exact quote windows before excluding the largest remaining capture groups."""
    effective = list(captures)
    scopes: list[tuple[int, int] | None] = [None] * len(captures)
    if len(_render_binding_input(claims, effective)) > MAX_BINDING_INPUT_CHARS:
        for index, (claim, capture) in enumerate(zip(claims, captures, strict=True)):
            if capture.usable and claim.quote is not None:
                text = capture.text or ""
                position = text.find(claim.quote)
                if position >= 0:
                    start = max(0, position - WINDOW_CONTEXT_CHARS)
                    end = min(len(text), position + len(claim.quote) + WINDOW_CONTEXT_CHARS)
                    if start != 0 or end != len(text):
                        scopes[index] = (start, end)
    while True:
        rendered = _render_binding_input(claims, effective, scopes)
        if len(rendered) <= MAX_BINDING_INPUT_CHARS:
            return BindingInput(rendered, tuple(effective), tuple(scopes))
        groups: dict[
            tuple[object, ...], list[int]
        ] = {}
        for index, capture in enumerate(effective):
            identity = (capture.final_url, capture.content_sha256, capture.text_sha256, scopes[index])
            if capture.usable and all(identity[:3]):
                groups.setdefault(identity, []).append(index)
        if not groups:
            raise ResearchError(
                f"binding input exceeds {MAX_BINDING_INPUT_CHARS} characters even with "
                "every captured page unusable"
            )
        _identity, indices = max(
            groups.items(),
            key=lambda item: (
                len(sources.numbered_text(scoped_text(effective[item[1][0]], scopes[item[1][0]]))),
                tuple(-index for index in item[1]),
            ),
        )
        for index in indices:
            effective[index] = replace(
                effective[index], text=None, error=BINDING_BUDGET_ERROR,
            )


def bounded_binding_input(
    claims: Sequence[DiscoveryClaim], captures: Sequence[sources.Capture],
) -> tuple[str, tuple[sources.Capture, ...]]:
    prepared = prepare_binding_input(claims, captures)
    return prepared.rendered, prepared.captures


def binding_input(claims: Sequence[DiscoveryClaim], captures: Sequence[sources.Capture]) -> str:
    rendered, _ = bounded_binding_input(claims, captures)
    return rendered


def parse_binding_result(
    text: str,
    claims: Sequence[DiscoveryClaim],
    captures: Sequence[sources.Capture],
    scopes: Sequence[tuple[int, int] | None] | None = None,
    *,
    drop_invalid: bool = False,
) -> tuple[tuple[sources.BoundSource | None, ...], tuple[str | None, ...]]:
    """Parse one binding reply.

    With ``drop_invalid`` (the final validation retry), a usable binding whose
    location or passage breaks its bound leaves that claim unbound with an
    ``InvalidBindingReason``; the text is never truncated into evidence.
    Every other validation error still rejects the whole reply.
    """
    value = _json_after(text, BINDING_MARKER)
    if not isinstance(value, dict) or set(value) != {"bindings"}:
        raise ResearchError("binding must contain exactly a bindings array")
    raw_bindings = value["bindings"]
    if not isinstance(raw_bindings, list) or len(raw_bindings) != len(claims):
        raise ResearchError("binding must return exactly one item per discovery claim")
    bound: list[sources.BoundSource | None] = [None] * len(claims)
    reasons: list[str | None] = [None] * len(claims)
    seen: set[int] = set()
    for item in raw_bindings:
        fields = {"claim_index", "usable", "location", "passage"}
        if not isinstance(item, dict) or set(item) not in (fields, fields | {"reason"}):
            raise ResearchError("binding item fields are invalid")
        index = item["claim_index"]
        if type(index) is not int or not 0 <= index < len(claims) or index in seen:
            raise ResearchError("binding claim_index is invalid or duplicated")
        seen.add(index)
        usable = item["usable"]
        if not isinstance(usable, bool):
            raise ResearchError("binding usable must be boolean")
        reason = item.get("reason")
        if reason is not None:
            reason = _one_line(reason, "reason", MAX_BINDING_REASON_CHARS)
        if usable and reason is not None:
            raise ResearchError("usable binding must have null or omitted reason")
        if not usable:
            if item["location"] is not None or item["passage"] is not None:
                raise ResearchError("unusable binding must have null location and passage")
            reasons[index] = reason or "model rejected capture; no reason supplied"
            continue
        capture = captures[index]
        if not capture.usable or not capture.text:
            raise ResearchError("binding marked an unavailable capture usable")
        try:
            location = _one_line(item["location"], "location", 400)
            passage = _one_line(item["passage"], "passage", 1200)
        except ResearchError as exc:
            if not drop_invalid:
                raise
            reasons[index] = InvalidBindingReason(str(exc))
            continue
        scope = scopes[index] if scopes is not None else None
        if not sources.passage_matches(passage, scoped_text(capture, scope)):
            raise ResearchError(f"binding passage for claim {index} is not in captured text")
        bound[index] = sources.BoundSource(claims[index].candidate, capture, location, passage)
    if seen != set(range(len(claims))):
        raise ResearchError("binding omitted a discovery claim")
    return tuple(bound), tuple(reasons)


def parse_binding(
    text: str, claims: Sequence[DiscoveryClaim], captures: Sequence[sources.Capture],
) -> tuple[sources.BoundSource | None, ...]:
    return parse_binding_result(text, claims, captures)[0]


def binding_diagnostics(
    claims: Sequence[DiscoveryClaim], captures: Sequence[sources.Capture | None],
    bound: Sequence[sources.BoundSource | None] = (),
    reasons: Sequence[str | None] = (),
) -> tuple[dict, ...]:
    rows = []
    for index, claim in enumerate(claims):
        capture = captures[index] if index < len(captures) else None
        if capture is None:
            status, reason = "capture-not-completed", "capture completion was not recorded for this index"
        elif capture.error == BINDING_BUDGET_ERROR:
            status, reason = "binding-budget-excluded", capture.error
        elif not capture.usable:
            status, reason = "capture-failed", capture.error or "capture has no extracted text"
        elif index >= len(bound):
            status, reason = "binding-not-completed", "binding did not complete"
        elif bound[index] is not None:
            status, reason = "bound", "passage matched supplied captured text"
        elif index < len(reasons) and isinstance(reasons[index], InvalidBindingReason):
            status, reason = "binding-invalid", str(reasons[index])
        else:
            status = "model-rejected"
            reason = reasons[index] if index < len(reasons) else None
            reason = reason or "model rejected capture; no reason supplied"
        rows.append({"claim_index": index, "url": claim.candidate.url,
                     "status": status, "reason": reason[:1200]})
    return tuple(rows)


def packets(
    producers: Sequence[
        tuple[Sequence[DiscoveryClaim], Sequence[sources.BoundSource | None]]
    ],
) -> tuple[Packet, ...]:
    rows: dict[tuple[str, str], Packet] = {}
    per_proposition: dict[str, int] = {}
    for claims, bound in producers:
        if len(claims) != len(bound):
            raise ResearchError("bound result count does not match discovery claims")
        for claim, source in zip(claims, bound, strict=True):
            if source is None:
                continue
            pid = sources.packet_id(claim.proposition, source)
            key = (sources.normalize_text(claim.proposition).casefold(), pid)
            if key in rows:
                continue
            count = per_proposition.get(key[0], 0)
            if count == 2:
                continue
            per_proposition[key[0]] = count + 1
            rows[key] = Packet(pid, claim.kind, sources.normalize_text(claim.proposition), source)
    result = tuple(rows[key] for key in sorted(rows))
    if len(result) > MAX_UNION_PACKETS:
        raise ResearchError(f"packet union exceeds {MAX_UNION_PACKETS} entries")
    rendered = render(result)
    if len(rendered) > MAX_UNION_CHARS:
        raise ResearchError(f"packet union exceeds {MAX_UNION_CHARS} characters")
    return result


def render(items: Sequence[Packet]) -> str:
    rows = []
    for packet in items:
        source = packet.source
        rows.append({
            "packet_id": packet.packet_id,
            "kind": packet.kind,
            "proposition": packet.proposition,
            "governing_eligible": packet.governing,
            "source": {
                "url": source.capture.final_url or source.candidate.url,
                "title": source.candidate.title,
                "publisher": source.candidate.publisher,
                "source_kind": source.candidate.source_kind,
                "authority_basis": source.candidate.authority_basis,
                "relation": source.candidate.relation,
                "location": source.location,
                "passage": source.passage,
                "content_sha256": source.capture.content_sha256,
                "text_sha256": source.capture.text_sha256,
            },
        })
    return json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(items: Sequence[Packet]) -> str:
    # Model-controlled fields can contain lone surrogates. JSON can represent them,
    # and audit logging escapes them; the digest must remain total on the same bytes
    # instead of making the failure serializer fail while reporting their rejection.
    return hashlib.sha256(render(items).encode("utf-8", "surrogatepass")).hexdigest()
