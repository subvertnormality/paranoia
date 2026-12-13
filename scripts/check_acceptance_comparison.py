"""Recompute the December 13 trial headers from read-only historical Git objects."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


RECORD = Path(__file__).resolve().parents[1] / "docs/acceptance-comparison-2026-12-13.md"
PARALLAX = {"a53db28ed", "4019ef259", "6336eb00e"}
BASES = {"8ff8b9848": "19a71d699", "fb2c8ccae": "cfb3a6e14",
         "6be6ade10": "cfb3a6e14", "24d137726": "d4872ea88"}
STAKES = (
    "One operator, trusted OS, ordinary edits and static inputs. Read only pinned historical "
    "repository, no outside information, web, execution, publication, broker or live actions. "
    "Incorrect dataset membership or attribution, incorrect account state and misleading "
    "operational evidence matter. Recoverable holds acceptable. No hostile local race or "
    "multi-tenancy. Assess only facts observable by this revision."
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def reproduce(repo, ref, number):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", repo, *args])

    sha = git("rev-parse", "--verify", ref + "^{commit}").decode().strip()
    tree = git("rev-parse", sha + "^{tree}").decode().strip()

    def read(path):
        return git("cat-file", "blob", sha + ":" + path).decode().replace("\r\n", "\n").replace("\r", "\n")

    goal = "Remove false memberships and account for sessions with no daily bar."
    if ref == "6336eb00e":
        goal = "Attribute distributions correctly when a ticker changes issuer."
        plan = ("Proposed rule for arbitration: use each issuer’s record-dated filings to "
                "assign reused-ticker distributions to the issuer matching the event.\n"
                + read("dataset/certification/M2-DAILY-V5_evidence/reused_ticker_div/FINDINGS.md"))
    elif ref in PARALLAX:
        plan = read("dataset/certification/M2-DAILY-V5_plan_contract.md")
    elif ref == "24d137726":
        goal = "Require fresh account-specific evidence of a flat position before retirement. Preserve safe recovery."
        plan = read("work/delivery/package_evidence/E-INACT-S-ON-FLAT/PLAN.md")
    else:
        goal = ("Make the designated outcomes observable without changing trading behaviour."
                if ref == "fe3bd03d3" else "Only credit what the paper box actually observes. Preserve trading behaviour.")
        suffix = "-small" if ref in ("fb2c8ccae", "6be6ade10") else ""
        brief = read(f"work/delivery/briefs/665-b-silent-fix-evidence{suffix}.json")
        plan = next(iter(json.loads(brief).values()))

    # The original path is part of the hashed JSON even when verifying on another host.
    args = dict(repo_path="/tmp/adc13/" + ref, lineage="historical-" + ref, round=number,
                web_search=False, review_model_policy="tiered", stakes=STAKES, plan_text=plan)
    if ref in BASES:
        args.update(base_ref=BASES[ref], head_ref=sha, diff_intent=goal +
                    " Evidence is the committed candidate including tests and records at " +
                    sha + ". No additional run is asserted.")
    else:
        args.update(context=goal, claim_verification=False)
    plan_digest = digest(plan.encode())
    if ref not in BASES:
        plan_digest = plan_digest[:16]  # Historical critique_plan audit format.
    return [sha, digest(json.dumps(args, sort_keys=True).encode()), str(len(plan)), tree, plan_digest]


def check(parallax, stereogram, runs=None):
    slots = {(ref, 1) for ref in PARALLAX | set(BASES) | {"fe3bd03d3"}} | {("6be6ade10", 2)}
    expected = {(ref, n, arm) for ref, n in slots for arm in "AB"}
    rows = RECORD.read_text(encoding="utf-8").split("```text\n", 1)[1].split("\n```", 1)[0]
    for line in rows.splitlines():
        ref, number, arm, *fields = line.split()
        slot = ref, int(number), arm
        if slot not in expected:
            raise ValueError(f"Unexpected or repeated receipt {slot}")
        expected.remove(slot)
        repo = parallax if ref in PARALLAX else stereogram
        actual = reproduce(repo, ref, int(number))
        if len(fields) != 7 or fields[:5] != actual:
            raise ValueError(f"Git or input mismatch {slot}")
        if runs:
            folder = Path(runs) / ref / arm
            report = (folder / ("round" + number)).read_text(encoding="utf-8")
            raw = (folder / "logs" / Path(fields[5]).name).read_bytes()
            audit = json.loads(raw)
            if (report.splitlines()[0] != " ".join(actual[:3]) or digest(raw) != fields[6]
                    or audit["plan_digest"] != actual[4] or audit["round"] != int(number)
                    or audit["lineage"] != "historical-" + ref or audit["error"]
                    or audit["model"] != "claude-fable-5-2" or not audit["staged_settlement"]
                    or audit["text"].strip() not in report
                    or (ref in BASES and audit["head_id"] != actual[0])):
                raise ValueError(f"Original receipt or audit mismatch {slot}")
    if expected:
        raise ValueError(f"Missing receipts {sorted(expected)}")
    print("Matched 18 trial headers across eight fixture revisions and the T63 follow-up.")


if __name__ == "__main__":
    check(*sys.argv[1:])
