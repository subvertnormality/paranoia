"""Inventory historical provider evidence at its immutable source revision.

New modules are covered by current acceptance, never retroactively attributed to
an old provider run. Existing per-file later-diff checks still bind all changes to
the historical inventory.
"""
import subprocess
from pathlib import Path


# These modules are not executed by the retained structural-only class fixtures.
# Their original blobs remain checked. Issue 146 separately qualifies current
# capture/research behavior; an old structural run cannot qualify that behavior.
HISTORICAL_CLASS_CONTEXT = frozenset({
    "src/paranoia_local/arbitration_research.py",
    "src/paranoia_local/external_sources.py",
})


def current_class_source_required(relative: str, existing_allowances: dict) -> bool:
    """Keep existing deltas exact; do not invent new allowances for unrelated roles."""
    return relative not in HISTORICAL_CLASS_CONTEXT or relative in existing_allowances


def matches_class_source(relative: str, historical: bytes, current: bytes) -> bool:
    """Compare after authenticating the historical blob. Only the release literal may differ."""
    if current == historical:
        return True
    old = b'__version__ = "0.1.0"\n'
    return (
        relative == "src/paranoia_local/__init__.py"
        and historical.endswith(old)
        and current == historical.removesuffix(old) + b'__version__ = "1.1.1"\n'
    )


def historical_inventory(root: Path, revision: str, configured) -> set[str]:
    result = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", revision, "--", "src/paranoia_local"],
        cwd=root, check=True, capture_output=True, text=True,
    )
    package = {name for name in result.stdout.splitlines()
               if name.startswith("src/paranoia_local/")
               and name.count("/") == 2 and name.endswith(".py")}
    if not package:
        raise ValueError("historical package inventory is empty")
    paths = (Path(name).as_posix() for name in configured)
    return package | {name for name in paths if not name.startswith("src/paranoia_local/")}


def historical_class_block(block: str) -> str:
    """Restore only the exact server instruction before packet hashing or replay."""
    from paranoia_local import class_closure as cc

    prefix = cc.UNMECHANIZED_HEADER + "\n" + cc._UNMECHANIZED_INSTRUCTION
    if not block.startswith(prefix):
        raise ValueError("expected the unmechanized class block")
    return prefix.replace(
        "Report all severities every round. Where ",
        "The ROUND severity floor does not apply to any entry here, and where ",
    ) + block[len(prefix):]


def before_outcome_guidance(prompt: str, mode: str) -> str:
    """Undo only the new reviewer guidance for pre-outcome prompt comparisons.

    Leave caller data and consolidation intact. Callers still compare the entire
    reconstructed prompt or its original digest against frozen evidence.
    """
    from paranoia_local import prompts

    head, marker, body = prompt.partition("\n\n===== TASK INPUT =====\n\n")
    for phase in ("census", "correction", "final"):
        addition = "\n\n" + prompts.decision_guidance(mode, phase)
        if addition in head:
            head = head.replace(addition, "", 1)
            break
    if mode == "branch":
        head = head.replace("Report recurrences at every round for each class listed in an ",
                            "The ROUND severity floor NEVER applies to a class listed in an ")
        head = head.replace(
            "Challenge unsupported load-bearing premises. Distinguish pending external observations.",
            "An unverified premise is itself a finding.",
        ).replace(
            "where necessary to test the change, including obligations the diff may miss.",
            "only where a specific finding needs evidence not already in front of you.",
        ).replace(
            "Show the actual cost or failure before blocking on complexity. Aesthetic preferences are advisory.",
            'Accidental complexity — an abstraction with one caller, configurability with one value, '
            'defensive code for states that cannot occur, generalization for a hypothetical future — is'
            ' a defect, and its fix is removal. Report it in "What doesn\'t work".'
        ).replace("recurrence reporting covers EVERY entry", "the floor exemption covers EVERY entry")
        head = head.replace(
            '- ROUND records ordering only. Report all applicable severities every round. [MAJOR] or '
            'higher blocks. Keep advisory findings even on a clean result. In five-section reviews with'
            ' no blockers, put CONVERGED in "What doesn\'t work" alongside any advice, and use "Nothing '
            'notable." for empty sections.',
            '- ROUND sets the severity floor. Round 1: report everything in scope. Round 3 or higher: '
            'the design has already survived earlier rounds — report ONLY in-scope findings of '
            'merge-blocking severity ([MAJOR] or higher for this review mode); withhold [MINOR] and '
            'anything [OUT-OF-SCOPE]. If no merge-blocking findings remain, write `CONVERGED — no '
            'blocking findings at this round` as the entire content of the "What doesn\'t work" section '
            'and set the other four sections to "Nothing notable." — this signals convergence WITHOUT '
            'breaking the five-section format. Late-round marginal, stylistic, or hardening findings '
            'are noise that prevents convergence — withhold them.'
        )
    return head + marker + body
