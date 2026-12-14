"""Check the examples as published, including incoming links to current guides."""

import json
import re
import tomllib
from pathlib import Path

from jsonschema import Draft202012Validator

from paranoia_local.server import TOOLS

ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    ROOT / name for name in (
        "README.md", "CONTRIBUTING.md", "AGENTS.md", "CLAUDE.md", "llms.txt",
        "docs/README.md", "docs/llm-reference.md", "docs/tool-reference.md",
        "docs/how-it-works.md", "docs/workflows.md", "docs/acceptance.md",
        "docs/reader-audit.md", "docs/reader-docs-plan.md",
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
