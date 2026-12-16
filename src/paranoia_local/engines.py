"""Engine abstraction — each engine drives a local coding-agent CLI in a
headless, read-only mode over the user's subscription.

The CLI *is* the reviewer: it has full read access to the repo at `cwd` and
decides what to open. This module only builds the argv, feeds the prompt on
stdin, and parses the final message + a session reference (for `rebut`).

`build_argv` / `build_resume_argv` / `parse_output` are pure and unit-tested.
The impure subprocess call is injected via `runner` (see runner.py).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable

from .runner import DEFAULT_TIMEOUT_SEC, RunResult, run_capture, run_streaming
from . import telemetry

Runner = Callable[[list[str], str, Path, int], RunResult]

# Longest progress message forwarded to the client (spinner-line sized).
_PROGRESS_MSG_MAX = 100

ROLE_DEFAULT = "default"
ROLE_DISCOVERY = "evidence-discovery"
ROLE_BINDING = "evidence-binding"
ROLE_REPOSITORY = "evidence-repository"
ROLE_TEXT = "evidence-text"
ROLE_PROPOSAL = "patch-proposal"
EVIDENCE_ROLES = frozenset({ROLE_DISCOVERY, ROLE_BINDING, ROLE_REPOSITORY, ROLE_TEXT})

MIN_CODEX_VERSION = (0, 144, 6)
MIN_CLAUDE_VERSION = (2, 1, 251)

CODEX_EXTERNAL_FEATURES = (
    "apps", "browser_use", "browser_use_external", "browser_use_full_cdp_access",
    "computer_use", "in_app_browser", "plugins", "remote_plugin", "plugin_sharing",
    "enable_mcp_apps", "image_generation", "multi_agent", "workspace_dependencies",
    "auth_elicitation", "tool_call_mcp_elicitation", "skill_mcp_dependency_install",
    "hooks", "tool_suggest",
)


class _JsonObjectPairs(list[tuple[str, Any]]):
    """Pair-preserving JSON object used while extracting Claude structured output."""


def _pair_value(pairs: _JsonObjectPairs, key: str, default: Any = None) -> Any:
    values = [value for candidate, value in pairs if candidate == key]
    return values[-1] if values else default


def _pairs_json(value: Any) -> str:
    """Serialize a pair tree without collapsing nested duplicate object keys."""
    if isinstance(value, _JsonObjectPairs):
        return "{" + ",".join(
            f"{json.dumps(key, ensure_ascii=False)}:{_pairs_json(child)}"
            for key, child in value
        ) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_pairs_json(child) for child in value) + "]"
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _pairs_plain(value: Any) -> Any:
    if isinstance(value, _JsonObjectPairs):
        return {key:_pairs_plain(child) for key, child in value}
    if isinstance(value, list):
        return [_pairs_plain(child) for child in value]
    return value


@dataclass(frozen=True)
class Review:
    """The reviewer's final message plus a token to resume the same session, and enough
    process/usage metadata to detect real failures and reproduce a cost decision."""

    text: str
    session_ref: str | None
    raw: str
    returncode: int = 0
    error: bool = False
    usage: dict | None = None
    duration_ms: int | None = None
    failure_detail: str | None = None
    stderr: str | None = None
    provider_duration_ms: int | None = None


def claude_quota_guidance(review: Review, engine_name: str) -> str | None:
    """Recognize a failed CLI model-limit diagnostic, never successful review prose.

    This is presentation only: do not rewrite retained provider channels, retry,
    substitute a model, or infer whether another subscription pool is available.
    """
    if engine_name != "claude" or not review.error or review.returncode not in {0, 1}:
        return None
    for value in (review.failure_detail, review.stderr, review.text):
        match = re.match(
            r"\s*you['’]ve reached your (fable|opus|sonnet|haiku) limit\b",
            value or "", re.IGNORECASE,
        )
        if match:
            return (
                f"Claude model quota exhausted ({match[1].lower()}). "
                "No automatic model substitution was made. Wait for quota recovery "
                "or explicitly select another available Claude model: review/query/rebut "
                "calls use model='<available-claude-model>'; arbitrate's Claude creator/research/decider "
                "uses models={'claude': '<available-claude-model>'}. "
                "That decider override does not change fixed cleaner/attester models. "
                "For Fable exhaustion, claude-opus-5 is a possible alternative, "
                "not a guarantee of availability."
            )
    return None


def claude_safeguard_guidance(review: Review, engine_name: str) -> str | None:
    """Recognize a terminal Claude safeguard refusal and name safe recovery.

    This is diagnostic-only.  It does not retry, rewrite the provider channels,
    change the fixed arbitration cleaner/attester, or turn a failed call into a
    completed review.
    """
    if engine_name != "claude" or not review.error or review.returncode not in {0, 1}:
        return None
    pattern = re.compile(
        r"\s*(?:(?:claude|opus|sonnet|haiku|fable)(?:\s+\d+(?:\.\d+)?)?['’]s\s+)?"
        r"safeguards?\s+flagged\s+this\s+message\b",
        re.IGNORECASE,
    )
    if not any(pattern.match(value or "") for value in (
        review.failure_detail, review.stderr, review.text,
    )):
        return None
    return (
        "Claude's provider safeguard declined this request. The failed result remains "
        "non-authoritative: do not treat it as convergence, bypass the safeguard, or "
        "repeat the unchanged request after the bounded retry. Preserve the audit, then "
        "start a new run with a faithful, neutral restatement that removes accidental "
        "trigger wording, or escalate the false positive to provider support. In "
        "arbitration the cleaner and attester are separate role selections, so a "
        "decider-model override cannot recover a cleaning-phase refusal. Changing "
        "cleaner_model to evade a safeguard is unsupported."
    )


def claude_provider_guidance(review: Review, engine_name: str) -> str | None:
    """Return actionable guidance for a recognized failed Claude provider call."""
    return (
        claude_quota_guidance(review, engine_name)
        or claude_safeguard_guidance(review, engine_name)
    )


class Engine(ABC):
    name: str
    default_model: str
    #: Tiered-policy structural correction model; None keeps the strongest default.
    correction_model: str | None = None
    # argv[0] — needed on its own so a preflight can check the CLI is installed
    # without building a whole command line.
    binary: str

    # Capability profile for roles that must not investigate a repository (the
    # arbitration cleaner and attester). Enforced where the engine layer can
    # enforce it; see the subclass notes.
    text_only: bool = False
    #: Both bundled reviewers expose first-party web tools through their own CLI.  The
    #: plan-claim phase keys off this capability so test/dummy engines are not silently
    #: asked to perform a second protocol they do not implement.
    native_web: bool = True
    role: str = ROLE_DEFAULT

    def for_role(self, role: str) -> Engine:
        if role not in EVIDENCE_ROLES and role != ROLE_DEFAULT:
            raise ValueError(f"unknown evidence role: {role}")
        clone = type(self)()
        clone.text_only = self.text_only
        clone.role = role
        clone.binary = self.binary
        return clone

    @abstractmethod
    def build_argv(self, cwd: Path, model: str, effort: str, web_search: bool) -> list[str]:
        ...

    @abstractmethod
    def build_resume_argv(
        self, session_ref: str, cwd: Path, model: str, effort: str, web_search: bool
    ) -> list[str]:
        ...

    @abstractmethod
    def parse_output(self, stdout: str) -> Review:
        ...

    def progress_from_line(self, line: str) -> str | None:
        """Translate one raw stdout line into a short human progress message, or
        ``None`` for lines that carry no user-facing signal. Engines whose CLI
        emits a single final blob (no streaming) simply inherit this ``None``."""
        return None

    def run(
        self,
        prompt: str,
        cwd: Path,
        model: str,
        effort: str,
        web_search: bool,
        runner: Runner | None = None,
        timeout: int | None = None,
        on_progress: Callable[[str], None] | None = None,
        response_schema: dict[str, Any] | None = None,
    ) -> Review:
        argv = self.build_argv(cwd, model, effort, web_search)
        return telemetry.observe(
            lambda: self._execute(
                argv, prompt, cwd, runner, timeout, on_progress, response_schema,
            ),
            engine=self.name, role=self.role, model=model, effort=effort,
            web_search=web_search, requested_timeout_sec=timeout or DEFAULT_TIMEOUT_SEC,
            operation="run", requested_session=None, injected=runner is not None,
            prompt=prompt, schema=response_schema,
        )

    def resume(
        self,
        session_ref: str,
        prompt: str,
        cwd: Path,
        model: str,
        effort: str,
        web_search: bool,
        runner: Runner | None = None,
        timeout: int | None = None,
        on_progress: Callable[[str], None] | None = None,
        response_schema: dict[str, Any] | None = None,
    ) -> Review:
        argv = self.build_resume_argv(session_ref, cwd, model, effort, web_search)
        return telemetry.observe(
            lambda: self._execute(
                argv, prompt, cwd, runner, timeout, on_progress, response_schema,
            ),
            engine=self.name, role=self.role, model=model, effort=effort,
            web_search=web_search, requested_timeout_sec=timeout or DEFAULT_TIMEOUT_SEC,
            operation="resume", requested_session=session_ref, injected=runner is not None,
            prompt=prompt, schema=response_schema,
        )

    def build_proposal_resume_argv(
        self, session_ref: str, cwd: Path, model: str, effort: str,
    ) -> list[str]:
        """Build the stricter read-only, no-web proposal continuation route."""
        if self.name == "claude":
            return [
                self.binary, "-p", "--resume", session_ref,
                "--output-format", "json", "--model", model, "--effort", effort,
                "--safe-mode", "--setting-sources", "", "--strict-mcp-config",
                "--tools", "Read,Grep,Glob", "--allowedTools", "Read,Grep,Glob",
            ]
        argv = self.build_resume_argv(session_ref, cwd, model, effort, False)
        filtered: list[str] = []
        position = 0
        while position < len(argv):
            if (
                argv[position] == "-c" and position + 1 < len(argv)
                and (
                    argv[position + 1].startswith("sandbox_mode=")
                    or argv[position + 1].startswith("web_search=")
                    or argv[position + 1].startswith("tools.web_search=")
                )
            ):
                position += 2
                continue
            filtered.append(argv[position])
            position += 1
        insert = len(filtered) - 1 if filtered and filtered[-1] == "-" else len(filtered)
        additions = ["-c", 'web_search="disabled"', "-c", 'sandbox_mode="read-only"']
        if 'approval_policy="never"' not in filtered:
            additions = ["-c", 'approval_policy="never"', *additions]
        argv = [*filtered[:insert], *additions, *filtered[insert:]]
        sandbox_values = [
            argv[index + 1] for index, value in enumerate(argv[:-1])
            if value == "-c" and argv[index + 1].startswith("sandbox_mode=")
        ]
        if sandbox_values != ['sandbox_mode="read-only"']:
            raise RuntimeError("proposal Codex continuation is not exclusively read-only")
        return argv

    def resume_proposal(
        self, session_ref: str, prompt: str, cwd: Path, model: str, effort: str,
        *, runner: Runner | None = None, timeout: int | None = None,
        on_progress: Callable[[str], None] | None = None,
        response_schema: dict[str, Any] | None = None,
    ) -> Review:
        argv = self.build_proposal_resume_argv(session_ref, cwd, model, effort)
        return telemetry.observe(
            lambda: self._execute(
                argv, prompt, cwd, runner, timeout, on_progress, response_schema,
            ),
            engine=self.name, role=ROLE_PROPOSAL, model=model, effort=effort,
            web_search=False, requested_timeout_sec=timeout or DEFAULT_TIMEOUT_SEC,
            operation="resume", requested_session=session_ref, injected=runner is not None,
            prompt=prompt, schema=response_schema,
        )

    def _execute(
        self,
        argv: list[str],
        prompt: str,
        cwd: Path,
        runner: Runner | None,
        timeout: int | None,
        on_progress: Callable[[str], None] | None = None,
        response_schema: dict[str, Any] | None = None,
    ) -> Review:
        from .runner import DEFAULT_TIMEOUT_SEC

        final_argv, cleanup = self._structured_argv(argv, response_schema)
        started = time.monotonic()
        if on_progress is not None:
            def _on_line(line: str) -> None:
                msg = self.progress_from_line(line)
                if msg:
                    on_progress(msg)

            streaming = runner or run_streaming
            try:
                result = streaming(
                    final_argv, prompt, cwd, timeout or DEFAULT_TIMEOUT_SEC, on_line=_on_line
                )
            finally:
                cleanup()
        else:
            try:
                result = (runner or run_capture)(
                    final_argv, prompt, cwd, timeout or DEFAULT_TIMEOUT_SEC
                )
            finally:
                cleanup()
        measured_duration_ms = int((time.monotonic() - started) * 1000)
        review = self.parse_output(result.stdout)
        if response_schema is not None and self.name == "claude" and not review.error:
            try:
                envelope = json.loads(result.stdout)
            except json.JSONDecodeError:
                envelope = None
            if not isinstance(envelope, dict) or not isinstance(
                envelope.get("structured_output"), dict
            ):
                review = replace(
                    review,
                    error=True,
                    failure_detail=(
                        "claude did not return the requested structured_output object"
                    ),
                )
        return self._finalize_review(
            review,
            returncode=result.returncode,
            stderr=result.stderr,
            measured_duration_ms=measured_duration_ms,
        )

    def _finalize_review(
        self,
        review: Review,
        *,
        returncode: int,
        stderr: str,
        measured_duration_ms: int,
    ) -> Review:
        """Apply process outcome semantics to an already parsed provider response."""
        # A review is failed if the process exited non-zero OR the engine reported an
        # in-band error (e.g. Claude's is_error) — the latter can occur with rc 0 and
        # non-empty stdout, which the old "rc != 0 AND empty stdout" gate silently
        # swallowed, defeating any downstream fallback.
        failed = returncode != 0 or review.error
        retained_stderr = stderr if stderr else None
        failure_detail = (
            (
                review.failure_detail or (stderr if stderr.strip() else None)
                or f"{self.name} exited with return code {returncode}"
            ) if returncode != 0
            else review.failure_detail
        )
        if failed and not (review.text or "").strip():
            detail = failure_detail or review.raw or "engine failure"
            return Review(
                text=(
                    f"[paranoia-local error] {self.name} exited {returncode}: "
                    f"{detail.strip()[:2000]}"
                ),
                session_ref=review.session_ref,
                raw=review.raw,
                returncode=returncode,
                error=True,
                duration_ms=measured_duration_ms,
                failure_detail=detail,
                stderr=retained_stderr,
                provider_duration_ms=review.duration_ms,
            )
        return replace(
            review, returncode=returncode, error=failed,
            duration_ms=measured_duration_ms,
            failure_detail=failure_detail, stderr=retained_stderr,
            provider_duration_ms=review.duration_ms,
        )

    def _structured_argv(
        self, argv: list[str], schema: dict[str, Any] | None,
    ) -> tuple[list[str], Callable[[], None]]:
        """Add provider-native structured output without changing capability flags."""
        if schema is None:
            return argv, lambda: None
        rendered = json.dumps(
            schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )
        if self.name == "claude":
            # Claude's --tools/--allowedTools are variadic.  A later --json-schema
            # is consumed as another tool value; insert before the first variadic
            # flag, exactly as the pinned-CLI live probe requires.
            indexes = [
                argv.index(flag) for flag in ("--tools", "--allowedTools") if flag in argv
            ]
            index = min(indexes) if indexes else len(argv)
            return [*argv[:index], "--json-schema", rendered, *argv[index:]], lambda: None
        descriptor, path = tempfile.mkstemp(prefix="paranoia-schema-", suffix=".json")
        try:
            os.write(descriptor, rendered.encode("utf-8"))
        finally:
            os.close(descriptor)
        os.chmod(path, 0o400)
        index = len(argv) - 1 if argv and argv[-1] == "-" else len(argv)
        final = [*argv[:index], "--output-schema", path, *argv[index:]]

        def cleanup() -> None:
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass

        return final, cleanup


class CodexEngine(Engine):
    name = "codex"
    default_model = "gpt-6.3-astra"
    # Release-pinned beta structural-correction model (docs/beta-tiered-review-plan.md).
    correction_model = "gpt-6.2-sol"
    binary = "codex"

    def _evidence_flags(self, *, resumed: bool = False) -> list[str]:
        live = self.role == ROLE_DISCOVERY
        flags = [
            "-c", 'approval_policy="never"',
            "-c", f'web_search="{"live" if live else "disabled"}"',
            "-c", "sandbox_workspace_write.network_access=false",
            "-c", "sandbox_workspace_write.exclude_slash_tmp=true",
            "-c", "sandbox_workspace_write.exclude_tmpdir_env_var=true",
            "-c", "sandbox_workspace_write.writable_roots=[]",
        ]
        if resumed:
            resumed_sandbox = (
                "workspace-write"
                if self.role in {ROLE_DISCOVERY, ROLE_REPOSITORY}
                else "read-only"
            )
            flags += ["-c", f'sandbox_mode="{resumed_sandbox}"']
        if self.role == ROLE_BINDING:
            flags += ["--disable", "shell_tool", "--disable", "unified_exec"]
            flags += ["-c", "features.view_image=false"]
        for feature in CODEX_EXTERNAL_FEATURES:
            flags += ["--disable", feature]
        return flags

    def build_argv(self, cwd: Path, model: str, effort: str, web_search: bool) -> list[str]:
        if self.role in EVIDENCE_ROLES:
            sandbox = "workspace-write" if self.role in {ROLE_DISCOVERY, ROLE_REPOSITORY} else "read-only"
            return [
                self.binary, "exec", "--json", "--ignore-user-config",
                "--skip-git-repo-check", "-s", sandbox, "-C", str(cwd), "-m", model,
                "-c", f'model_reasoning_effort="{effort}"',
                *self._evidence_flags(), "-",
            ]
        argv = [
            self.binary, "exec",
            "--json",
            # Auth still comes from CODEX_HOME, but user config (especially registered
            # MCP servers) must not widen a spawned reviewer into recursive delegation.
            # Required model/effort/web capabilities are supplied explicitly below.
            "--ignore-user-config",
            "--skip-git-repo-check",
            "-s", "read-only",
            "-C", str(cwd),
            "-m", model,
            "-c", f'model_reasoning_effort="{effort}"',
        ]
        if web_search:
            argv += ["-c", "tools.web_search=true"]
        else:
            argv += ["-c", 'web_search="disabled"']
        argv.append("-")  # read prompt from stdin
        return argv

    def build_resume_argv(
        self, session_ref: str, cwd: Path, model: str, effort: str, web_search: bool
    ) -> list[str]:
        if self.role in EVIDENCE_ROLES:
            return [
                self.binary, "exec", "resume", session_ref, "--json",
                "--ignore-user-config", "--skip-git-repo-check", "-m", model,
                "-c", f'model_reasoning_effort="{effort}"',
                *self._evidence_flags(resumed=True), "-",
            ]
        # `codex exec resume` does NOT accept -s/-C: a resumed session inherits
        # its original sandbox (read-only) and cwd. We pass -C nowhere and rely
        # on the process cwd (set by the runner). --skip-git-repo-check keeps it
        # working even if the original cwd (an isolated worktree) is gone.
        argv = [
            self.binary, "exec", "resume", session_ref,
            "--json",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "-m", model,
            "-c", f'model_reasoning_effort="{effort}"',
        ]
        if web_search:
            argv += ["-c", "tools.web_search=true"]
        else:
            argv += ["-c", 'web_search="disabled"']
        argv.append("-")
        return argv

    def progress_from_line(self, line: str) -> str | None:
        line = line.strip()
        if not line:
            return None
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            return None
        if not isinstance(event, dict):
            return None
        if event.get("type") == "thread.started":
            return "reviewer session started"
        item = event.get("item")
        if not isinstance(item, dict):
            return None
        kind = item.get("type")
        if event.get("type") == "item.started" and kind == "command_execution":
            command = str(item.get("command", ""))
            return f"running: {command}"[:_PROGRESS_MSG_MAX]
        if event.get("type") == "item.started" and kind == "mcp_tool_call":
            return f"tool call: {item.get('server')}.{item.get('tool')}"[:_PROGRESS_MSG_MAX]
        if event.get("type") == "item.completed" and kind == "agent_message":
            text = item.get("text")
            if isinstance(text, str) and text.strip():
                return " ".join(text.split())[:_PROGRESS_MSG_MAX]
        return None

    def parse_output(self, stdout: str) -> Review:
        thread_id: str | None = None
        binding_activity = False
        last_message: str | None = None
        usage: dict | None = None
        error = False
        failure_detail: str | None = None
        for line in stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            etype = event.get("type")
            if etype == "thread.started":
                thread_id = event.get("thread_id") or thread_id
            if etype in {"error", "turn.failed"}:
                error = True
                detail = event.get("error")
                if isinstance(detail, dict):
                    detail = detail.get("message")
                if not isinstance(detail, str):
                    detail = event.get("message")
                if isinstance(detail, str):
                    failure_detail = detail
            if etype == "turn.completed":
                u = event.get("usage")
                if isinstance(u, dict):
                    usage = u
                # Codex can emit a transient top-level error while retrying a
                # model stream and still finish the turn successfully.  The
                # terminal event, not an earlier recovered event, governs the
                # process result.
                error = False
                failure_detail = None
            item = event.get("item")
            if isinstance(item, dict):
                if self.role == ROLE_BINDING and item.get("type") not in (
                    "agent_message", "reasoning", "error",
                ):
                    binding_activity = True
                if item.get("type") == "agent_message":
                    text = item.get("text")
                    if isinstance(text, str):
                        last_message = text
                elif item.get("type") == "error":
                    error = True
                    detail = item.get("message") or item.get("text")
                    if isinstance(detail, str):
                        failure_detail = detail
        if binding_activity:
            error = True
            failure_detail = failure_detail or "Unexpected tool or non-message activity during binding"
        return Review(
            text=last_message or "", session_ref=thread_id, raw=stdout, error=error,
            usage=usage, failure_detail=failure_detail,
        )


# Read-only tool allowlist for the Claude engine. In `-p` mode a tool that
# needs permission and isn't allowlisted is auto-denied (no human to prompt),
# so this is the reviewer's whole capability surface.
CLAUDE_RO_TOOLS = [
    "Read", "Grep", "Glob", "LS", "NotebookRead", "TodoWrite",
    "Bash(git log:*)", "Bash(git diff:*)", "Bash(git show:*)",
    "Bash(git status:*)", "Bash(git blame:*)", "Bash(git ls-files:*)",
    "Bash(git rev-parse:*)", "Bash(git cat-file:*)", "Bash(git shortlog:*)",
]
CLAUDE_WEB_TOOLS = ["WebSearch", "WebFetch"]
# Redundant belt-and-braces over the allowlist above, which is what actually
# bounds the reviewer. Every NAME here must exist in the installed Claude Code,
# because the CLI rejects an unknown deny rule with
#   Permission deny rule "X" matches no known tool — check for typos.
# and that line contaminates the engine's structured output, so every review on
# this engine fails to parse. `MultiEdit` was removed from Claude Code (absent
# in 2.1.197) and was dropped here for that reason; it denied nothing either
# way, since a tool that is not allowlisted is auto-denied in `-p` mode.
CLAUDE_DENY_TOOLS = ["Write", "Edit", "NotebookEdit"]


class ClaudeEngine(Engine):
    name = "claude"
    default_model = "claude-fable-5-2"
    correction_model = "claude-opus-5-5"
    binary = "claude"

    def _evidence_tools(self) -> str:
        if self.role == ROLE_DISCOVERY:
            return "WebSearch"
        if self.role == ROLE_REPOSITORY:
            return "Read,Grep,Glob"
        return ""

    def _evidence_argv(self, model: str, effort: str) -> list[str]:
        tools = self._evidence_tools()
        return [
            "--output-format", "json", "--model", model, "--effort", effort,
            "--safe-mode", "--setting-sources", "", "--strict-mcp-config",
            # `--tools` narrows availability; it does not grant permission in
            # headless `-p` mode. Keep both boundaries identical so discovery can
            # actually use WebSearch while binding/text remain genuinely tool-less.
            "--tools", tools, "--allowedTools", tools,
        ]

    def _allowed(self, web_search: bool) -> str:
        # text_only: an EMPTY allowlist. In `-p` mode a tool that needs permission
        # and isn't allowlisted is auto-denied, so this is a real capability
        # boundary for the cleaner/attester roles, not just an instruction.
        if self.text_only:
            return ""
        tools = list(CLAUDE_RO_TOOLS)
        if web_search:
            tools += CLAUDE_WEB_TOOLS
        return ",".join(tools)

    def build_argv(self, cwd: Path, model: str, effort: str, web_search: bool) -> list[str]:
        if self.role in EVIDENCE_ROLES:
            return [self.binary, "-p", *self._evidence_argv(model, effort)]
        return [
            self.binary, "-p",
            "--output-format", "json",
            "--model", model,
            "--effort", effort,
            "--permission-mode", "default",
            # Hermetic read-only: load NO settings files, so the reviewed repo's
            # (or the user's global) .claude allow-lists cannot widen the
            # reviewer beyond paranoia's --allowedTools. This is a flag on the
            # spawned subprocess only — it does not affect any other `claude`.
            "--setting-sources", "",
            "--allowedTools", self._allowed(web_search),
            "--disallowedTools", ",".join(CLAUDE_DENY_TOOLS),
        ]

    def build_resume_argv(
        self, session_ref: str, cwd: Path, model: str, effort: str, web_search: bool
    ) -> list[str]:
        if self.role in EVIDENCE_ROLES:
            return [
                self.binary, "-p", "--resume", session_ref,
                *self._evidence_argv(model, effort),
            ]
        return [
            self.binary, "-p",
            "--resume", session_ref,
            "--output-format", "json",
            "--model", model,
            "--effort", effort,
            "--permission-mode", "default",
            "--setting-sources", "",
            "--allowedTools", self._allowed(web_search),
            "--disallowedTools", ",".join(CLAUDE_DENY_TOOLS),
        ]

    def parse_output(self, stdout: str) -> Review:
        try:
            pair_data = json.loads(stdout, object_pairs_hook=_JsonObjectPairs)
        except json.JSONDecodeError:
            return Review(text=stdout.strip(), session_ref=None, raw=stdout)
        if not isinstance(pair_data, _JsonObjectPairs):
            return Review(text=stdout.strip(), session_ref=None, raw=stdout)
        data = _pairs_plain(pair_data)
        structured_values = [
            value for key, value in pair_data if key == "structured_output"
        ]
        usage: dict | None = None
        tokens, cost = data.get("usage"), data.get("total_cost_usd")
        if tokens is not None or cost is not None:
            usage = {"tokens": tokens, "cost_usd": cost}
        structured = structured_values[-1] if structured_values else None
        text = (
            _pairs_json(structured)
            if isinstance(structured, _JsonObjectPairs) else str(data.get("result", ""))
        )
        duplicate_structured = len(structured_values) > 1
        is_error = bool(data.get("is_error", False)) or duplicate_structured
        denied = {
            item.get("tool_name")
            for item in data.get("permission_denials", [])
            if isinstance(item, dict) and isinstance(item.get("tool_name"), str)
        } if isinstance(data.get("permission_denials", []), list) else set()
        required = set(filter(None, self._evidence_tools().split(",")))
        denied_required = sorted(required & denied)
        permission_failure = (
            "required evidence tool permission denied: " + ", ".join(denied_required)
            if self.role in EVIDENCE_ROLES and denied_required else None
        )
        return Review(
            text=text,
            session_ref=data.get("session_id"),
            raw=stdout,
            error=is_error or permission_failure is not None,
            usage=usage,
            duration_ms=data.get("duration_ms"),
            failure_detail=(
                "claude returned duplicate structured_output envelope keys"
                if duplicate_structured else text if is_error else permission_failure
            ),
        )


_ENGINES: dict[str, type[Engine]] = {
    "codex": CodexEngine,
    "claude": ClaudeEngine,
}

# Arbitration roles pin their models explicitly rather than inheriting
# `default_model`: the cleaner must be Opus, and resolving it through the engine
# default would silently give it Fable instead.
CLEANER_ENGINE = "claude"
CLEANER_MODEL = "claude-opus-5"
ATTESTER_ENGINE = "codex"
ATTESTER_MODEL = "gpt-6.3-astra"


# Default reasoning effort by model family, used only when neither the call nor
# `.paranoia.toml` sets `effort`. Other model families keep the tool's own default.
MODEL_FAMILY_EFFORT = {"fable": "medium", "astra": "high", "opus": "high", "sol": "high"}


def model_family(model: str) -> str | None:
    """The MODEL_FAMILY_EFFORT family named by a model ID, if any."""
    for token in re.split(r"[-._]", model.lower()):
        if token in MODEL_FAMILY_EFFORT:
            return token
    return None


def default_effort(model: str, *, fallback: str) -> str:
    family = model_family(model)
    return MODEL_FAMILY_EFFORT[family] if family is not None else fallback


def get_engine(name: str, *, text_only: bool = False) -> Engine:
    try:
        engine = _ENGINES[name]()
    except KeyError:
        raise ValueError(
            f"unknown engine {name!r}; choose one of {sorted(_ENGINES)}"
        ) from None
    if text_only:
        engine.text_only = True
    return engine


def all_engines() -> tuple[Engine, ...]:
    """Every registered engine, in registry order.

    Arbitration fans out to all of them and requires unanimity. Note that vendor
    *ordering* here must never decide which decider sees which option order — that
    comes from the recorded seed (see `arbitration.forward_engine`).
    """
    return tuple(cls() for cls in _ENGINES.values())


def _cli_version(binary: str) -> tuple[int, int, int]:
    result = subprocess.run([binary, "--version"], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"cannot run {binary} --version: {result.stderr.strip()}")
    match = re.search(
        r"(?<![\d.])(\d+)\.(\d+)\.(\d+)([-+][0-9A-Za-z.-]+)?",
        result.stdout,
    )
    if not match:
        raise RuntimeError(f"cannot parse {binary} version from {result.stdout.strip()!r}")
    qualifier = match.group(4) or ""
    if qualifier.startswith("-"):
        raise RuntimeError(
            f"{binary} evidence mode does not support prerelease CLI versions; "
            f"found {match.group(0)}"
        )
    return tuple(int(part) for part in match.groups()[:3])


def require_evidence_profile(engine: Engine) -> str:
    minimum = {
        "codex": MIN_CODEX_VERSION,
        "claude": MIN_CLAUDE_VERSION,
    }.get(engine.name)
    if minimum is None:
        raise RuntimeError(f"no evidence profile for engine {engine.name!r}")
    actual = _cli_version(engine.binary)
    if actual < minimum:
        minimum_text = ".".join(str(part) for part in minimum)
        actual_text = ".".join(str(part) for part in actual)
        raise RuntimeError(
            f"{engine.name} evidence mode requires CLI >= {minimum_text}; "
            f"found {actual_text}. Install a supported version."
        )
    return ".".join(str(part) for part in actual)
