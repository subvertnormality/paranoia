"""Exercise both archived cleaning inputs on today's fixed-ballot route."""
import json
from pathlib import Path
import sys
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "docs/cleaning_attestation_evidence"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ARCHIVE))

from acceptance_fixture import repository_fixture
from paranoia_local import arbitrate_handler


def run_cases():
    destination = Path(mkdtemp(prefix="paranoia-fixed-cleaning-"))
    print(destination, flush=True)
    failed = []
    for case in ("original", "positive"):
        data = json.loads((ARCHIVE / f"{case}-audit.json").read_text())["raw_input"]
        data["options"] = [dict(id=k, statement=v) for k, v in data["options"].items()]
        output = destination / case
        output.mkdir()
        with repository_fixture() as repo:
            report = arbitrate_handler.arbitrate({
                **data, "repo_path": str(repo), "closed_options": True, "clean": True,
                "research": False, "models": {"claude": "claude-opus-5"},
                "order_seed": "cleaning-attestation-" + ("positive-" if case == "positive" else "")
                              + "2026-08-13",
            }, log_dir=output)
        (output / "report.md").write_text(report)
        if report.splitlines()[-13:-12] == ["ARBITRATION: FAILED"]:
            failed.append(case)
    if failed:
        raise RuntimeError(f"Failed arbitration in {failed}. Reports preserved in {destination}")
    return destination


if __name__ == "__main__":
    run_cases()
