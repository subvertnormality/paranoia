"""Check the examples as published, including incoming links to current guides."""

import json
import re
import tomllib
from pathlib import Path

from jsonschema import Draft202012Validator

from paranoia_local import class_closure, handlers, plan_claims, review_census
from paranoia_local.server import TOOLS

ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    ROOT / name for name in (
        "README.md", "CONTRIBUTING.md", "AGENTS.md", "CLAUDE.md", "llms.txt",
        "docs/README.md", "docs/llm-reference.md", "docs/tool-reference.md",
        "docs/how-it-works.md", "docs/workflows.md", "docs/acceptance.md",
        "docs/specification-delivery.md", "docs/plan-scope-guards.md",
        "docs/reader-audit.md", "docs/reader-docs-plan.md", "docs/intent-guide-plan.md",
    )
} | set((ROOT / "docs/maintainers").glob("*.md"))
PROJECT = "https://github.com/subvertnormality/paranoia"


def blocks(path, language):
    return re.findall(r"^```" + language + r"\n(.*?)^```", path.read_text(), re.M | re.S)


def test_reader_links():
    errors = []
    for page in PAGES | set((ROOT / "docs").glob("*.md")):
        body = re.sub(r"^```.*?^```", "", page.read_text(), flags=re.M | re.S)
        for link in re.findall(r"\]\(([^)\s]+)\)", body):
            if link.startswith(PROJECT + "/blob/main/"):
                link = link.removeprefix(PROJECT + "/blob/main/")
                start = ROOT
            elif ":" in link:
                continue
            else:
                start = page.parent
            name, _, anchor = link.partition("#")
            target = (start / name).resolve() if name else page
            if page not in PAGES and target not in PAGES:
                continue
            if not target.exists():
                errors.append((page.name, link))
            elif anchor and target.suffix == ".md":
                headings = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
                if anchor not in {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                                  for h in headings}:
                    errors.append((page.name, link))
    assert not errors, errors


def test_reader_requests():
    schemas = {tool.name: tool.inputSchema for tool in TOOLS}
    tools = ["query", "critique_plan", "critique_branch", "rebut", "arbitrate"]
    assert set(tools) == set(schemas)
    for guide, order in {
        "llm-reference": tools,
        "workflows": tools[:3] + ["review_triage"] + tools[3:] + ["one-shot"],
        "tool-reference": ["critique_branch", "critique_plan", "arbitrate",
                           "prior_proposal_disposition"],
    }.items():
        examples = blocks(ROOT / f"docs/{guide}.md", "json")
        for name, example in zip(order, examples, strict=True):
            args = json.loads(example)
            if name not in tools:
                keys = {"class_closure", "converge"} if name == "one-shot" else {name}
                assert set(args) == keys
                args = {"repo_path": "/repo", "round": 5, **args}
                name = "critique_branch"
            elif guide == "workflows":
                assert set(args) == {"name", "arguments"} and args["name"] == name
                args = args["arguments"]
            schema = schemas[name]
            assert args.keys() <= schema["properties"].keys()
            Draft202012Validator(schema).validate(args)
            if name == "critique_plan":
                assert args["lineage"] and args["round"] == 1
                assert ("plan_text" in args) != ("plan_path" in args)
            if name == "critique_branch" and args.get("class_closure", True):
                assert args["round"] >= 1


def test_reader_setup():
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert metadata["urls"]["Source"] == metadata["urls"]["Homepage"] == PROJECT
    assert f"git clone {PROJECT}.git" in (ROOT / "README.md").read_text()
    for page in PAGES:
        for snippet in blocks(page, "toml"):
            tomllib.loads(snippet)
    assert (ROOT / "AGENTS.md").stat().st_size < 32 * 1024
    assert "@AGENTS.md" in (ROOT / "CLAUDE.md").read_text()


def test_pending_final_can_coexist_with_a_refuted_claim():
    """Render the two inputs to the reader audit's mixed-result walkthrough."""
    state = review_census.normalize_state({}, stakes="local", snapshot="plan")
    review_census.set_phase(state, "final", final_engine="codex")
    for verdict, reason in (("supported", "structural"), ("refuted", "external claim")):
        claims = plan_claims.empty_state()
        claims["claims"]["one"] = {"scope": "external", "verdict": verdict}
        trailer = handlers._staged_success_trailer(
            lineage=class_closure.Lineage("reader", claim_state=claims),
            state=state, mode=class_closure.PLAN_MODE, register_status="parsed",
            minted=[], attempts=[], claims_enabled=True,
        )
        assert "FINAL-REGRESSION: required engine=codex" in trailer
        assert f"1 {verdict}" in trailer
        assert trailer.splitlines()[-1].startswith(f"CONVERGENCE: BLOCKED — {reason} closure")


def test_workflow_prompts_are_visible_before_protocol_examples():
    workflows = (ROOT / "docs/workflows.md").read_text()
    for task in (
        "Implement a feature", "Implement a specification", "Work from a mockup",
        "Review a plan", "Review a branch or working tree",
        "One-shot reviews", "Ask a focused question", "Arbitrate a decision",
        "Challenge a finding", "Correction checkpoints",
    ):
        section = workflows.split(f"## {task}\n", 1)[1].split("\n## ", 1)[0]
        assert re.search(r"^> .*Paranoia", section.split("```", 1)[0], re.M), task


def test_caller_handoff_preserves_both_checks():
    examples = blocks(ROOT / "docs/llm-reference.md", "json")
    plan, code = map(json.loads, examples[1:3])
    assert plan["lineage"] != code["lineage"]
    assert plan["round"] == code["round"] == 1
    assert code["plan_text"] == plan["plan_text"]
    # Independently authored reviewer observations must survive real outcome binding.
    rows = [
        dict(criterion="C1", status="PASS", observed=(
            "The 101-cent payment was declined with 100 cents left and no ledger entry."
        )),
        dict(criterion="C2", status="PASS", observed=(
            "The 100-cent payment succeeded with zero left and one debit entry."
        )),
    ]
    projected, exact = review_census._supported_rows(
        rows, plan["plan_text"], code["diff_intent"],
        head_id="0123456789abcdef0123456789abcdef01234567",
    )
    assert exact and [r["status"] for r in projected] == ["PASS", "PASS"]


def test_mockup_needs_independent_keyboard_evidence():
    for tool in TOOLS:
        if tool.name.startswith("critique_"):
            assert "review_triage" in tool.inputSchema["properties"]
    guide = (ROOT / "docs/workflows.md").read_text().split("## Work from a mockup")[1]
    plan = guide.split("```text\n", 1)[1].split("```", 1)[0]
    rows = [
        dict(criterion="C1", status="PASS", observed="Both buttons started at 24 px and were 342 px wide."),
        dict(criterion="C2", status="PASS", observed="Tab focused Save changes and Enter showed Saved."),
    ]
    sha = "a" * 40
    evidence = f"Candidate: {sha}\nC1: {rows[0]['observed']}"
    for result, expected in (("Tab reached Cancel.", "UNVERIFIED"), (rows[1]["observed"], "PASS")):
        actual, _ = review_census._supported_rows(
            rows, plan, evidence + "\nC2: " + result, head_id=sha,
        )
        assert [r["status"] for r in actual] == ["PASS", expected]


def test_migration_criteria_bind_as_published():
    plan, = blocks(ROOT / "docs/specification-delivery.md", "text")
    sha = "b" * 40
    rows = [
        dict(criterion="C1", status="PASS", observed="The old export loaded and stayed byte-identical."),
        dict(criterion="C2", status="PASS", observed="North saw Ada and South saw Ben, with no Cam or foreign access."),
        dict(criterion="C3", status="PASS", observed="Both imports left two records and two audit entries."),
    ]
    evidence = "\n".join(f"{r['criterion']}: {r['observed']}" for r in rows)
    actual, exact = review_census._supported_rows(
        rows, plan, f"Candidate: {sha}\n{evidence}", head_id=sha,
    )
    assert exact and [r["status"] for r in actual] == ["PASS"] * 3


def test_workflow_fixed_shortlist_preserves_requested_options():
    calls = [json.loads(block) for block in blocks(ROOT / "docs/workflows.md", "json")]
    args, = [call["arguments"] for call in calls if call.get("name") == "arbitrate"]
    assert args["closed_options"] and not args["research"] and not args["web_search"]
    assert "four decimal places" in args["context"]
    assert {row["id"] for row in args["options"]} == {"opt-scaled", "opt-decimal"}


def test_standalone_example_tracks_even_with_one_shot_defaults(repo_with_branch, tmp_path):
    from tests.test_class_closure_integration import FakeEngine, review_with

    repo = repo_with_branch
    (repo / ".paranoia.toml").write_text("class_closure = false\nconverge = false\n")
    calls = [json.loads(block) for block in blocks(ROOT / "docs/workflows.md", "json")]
    args, = [call["arguments"] for call in calls if call.get("name") == "critique_branch"]
    assert not {"plan_text", "plan_path"}.intersection(args)
    result = handlers.critique_branch(
        dict(args, repo_path=str(repo)), engine=FakeEngine(review_with("NONE")),
        log_dir=tmp_path / "logs",
    )
    assert "LINEAGE: payments-42-standalone" in result and "CONVERGENCE:" in result
