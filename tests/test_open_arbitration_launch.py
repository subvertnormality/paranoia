import json
import os
from pathlib import Path

from paranoia_local import server


def test_open_launches_are_fresh_and_blind(repo, tmp_path, monkeypatch):
    bindir = tmp_path / "tools"
    bindir.mkdir()
    for name in ("codex", "claude"):
        binary = bindir / name
        binary.write_text("""#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path
name = Path(sys.argv[0]).name
if '--version' in sys.argv:
    print('codex-cli 0.177.1' if name == 'codex' else 'claude 2.1.323')
    sys.exit()
prompt = sys.stdin.read()
kind = "creator" if "Propose two distinct" in prompt else "decider"
session = name + "-" + kind
(Path(os.environ['FAKE_LOGS']) / session).write_text(
    json.dumps(dict(argv=sys.argv, cwd=os.getcwd(), prompt=prompt)))
if kind == "creator":
    text = json.dumps(["Proposal " + name, "Variant " + name])
else:
    label = re.search(r'(OPTION-[a-f0-9]+): Proposal codex', prompt)[1]
    text = f'''Reasoning.

SELECTED: {label}
SELECTED-RISK: NONE
AUTHORITY: technical
NEW-OPTION: NONE
CONSTRAINT: A fact.
PUBLISHER-AUTHORITY: N/A
PASSAGE-ENTAILMENT: N/A
DECISION-RELEVANCE: N/A
DECISIVE-CITATION: app.py:4
CITATIONS: NONE'''
if name == 'codex':
    print(json.dumps(dict(type="thread.started", thread_id=session)))
    print(json.dumps(dict(type="item.completed", item=dict(type="agent_message",text=text))))
    print(json.dumps(dict(type="turn.completed", usage={})))
else:
    print(json.dumps(dict(type="result",subtype="success",is_error=False,
                          result=text, session_id=session)))
""")
        binary.chmod(0o755)
    monkeypatch.setenv("PATH", str(bindir) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("FAKE_LOGS", str(tmp_path))
    report = server.dispatch("arbitrate", dict(
        repo_path=str(repo), decision="Choose a fix.", stakes="Local CLI", research=False,
        clean=False, options=[{"id":"opt-xyz", "statement":"Caller only"}],
        files=[{"path":"app.py"}], subject="private subject", order_seed="private seed",
    ), default_engine_name="codex", log_dir=tmp_path / "logs")
    assert "ARBITRATION: CONVERGED" in report, report
    rows = {p.name: json.loads(p.read_text()) for p in tmp_path.glob("*-*") if p.is_file()}
    assert len(rows) == len({row["cwd"] for row in rows.values()}) == 4
    assert all("resume" not in " ".join(row["argv"]) for row in rows.values())
    prompt = rows["codex-creator"]["prompt"]
    assert prompt == rows["claude-creator"]["prompt"]
    assert "def greet" in prompt
    for marker in ("private subject", "private seed", "Caller only", "opt-xyz", "Proposal codex"):
        assert marker not in prompt
    codex = rows["codex-creator"]["argv"]
    claude = rows["claude-creator"]["argv"]
    assert codex[codex.index("-s")+1] == "read-only"
    assert 'web_search="disabled"' in codex
    assert claude[claude.index("--tools")+1] == ""
    assert "--strict-mcp-config" in claude
