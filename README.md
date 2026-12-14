# Paranoia

Ask a second coding agent to review your work. If you build with Claude Code,
Codex can check the change. If you build with Codex, Claude Code can review it.
For a design decision, both can propose alternatives and vote independently.

**Paranoia Local** is a Model Context Protocol (MCP) server. Your coding agent
(the **host**) launches it on your machine. It starts a signed-in **reviewer**
CLI, gives it the relevant evidence and returns its findings. The reviewer
doesn't apply fixes. You or your coding agent decide what to change and test.

[Quickstart](#quickstart) · [Choose a tool](#choose-a-tool) ·
[Read a result](#tracked-reviews) · [Agent instructions](docs/llm-reference.md) ·
[All guides](docs/README.md)

## Before you start

Local installation still uses remote models. Repository content and prompts
can reach the providers. Use a project you can share, keep secrets out of the
review and treat local audit logs as sensitive. Reviews consume subscription
quota. A full review can run several calls and take minutes.

**Web search is on by default** for ordinary reviews and questions.
Set `web_search: false` on each call that should run without browsing.
Plan claim verification and arbitration research also fetch external sources
and require search. See [network access](docs/how-it-works.md#safety-model).

You need Git 2.36+, Python 3.11+ with venv and pip, and a signed-in reviewer CLI.
Check the row for the host you use. Arbitration needs both CLIs.

| Your host | Reviewer for ordinary calls | Check the reviewer |
|---|---|---|
| Claude Code | [Codex CLI](https://developers.openai.com/codex/cli/) 0.177.1+ for the default Astra model | `codex --version` |
| Codex | [Claude Code](https://code.claude.com/docs/en/overview) 2.1.251+ | `claude --version` |

Start the reviewer CLI once and confirm sign-in. Version checks alone cannot
show whether your subscription has access to the [required models](docs/tool-reference.md#shared-review-arguments).

## Quickstart

### 1. Install the server

Run these commands in Bash on Linux, macOS or WSL. Keep this folder in place.
The registered command will use its virtual environment.

```bash
git clone https://github.com/subvertnormality/paranoia.git
cd paranoia
python3 -m venv .venv
.venv/bin/python -m pip install .
server="$PWD/.venv/bin/paranoia-local"
"$server" --help
```

Expect usage text with `--engine`. The repository is called `paranoia`.
The installed command is `paranoia-local`.

### 2. Register one host

Use the same shell so `$server` still holds the absolute path. The examples
register a server named `paranoia` for your user. Check an existing registration
with the relevant `get` command before adding another. **`--engine` names the reviewer.**

#### Claude Code host

```bash
claude mcp add --scope user paranoia -- "$server" --engine codex
claude mcp get paranoia
```

Look for a connected stdio server with `--engine codex`.
[Claude Code registration scopes](https://code.claude.com/docs/en/mcp) control which projects can use it.

#### Codex host

```bash
codex mcp add paranoia -- "$server" --engine claude
codex mcp get paranoia
```

Look for `enabled: true` and `--engine claude`. In the existing
`[mcp_servers.paranoia]` section of `~/.codex/config.toml`, keep the saved
command and arguments and set these two keys once. The [Codex tool timeout](https://developers.openai.com/codex/mcp/)
defaults to 60 seconds. The larger value allows a long verified plan review.

```toml
tool_timeout_sec = 15000
startup_timeout_sec = 60
```

### 3. Check discovery, then ask a question

Restart the host in a Git project. Open `/mcp` and check for the five tools
below. Discovery doesn't run a review. For a first paid call in a repository
with a README, ask your agent the following.

> Use Paranoia’s query tool with web search off. Read the current repository
> and tell me where the README explains installation. Cite the file and lines.

Expect an answer you can check against the file. This creates no tracked
review. If setup fails, use the [troubleshooting guide](docs/workflows.md#troubleshooting).

## Choose a tool

| I want to… | Tool | Result |
|---|---|---|
| [Ask one question](docs/workflows.md#ask-a-focused-question) | `query` | Cited second opinion |
| [Check a plan before coding](docs/workflows.md#review-a-plan) | `critique_plan` | Findings and, by default, verified external claims where applicable |
| [Review a branch or local edits](docs/workflows.md#review-a-branch-or-working-tree) | `critique_branch` | Findings tracked across revisions |
| [Dispute a finding](docs/workflows.md#challenge-a-finding) | `rebut` | A response from the original reviewer session |
| [Compare alternatives](docs/workflows.md#arbitrate-a-decision) | `arbitrate` | Two independent votes and a computed result |

## Tracked reviews

On a feature branch with commits ahead of `main`, try this request. Replace
the example stakes with the actual operating conditions.

> Use Paranoia to review my committed branch against main, round 1, with web
> search off. This is a single-user command-line tool on a trusted machine. It reads untrusted
> files. Losing a file is serious. Rejecting an unsupported file is acceptable.
> Show me the blocking evidence before making edits.

Paranoia keeps the history of one review in a **lineage**. The first round
takes an inventory of findings (the **census**). Corrections check fixes.
A fresh reviewer then checks the whole change (the **cold final**).

| Signal | What to do |
|---|---|
| `CONVERGENCE: BLOCKED` | Read the reason. Repair a demonstrated problem, resolve a failure or follow the specific instructions below. |
| `FINAL-REGRESSION: required` | Check [claim blockers first](docs/workflows.md#tracked-reviews). Correct refuted claims or fix evidence failures. Only repeat unchanged when the final is the sole remaining step. |
| `REVIEW-PAUSED` | [Account for open blockers](#correction-checkpoints) and retry the pending label. |
| `CONVERGENCE: NOT-BLOCKED` | Structural review cleared. Check the test evidence and any separate outcome assessment before shipping. |

A proposal is an unapplied suggestion. Inspect and test it before use.
For a dispute, an unbound rebut never grants clearance. A bound rebut needs
`lineage`, `class_id`, `debt_id` and `lineage_mode` together. `HOLD` leaves
the finding open. Even a validated `CONCEDE` still needs normal review.

### Correction checkpoints

After each four settled rounds on a plan-bound code review, open blocking
findings trigger a pause before further spend. Check the original failure
and its impact. Follow the [triage example](docs/workflows.md#correction-checkpoints)
to resume without losing the pending round or proposal receipt.

### Design acceptance across cards as the coordinator

Name the consumer of each change and who will verify the combined revision.
Keep that evidence separate from individual review results. Use the
[worked handoff](docs/acceptance.md#design-acceptance-across-cards-as-the-coordinator).

### Carry the evidence into CODE

Bind the approved plan in round 1. For outcome credit, commit the change,
test that revision and report the full commit ID plus one observation for
each criterion. See the [executor guide and numbered-plan handoff](docs/acceptance.md#carry-the-evidence-into-code).

## Configuration

See [repository defaults and SEC identity](docs/workflows.md#configuration),
[privacy, cost and storage](docs/how-it-works.md#safety-model) and
[tool arguments](docs/tool-reference.md). After updating this checkout,
repeat the pip install step and restart the host.

## Development

See [Contributing](CONTRIBUTING.md) for tests and review discipline.
Agents working on this repository should start with [AGENTS.md](AGENTS.md).

## Help and maintenance

Paranoia Local is maintained by Andrew Hillel. [Open an issue](https://github.com/subvertnormality/paranoia/issues)
with the tool name, CLI versions, a minimal reproduction and a redacted error.
Leave out credentials, private source and complete audit logs.

## License

[MIT](LICENSE) © 2026 Andrew Hillel
