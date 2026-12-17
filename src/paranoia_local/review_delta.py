"""Bounded changes relative to the artifact accepted by a cold final."""

from __future__ import annotations

from difflib import unified_diff
from pathlib import Path
import re
from typing import Any, Mapping

from . import inert_git, orientation
from .config import resolve

DEFAULT_MAX_LINES = 400
_OBJECT_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_DIFF = ["diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--ignore-submodules=none"]


def max_lines(arguments: dict[str, Any], config: dict[str, Any]) -> int:
    limit = resolve("review_delta_max_lines", arguments.get("review_delta_max_lines"),
                    config, DEFAULT_MAX_LINES)
    if type(limit) is not int or limit < 0:
        raise ValueError("review_delta_max_lines must be a nonnegative integer")
    return limit


def _object_id(value: Any) -> bool:
    return isinstance(value, str) and _OBJECT_ID.fullmatch(value) is not None


def valid_baseline(value: Any) -> bool:
    if not isinstance(value, Mapping):
        return False
    if set(value) == {"head", "base", "contract"}:
        contract = value["contract"]
        return (_object_id(value["head"]) and _object_id(value["base"])
                and (contract is None or isinstance(contract, str)
                     and re.fullmatch(r"[0-9a-f]{64}", contract) is not None))
    if set(value) == {"plan_text", "repository_snapshot", "plan_path"}:
        path = value["plan_path"]
        return (_object_id(value["repository_snapshot"]) and isinstance(value["plan_text"], str)
                and (path is None or isinstance(path, str) and "\x00" not in path))
    return False


def branch(repo: Path, prior: Mapping[str, Any], current: Mapping[str, Any],
           limit: int) -> str | None:
    old_head, head = prior.get("head"), current["head"]
    if (not old_head or old_head == head or prior["base"] != current["base"]
            or prior["contract"] != current["contract"]):
        return None
    ancestry = inert_git.invoke(repo, ["merge-base", "--is-ancestor", old_head, head])
    if ancestry.returncode:
        return None
    stats = inert_git.invoke(repo, [*_DIFF, "--numstat", "-z", old_head, head, "--"])
    if stats.returncode:
        return None
    total = 0
    for record in stats.stdout.split(b"\0")[:-1]:
        added, removed, _path = record.split(b"\t", 2)
        if not added.isdigit() or not removed.isdigit():
            return None
        total += max(1, int(added) + int(removed))
        if total > limit:
            return None
    patch = inert_git.invoke(repo, [*_DIFF, "--no-color", "--patch", old_head, head, "--"])
    if (patch.returncode or len(patch.stdout) > orientation.MAX_EMBED_CHARS
            or b"\x00" in patch.stdout):
        return None
    try:
        return patch.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None


def plan(repo: Path, prior: Mapping[str, Any], current: Mapping[str, Any],
         limit: int) -> str | None:
    old_text, text = prior.get("plan_text"), current["plan_text"]
    if old_text is None or old_text == text:
        return None
    old_repo, new_repo = prior["repository_snapshot"], current["repository_snapshot"]
    if old_repo != new_repo:
        path = current["plan_path"]
        excluded = [f":(exclude,literal){path}"] if path and path == prior["plan_path"] else []
        if inert_git.invoke(repo, [*_DIFF, "--quiet", old_repo, new_repo, "--", *excluded]).returncode:
            return None

    old_lines, lines = old_text.splitlines(keepends=True), text.splitlines(keepends=True)
    if abs(len(old_lines) - len(lines)) > limit:
        return None
    delta = []
    changed = size = 0
    for line in unified_diff(old_lines, lines, fromfile="cleared-plan", tofile="current-plan"):
        if len(delta) >= 2 and line.startswith(("+", "-")):
            changed += 1
        if not line.endswith("\n"):
            line += "\n\\ No newline at end of line\n"
        size += len(line)
        if changed > limit or size > orientation.MAX_EMBED_CHARS:
            return None
        delta.append(line)
    return "".join(delta)
