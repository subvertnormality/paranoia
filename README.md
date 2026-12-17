# Paranoia

Ask a second coding agent to review your work. If you build with Claude Code,
Codex can check the change. If you build with Codex, Claude Code can review it.
For a design decision, both can propose alternatives and vote independently.
The [arbitration report](docs/tool-reference.md#arbitrate) identifies
generated alternatives omitted for exceeding 1,200 characters or containing protocol markers.

**Paranoia Local** is a Model Context Protocol (MCP) server. Your coding agent
(the **host**) launches it on your machine. It starts a signed-in **reviewer**
CLI, gives it the relevant evidence and returns its findings. The reviewer
doesn't apply fixes. You or your coding agent decide what to change and test.

[Walkthrough](#implement-a-feature) · [Quickstart](#quickstart) · [Choose a tool](#choose-a-tool) ·
[Read a result](#tracked-reviews) · [Agent instructions](docs/llm-reference.md) ·
[All guides](docs/README.md)

## Implement a feature

After checking [provider access and cost](#before-you-start) and completing
[setup](#quickstart), tell your coding agent what you want.

> Use Paranoia to prevent overdrafts. Customers can spend their full balance.

Here's what to expect in a project with a debit API. Your agent drives the
work. Each Paranoia call returns a review or answer. The host must be able
to follow the [caller guide](docs/llm-reference.md) and make further calls.

1. **Agree on success.** Your agent checks the API and who reads the ledger.
   A declined payment must leave the balance and ledger untouched. Spending
   exactly the balance should post one debit.
2. **Challenge the plan.** Paranoia looks for a bug the proposed checks
   would miss. A decline message alone could hide a posted debit. Your agent
   adds an independent ledger check and resolves plan blockers before coding.
3. **Implement and test.** Your agent makes the smallest change that meets
   both requirements. From separate 100-cent balances it tries 101 and 100.
   A fix that declines everything fails the second case.
4. **Review the tested change.** Your agent checks that the commit actually
   contains the fix before reviewing it against the plan. If the fix is still
   local, defer the branch comparison. A separate review of local edits can
   help but cannot verify the committed branch. If a declined debit still posts, the agent
   reproduces it, fixes the cause and reruns both checks. A fresh reviewer
   checks the whole change before clearance.
5. **See the evidence.** Expect the revision tested, the result of each
   check, the review verdict and any gaps. A clean review alone can't prove
   the ledger stayed correct. Committed evidence is required for outcome PASS.

The agent should pause for a decision that changes success, missing access,
or work beyond its authority. Commit and publication require permission.
If the host only reports the first round, point it to the
[workflow](docs/llm-reference.md#from-request-to-result). For a narrower task,
[choose a standalone request](#choose-a-tool).

### Bring a spec, mockup or larger feature

> Use Paranoia to implement the customer migration in `specs/import.md`.

> Use Paranoia to implement this mockup. People must still be able to save
> with the keyboard.

A short request works. **If you know what success looks like, say so.**
Tell your agent who needs the change, what must keep working and any
acceptance criteria you already have. That gives the reviewer a way to
challenge a plausible implementation that misses your intent. Your agent
can propose the remaining checks. You don't need to write a test plan.

Follow the [example prompts](docs/workflows.md#implement-a-specification)
and [worked migration](docs/specification-delivery.md) to see why passing
component tests can still leave the wrong customer reading a record.
An agent that can see a mockup can [translate it into checks](docs/workflows.md#work-from-a-mockup).
Paranoia reviews the plan and evidence the agent supplies.

## Before you start

Local installation still uses remote models. Repository content and prompts
can reach the providers. Use a project you can share, keep secrets out of the
review and treat local audit logs as sensitive. Reviews consume subscription
quota. A full review can run several calls and take minutes.

**Web search is on by default** for ordinary reviews and questions.
Set `web_search: false` on each call that should run without browsing.
Plan claim verification and arbitration research also fetch external sources
and require search. See [network access](docs/how-it-works.md#safety-model).

Verified plan reviews and arbitration research use Terra with Codex and Sonnet with Claude to
select passages from captured sources. Your plan reviewer still checks the
evidence independently. Arbitration keeps the chosen models for discovery
and voting. Both voters see the same evidence. A short passage can omit
an exception. For consequential claims, check the surrounding source.
Ask for [`binding_policy: session`](docs/tool-reference.md#critique_plan)
to use the previous reviewer session for passage selection.

If a plan’s captured evidence exceeds the binding budget, Paranoia can ask
discovery for smaller authoritative sources once. If the audit stays
blocked, the report identifies the captures that took the most space.

You need Git 2.36+, Python 3.11+ with venv and pip, and a signed-in reviewer CLI.
Check the row for the host you use. Arbitration needs both CLIs.

| Your host | Reviewer for ordinary calls | Check the reviewer |
|---|---|---|
| Claude Code | [Codex CLI](https://developers.openai.com/codex/cli/) 0.177.1+ for the default Astra model | `codex --version` |
| Codex | [Claude Code](https://code.claude.com/docs/en/overview) 2.1.251+ | `claude --version` |

Start the reviewer CLI once and confirm sign-in. Version checks alone cannot
show whether your subscription has access to the [required models](docs/tool-reference.md#shared-review-arguments).

After a structurally clear final on a committed branch with a frozen plan,
you can [correct the evidence](docs/acceptance.md#if-the-review-clears-but-the-outcome-does-not)
without repeating the first review. Change only `diff_intent` and ask for
the next round. A fresh final judges the updated evidence.

## Quickstart

### 1. Install the server

To install [Paranoia 1.1.2](https://github.com/subvertnormality/paranoia/releases/tag/v1.1.2),
run `git switch --detach v1.1.2` after `cd paranoia` below. Otherwise the
commands install the current default branch.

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
tool_timeout_sec = 21300
startup_timeout_sec = 60
```

If concurrent reviews hit provider rate limits, set `PARANOIA_CENSUS_WORKERS=1`
in the server environment and restart the host. This runs all three lanes
serially. It cannot restore exhausted quota. Overlapping reviews can share
read-only copies of identical files on local filesystems with hardlinks.

### 3. Check discovery, then ask a question

Restart the host in a Git project. Open `/mcp` and check for `query`, `critique_plan`,
`critique_branch`, `rebut` and `arbitrate`. Discovery doesn't run a review. For a first paid call in a repository
with a README, ask your agent the following.

> Use Paranoia’s query tool with web search off. Read the current repository
> and tell me where the README explains installation. Cite the file and lines.

Expect an answer you can check against the file. This creates no tracked
review. If setup fails, use the [troubleshooting guide](docs/workflows.md#troubleshooting).

## Choose a tool

You can use each tool independently. [More prompts and examples](docs/workflows.md)
show how to request repairs, review local edits or compare a fixed shortlist.

| Tell your agent | What you get |
|---|---|
| Review this branch using Paranoia. | [Tracked review](docs/workflows.md#review-a-branch-or-working-tree) without a plan. Findings alone don't authorise edits. |
| Use Paranoia to check this branch against docs/debit-plan.md. | Review against that plan from the start, with an assessment of available evidence at the final. |
| Use Paranoia to review docs/debit-plan.md. | [Design and acceptance checks](docs/workflows.md#review-a-plan) before implementation. |
| Give me a one-off Paranoia review of this branch. | [One report](docs/workflows.md#one-shot-reviews) without tracked clearance. |
| Ask Paranoia if a retry can charge twice. | [A cited second opinion](docs/workflows.md#ask-a-focused-question). |
| Use Paranoia to arbitrate how to store payment amounts. | [Alternatives and independent votes](docs/workflows.md#arbitrate-a-decision). A provisional choice is unresolved. |
| Challenge that finding with Paranoia using the transaction trace. | [The original reviewer's response](docs/workflows.md#challenge-a-finding). Concession alone doesn't clear the review. |

## Tracked reviews

> Use Paranoia to review this branch against main and fix confirmed problems.

This adds permission to repair. If commits aren't authorised, the agent can
check local fixes. The original branch comparison remains pending until the
fixes are committed and reviewed against the base. Without repair permission, expect the agent to report a
blocker that needs an edit. Neither version needs a prior plan review.
For a tracked review, keep going through any required final when no work
or decision is outstanding. Running a one-off review may still use several
provider calls.

Paranoia keeps the history of one review in a **lineage**. The first round
takes an inventory of findings (the **census**). Corrections check fixes.
A fresh reviewer then checks the whole change (the **cold final**).

After a clean cold final, a small plan edit or descendant commit can take the
correction route. Paranoia reviews the diff and open classes, then requires
another whole-artifact cold final. Larger changes and changes to stakes or the
branch base use a fresh census. See the [routing and delta settings](docs/tool-reference.md#shared-review-arguments)
and [changelog](CHANGELOG.md).

To pick a census model independently of the cold final, set `review_models`
in the review call or `.paranoia.toml`.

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

After every two settled rounds of tracked plan review or four of plan-bound
code review, open blocking
findings trigger `CHECKPOINT DUE`. Missing triage pauses the next call. Check the original failure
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

See [repository configuration](docs/workflows.md#configuration),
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
