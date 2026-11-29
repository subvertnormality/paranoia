import json
import re

import pytest

from paranoia_local import arbitration_research as ar
from paranoia_local import external_sources as es
from paranoia_local import prompts


def discovery(proposition="The API retries twice.", url="https://docs.example.com/api"):
    return ar.DISCOVERY_MARKER + "\n" + json.dumps({"claims": [{
        "kind": "behavior",
        "proposition": proposition,
        "candidate": {
            "url": url,
            "title": "API docs",
            "publisher": "Example",
            "source_kind": "primary",
            "authority_basis": "Example defines the API",
            "relation": "supports_claim",
        },
    }]})


def captured(claim):
    return es.Capture(
        claim.candidate, claim.candidate.url, 200, "text/html", "a" * 64, "b" * 64,
        "API behavior\nThe API retries twice.\nEnd",
    )


def test_discovery_rejects_duplicate_normalized_propositions():
    value = json.loads(discovery().split("\n", 1)[1])
    value["claims"].append(dict(value["claims"][0]))
    with pytest.raises(ar.ResearchError, match="duplicate"):
        ar.parse_discovery(ar.DISCOVERY_MARKER + "\n" + json.dumps(value))


def test_discovery_rejects_caller_id_leakage():
    with pytest.raises(ar.ResearchError, match="reserved"):
        ar.parse_discovery(discovery("opt-a is faster"), forbidden=["opt-a"])


def test_binding_requires_exact_captured_passage():
    claims = ar.parse_discovery(discovery())
    captures = [captured(claims[0])]
    bad = ar.BINDING_MARKER + "\n" + json.dumps({"bindings": [{
        "claim_index": 0, "usable": True, "location": "API behavior",
        "passage": "The API retries three times.",
    }]})
    with pytest.raises(ar.ResearchError, match="not in captured"):
        ar.parse_binding(bad, claims, captures)


def test_binding_input_compacts_repeated_large_capture():
    value = json.loads(discovery().split("\n", 1)[1])
    second = json.loads(json.dumps(value["claims"][0]))
    second["proposition"] = "The API waits before retrying."
    value["claims"].append(second)
    claims = ar.parse_discovery(ar.DISCOVERY_MARKER + "\n" + json.dumps(value))
    text = "x" * 70_000
    captures = [
        es.Capture(
            claim.candidate, claim.candidate.url, 200, "text/html",
            "a" * 64, "b" * 64, text,
        )
        for claim in claims
    ]
    rendered = json.loads(ar.binding_input(claims, captures))
    rows = rendered["rows"]
    assert rows[0]["capture"]["capture_ref"] is None
    assert rows[1]["capture"]["capture_ref"] == 0
    assert rows[1]["capture"]["line_numbered_text"] == ""
    assert rows[0]["capture"]["line_numbered_text"].endswith(text)
    assert "earlier claim_index" in rendered["capture_ref_semantics"]


def test_distinct_large_captures_degrade_per_source_to_fit_binding_budget():
    value = json.loads(discovery().split("\n", 1)[1])
    template = value["claims"][0]
    value["claims"] = []
    for index in range(5):
        item = json.loads(json.dumps(template))
        item["proposition"] = f"The API behavior {index} is documented."
        item["candidate"]["url"] = f"https://docs.example.com/api/{index}"
        value["claims"].append(item)
    claims = ar.parse_discovery(ar.DISCOVERY_MARKER + "\n" + json.dumps(value))
    captures = tuple(
        es.Capture(
            claim.candidate, claim.candidate.url, 200, "text/html",
            f"{index:064x}", f"{index + 10:064x}", "x" * 100_000,
        )
        for index, claim in enumerate(claims)
    )
    rendered, effective = ar.bounded_binding_input(claims, captures)
    assert len(rendered) <= ar.MAX_BINDING_INPUT_CHARS
    assert any(not capture.usable for capture in effective)
    assert any(capture.usable for capture in effective)
    assert all(
        capture.error == ar.BINDING_BUDGET_ERROR
        for capture in effective if not capture.usable
    )
    rows = json.loads(rendered)["rows"]
    assert [row["capture"]["usable"] for row in rows] == [
        capture.usable for capture in effective
    ]


@pytest.mark.parametrize("size,admitted", [(80_000, True), (450_000, False)])
def test_deep_extracted_evidence_is_complete_or_explicitly_excluded(size, admitted):
    claims = ar.parse_discovery(discovery())
    passage = "The API retries twice."
    raw = (("x" * size) + "\n" + passage).encode()
    text = es._extract(raw, "text/plain")
    capture = es.Capture(
        claims[0].candidate, claims[0].candidate.url, 200, "text/plain",
        "a" * 64, "b" * 64, text,
    )
    rendered, effective = ar.bounded_binding_input(claims, (capture,))
    assert capture.text == raw.decode()
    row = json.loads(rendered)["rows"][0]["capture"]
    assert effective[0].usable is admitted
    if admitted:
        assert effective[0].text == text
        assert row["line_numbered_text"] == es.numbered_text(text)
        assert row["line_numbered_text"].endswith(passage)
    else:
        assert effective[0].error == ar.BINDING_BUDGET_ERROR
        assert effective[0].text is None
        assert row["line_numbered_text"] == ""
        assert row["error"] == ar.BINDING_BUDGET_ERROR


def test_packet_union_is_deterministic_and_governing():
    claims = ar.parse_discovery(discovery())
    captures = [captured(claims[0])]
    reply = ar.BINDING_MARKER + "\n" + json.dumps({"bindings": [{
        "claim_index": 0, "usable": True, "location": "API behavior",
        "passage": "The API retries twice.",
    }]})
    bound = ar.parse_binding(reply, claims, captures)
    packets = ar.packets([(claims, bound), (claims, bound)])
    assert len(packets) == 1
    assert packets[0].governing
    assert ar.digest(packets) == ar.digest(tuple(reversed(packets)))


def test_packet_digest_is_total_on_model_controlled_surrogates():
    claims = ar.parse_discovery(discovery())
    capture = captured(claims[0])
    bound = es.BoundSource(
        claims[0].candidate, capture, "section-\udcff",
        "The API retries twice.",
    )
    packets = ar.packets([(claims, (bound,))])
    assert "\udcff" in ar.render(packets)
    assert len(ar.digest(packets)) == 64


def test_discovery_prompt_contains_no_pipe_delimited_pseudo_enum():
    assert not re.search(
        r'"(?:kind|source_kind|relation)":"[^"]*\|[^"]*"',
        prompts.ARBITRATION_DISCOVERY_INSTRUCTIONS,
    )


def test_a_markdown_fenced_binding_parses_like_a_bare_one():
    """The research phase takes the same fence as the settlement parser did.

    Measured 2026-08-13: an arbitration this delivery needed returned
    `ResearchError: invalid JSON after === EVIDENCE BINDING JSON ===` twice on
    `claude-opus-5`, at different offsets, with `ROUNDS: 0` — the deciders never
    voted. The engine had wrapped the object in a fence, exactly as it does for
    settlements, and `raw_decode` stops at the first backtick.
    """
    claims = ar.parse_discovery(discovery())
    captures = [captured(claims[0])]
    body = json.dumps({"bindings": [{
        "claim_index": 0, "usable": True, "location": "API behavior",
        "passage": "The API retries twice.",
    }]})
    bare = f"{ar.BINDING_MARKER}\n{body}"
    for opening in ("```json", "```"):
        fenced = f"{ar.BINDING_MARKER}\n{opening}\n{body}\n```"
        assert (ar.parse_binding(fenced, claims, captures)
                == ar.parse_binding(bare, claims, captures))


def test_a_fenced_discovery_payload_parses_too():
    """Discovery shares the extractor, so it gains the same tolerance."""
    bare = discovery()
    marker, body = bare.split("\n", 1)
    assert (ar.parse_discovery(f"{marker}\n```json\n{body}\n```")
            == ar.parse_discovery(bare))


def test_binding_accepts_only_a_missing_outer_object_close():
    claims = ar.parse_discovery(discovery())
    captures = [captured(claims[0])]
    body = json.dumps({"bindings": [{
        "claim_index": 0, "usable": True, "location": "API behavior",
        "passage": "The API retries twice.",
    }]})
    complete = ar.parse_binding(f"{ar.BINDING_MARKER}\n{body}", claims, captures)

    assert ar.parse_binding(
        f"{ar.BINDING_MARKER}\n{body[:-1]}", claims, captures,
    ) == complete


@pytest.mark.parametrize(
    "broken",
    [
        '{"bindings":[{"claim_index":0 "usable":false}]}',
        '{"bindings":[{"claim_index":0,"usable":false]',
        '{"bindings":[{"claim_index":0,"usable":"unterminated}]}',
    ],
)
def test_binding_does_not_guess_at_internal_or_multi_character_json_repairs(broken):
    claims = ar.parse_discovery(discovery())
    captures = [captured(claims[0])]
    with pytest.raises(ar.ResearchError, match="invalid JSON"):
        ar.parse_binding(f"{ar.BINDING_MARKER}\n{broken}", claims, captures)


# Issues #152/#153: Claude (claude-opus-5) nests the quote locator inside
# `candidate`. Captured verbatim from audit 20261129T173230-arbitrate-42ecd5b0
# (the discovery-validation-retry reply), which failed the whole decision.
CAPTURED_CANDIDATE_QUOTE = (
    __import__("pathlib").Path(__file__).parent
    / "fixtures" / "claude_discovery_candidate_quote_20261129T173230.txt"
)


def test_captured_claude_reply_with_candidate_quote_parses_and_hoists_quote():
    text = CAPTURED_CANDIDATE_QUOTE.read_text(encoding="utf-8")
    raw = json.loads(text.split(ar.DISCOVERY_MARKER, 1)[1])["claims"]
    claims = ar.parse_discovery(text)
    assert len(claims) == len(raw)
    assert claims[8].quote == "0001362310-09-002974"
    assert claims[10].quote == raw[10]["candidate"]["quote"]
    for item, claim in zip(raw, claims):
        if "quote" not in item and "quote" not in item["candidate"]:
            assert claim.quote is None


def _one(candidate_extra=None, claim_extra=None):
    value = json.loads(discovery().split("\n", 1)[1])
    value["claims"][0]["candidate"].update(candidate_extra or {})
    value["claims"][0].update(claim_extra or {})
    return ar.DISCOVERY_MARKER + "\n" + json.dumps(value)


def test_candidate_quote_equal_to_claim_quote_is_accepted():
    claims = ar.parse_discovery(_one({"quote": "retries twice"}, {"quote": "retries twice"}))
    assert claims[0].quote == "retries twice"


def test_conflicting_candidate_and_claim_quote_is_rejected():
    with pytest.raises(ar.ResearchError, match="conflicting quote"):
        ar.parse_discovery(_one({"quote": "retries twice"}, {"quote": "retries thrice"}))


def test_invalid_candidate_quote_is_rejected():
    with pytest.raises(ar.ResearchError, match="quote must be nonempty"):
        ar.parse_discovery(_one({"quote": ""}))


def test_unknown_candidate_key_is_rejected_and_named():
    with pytest.raises(ar.ResearchError) as excinfo:
        ar.parse_discovery(_one({"snippet": "x"}))
    message = str(excinfo.value)
    assert message.startswith("claim 0 candidate fields are invalid")
    assert "unexpected ['snippet']" in message


def test_missing_candidate_key_is_rejected_and_named():
    value = json.loads(discovery().split("\n", 1)[1])
    del value["claims"][0]["candidate"]["publisher"]
    with pytest.raises(ar.ResearchError) as excinfo:
        ar.parse_discovery(ar.DISCOVERY_MARKER + "\n" + json.dumps(value))
    assert "missing ['publisher']" in str(excinfo.value)


def test_unknown_claim_key_is_rejected_and_named():
    with pytest.raises(ar.ResearchError) as excinfo:
        ar.parse_discovery(_one(claim_extra={"notes": "x"}))
    assert "unexpected ['notes']" in str(excinfo.value)


def test_candidate_normalization_failure_is_a_claim_indexed_research_error():
    # Codex round 1: SourceError escaped the ResearchError-only retry path.
    with pytest.raises(ar.ResearchError, match=r"^claim 0 candidate is invalid: "):
        ar.parse_discovery(_one({"quote": "retries twice", "source_kind": "official"}))


def test_duplicate_json_keys_are_rejected():
    # Codex round 1: a repeated `quote` would silently keep the last value.
    text = _one({"quote": "retries twice"}).replace(
        '"quote": "retries twice"', '"quote": "retries thrice", "quote": "retries twice"')
    with pytest.raises(ar.ResearchError, match=r"duplicate JSON key 'quote'"):
        ar.parse_discovery(text)


def test_rejected_key_diagnostics_are_bounded():
    # Codex round 1: rejected key names flow into the retry prompt; bound them.
    extra = {("k%02d" % i) + "x" * 5000: "v" for i in range(20)}
    with pytest.raises(ar.ResearchError) as excinfo:
        ar.parse_discovery(_one(extra))
    message = str(excinfo.value)
    assert message.startswith("claim 0 candidate fields are invalid (unexpected [")
    assert len(message) < 1200
    assert "more" in message


def test_malformed_candidate_url_is_a_claim_indexed_research_error():
    # Codex round 2: urlparse raises a plain ValueError on an unmatched bracket.
    with pytest.raises(ar.ResearchError, match=r"^claim 0 candidate is invalid: "):
        ar.parse_discovery(_one({"quote": "retries twice", "url": "https://[docs.example.com/api"}))


def test_invalid_candidate_quote_names_its_field():
    # Codex round 2: the retry must say which quote placement is wrong.
    with pytest.raises(ar.ResearchError, match=r"^claim 0 candidate\.quote must be nonempty"):
        ar.parse_discovery(_one({"quote": " "}, {"quote": "retries twice"}))


@pytest.mark.parametrize("depth_offset", [-60, -20, 0, 200])
def test_deeply_nested_reply_is_a_research_error(depth_offset):
    # Codex round 3: decoder depth failures must stay on the retry path.
    import sys
    depth = sys.getrecursionlimit() + depth_offset
    nested = '{"a":' * depth + "1" + "}" * depth
    text = ar.DISCOVERY_MARKER + '\n{"claims":[{"kind":"behavior","proposition":"x","candidate":' + nested + "}]}"
    with pytest.raises(ar.ResearchError):
        ar.parse_discovery(text)


def test_candidate_error_diagnostic_is_utf8_safe():
    # Codex rounds 4-5: urlparse's NFKC netloc error echoes the raw netloc, and
    # the error is echoed into the UTF-8-strict retry prompt.
    with pytest.raises(ar.ResearchError) as excinfo:
        ar.parse_discovery(_one({"url": "https://a\ud800℀b/x"}))
    message = str(excinfo.value)
    assert message.startswith("claim 0 candidate is invalid: netloc ")
    message.encode("utf-8")


def test_candidate_error_diagnostic_escapes_controls_and_is_bounded():
    # Codex round 6: control characters must not reach the prompt or report.
    with pytest.raises(ar.ResearchError) as excinfo:
        ar.parse_discovery(_one({"url": "https://a\x1b\x07℀" + "b" * 1500 + "/x"}))
    message = str(excinfo.value)
    assert message.startswith("claim 0 candidate is invalid: netloc ")
    assert message.isprintable()
    assert len(message) < 400
