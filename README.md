# Paranoia

Get a cold, adversarial review of your code, plans, and technical decisions from
the other frontier coding agent.

Paranoia Local is an MCP server that connects Claude Code and Codex CLI. Install
it in one agent and it runs the other as a read-only reviewer, using that
reviewer's existing subscription and full repository context.

```text
Claude Code ──MCP──> Paranoia Local ──read-only──> Codex
Codex       ──MCP──> Paranoia Local ──read-only──> Claude Code
```

Use it to:

- review a branch, diff, or dirty working tree;
- challenge a plan against the code it describes;
- track findings and defect classes until they are closed;
- verify load-bearing plan claims against captured authoritative sources;
- ask a focused repository question;
- rebut a finding in the same reviewer session; or
- arbitrate a decision with both vendors independently.

[Get started](#quickstart) · [Choose a tool](#choose-a-tool) ·
[Plan a multi-card delivery](#design-acceptance-across-cards-as-the-coordinator) ·
[Understand tracked reviews](#tracked-reviews) · [Configure](#configuration) ·
[Full tool reference](docs/tool-reference.md) · [LLM and agent entry point](llms.txt)

## Quickstart

### 1. Install the prerequisites

You need:

- Python 3.11 or later;
- Git 2.36 or later on `PATH`; and
- the reviewing agent's stable CLI, installed and signed in:
  [Codex CLI](https://developers.openai.com/codex) 0.177.1 or later for the default Astra 6.3 model, or
  [Claude Code](https://code.claude.com) 2.1.251 or later.
  Default tiered Codex review also needs a CLI that offers the `gpt-6.2-sol`
  correction model; see [model routing](#tracked-reviews).

Most tools need only the reviewer CLI. `arbitrate` uses both vendors and needs
both CLIs.

### 2. Install Paranoia Local

```bash
git clone https://github.com/subvertnormality/paranoia-local
cd paranoia-local
pip install -e .
```

### 3. Add it to your coding agent

`--engine` names the agent that performs the review, so it is the opposite of
the agent you are configuring.

#### Claude Code: reviews performed by Codex

```bash
claude mcp add paranoia -- paranoia-local --engine codex
```

#### Codex: reviews performed by Claude Code

```bash
codex mcp add paranoia -- paranoia-local --engine claude
```

Codex defaults to short MCP timeouts, while a thorough review can take several
minutes. Add these values to `~/.codex/config.toml`:

```toml
[mcp_servers.paranoia]
command = "paranoia-local"
args = ["--engine", "claude"]
tool_timeout_sec = 15000
startup_timeout_sec = 60
```

Verify the registration with `codex mcp get paranoia`.

### 4. Request your first review

Ask your coding agent naturally:

> Use Paranoia to critique this branch against `main`. The change is intended
> to add overdraft protection to `withdraw()`. This is an internal API with
> authenticated first-party callers and no hostile local processes. Use round 1.

The corresponding MCP call is:

```json
{
  "name": "critique_branch",
  "arguments": {
    "repo_path": "/absolute/path/to/project",
    "base_ref": "main",
    "round": 1,
    "diff_intent": "Add overdraft protection to withdraw().",
    "stakes": "Internal API; authenticated first-party callers; no hostile local processes."
  }
}
```

Paranoia returns cited findings, severity tags, a reusable `session_ref`, and a
computed `CONVERGENCE` result. Fix the blocking findings, increment `round`, and
run the review again until the result is `CONVERGENCE: NOT-BLOCKED`.

## Choose a tool

| Tool | Use it when |
|---|---|
| [`critique_branch`](docs/tool-reference.md#critique_branch) | You want a full review of committed or uncommitted code |
| [`critique_plan`](docs/tool-reference.md#critique_plan) | You want a plan checked against the repository and its external premises |
| [`query`](docs/tool-reference.md#query) | You need one cited answer, not a full review |
| [`rebut`](docs/tool-reference.md#rebut) | You have evidence that a previous finding is wrong |
| [`arbitrate`](docs/tool-reference.md#arbitrate) | You need Codex and Claude to independently propose and judge solutions, or compare 2–4 fixed options |

The [complete tool reference](docs/tool-reference.md) documents every argument,
default, constraint, result, and failure mode.

## Common workflows

### Design acceptance across cards as the coordinator

**Could every card pass while the operator still gets the wrong result?**
Write down one way that could happen before dividing the work. Use it to
design a check on the assembled delivery. Then work backwards to the promises
each card must make to its consumers.

1. **Start with the operator's decision.** Who relies on the result, through
   which entry point, under what conditions? Name the harm to prevent, the
   behavior to preserve and any mandatory method. State what lies outside the
   delivery. If an uncertain premise changes the design, test it first.
2. **Follow the result across cards.** For each handoff, name the producer,
   what its consumer may assume, and what the consumer must do when that
   assumption fails. Give each promise an owner and an observable check.
   Assign a separate owner to any interaction only the integrated system can
   demonstrate. A dependency with no owner is a gap in the plan.
3. **Choose the smallest sufficient set.** For each proposed criterion, ask
   which plausible, consequential failure would escape if you removed it.
   Combine cases that test the same rule in a table. Split outcomes that can
   fail independently or need different evidence. Drop duplicate proof and
   design preferences. Keep a mandated method even if an alternative produces
   the same result.
4. **Challenge the checks before assigning implementation.** Give
   `critique_plan` the goal in `context` and the operating conditions,
   consequences and exclusions in `stakes`. Ask which broken implementation
   could pass, which sound simpler solution would fail, and which handoff
   nobody tests. Revise the plan while those choices are still open.

For each card, finish this sentence in the plan. **Given** a starting state
and input, **when** the consumer uses its normal entry point, **then** it
observes the required result and these side effects stay unchanged. Name the
independent source of the expected result and one observation that would
disprove it. Keep the implementation open unless a method is binding.

#### Worked example — recovery after a disconnect

Suppose an operator needs to know whether an account is flat after reconnecting.
The system must withhold a flat decision until it has a complete snapshot for
that account on the current connection. It must also recognise a genuinely
flat account. Use an offline replay with known inputs and a recording consumer.

| Owner | Weak criterion | Observable promise and check |
| --- | --- | --- |
| Connection | Clear the cache | Disconnect while the last result says flat. Before reconnecting, ask the snapshot reader for a current result. It must report that none is available. |
| Acquisition | Fetch positions | On the new connection, deliver one row and pause before completion. The reader must report incomplete. Finish the snapshot and compare the account and quantities with the replay inputs. |
| Decision | Check the latest snapshot | Supply a complete flat snapshot for another account, then one for the requested account on an old connection. Reject both. Accept a complete zero snapshot for the right account on the current connection. |
| Diagnostics | Add a recovery log | Compare the operator-visible account, attempt and result with the recorded decision. A start event alone must never be described as completed recovery. |

The coordinator owns the integration check. **All four cards could pass in
isolation while the application still displays a cached decision.** Exercise
the actual application path with all four changes present. Derive expected
results from the scripted account events independently of the snapshot reader.
The following delivery criteria assume the replay records every update to
the operator view, so even a briefly displayed stale result is detectable.

```text
C1: After account A was flat, disconnect and reconnect. While its new snapshot is incomplete, the operator view must withhold a flat decision, even if account B reports zero.
C2: Complete A's new snapshot with three units. The operator view must show three units for A on the new attempt and must never report A as flat during that attempt.
C3: Repeat on a fresh connection with a complete zero snapshot for A. The operator view must now report A as flat.
```

The last case catches an implementation that always withholds a decision.
The decision card can use fixed snapshots before acquisition is ready.
The coordinator must still run the replay with the real reader connected.
For a wording-only card, comparing the displayed event with the recorded event
may be sufficient. Proving account recovery is a separate obligation only
when the operator requires it.

#### Hand off and close the delivery

Put each card's criteria and evaluations in its own agreed plan when cards
are reviewed separately. Use unique IDs within each plan and identify
dependencies by card name and promised behavior. Give each executor the
relevant starting state, input, expected result, independent reference and
control. Follow the [CODE handoff](#carry-the-evidence-into-code) for that plan.

Run the interaction checks on the **combined revision**. If reviewing that
revision separately, give it its own lineage and frozen delivery plan. Paranoia
does not combine card verdicts. If a producer changes, revisit the consumers
that rely on its promise and rerun affected checks. Keep any required external
observation pending with a named owner, trigger and decisive result. For
example, if the operator also requires a paper run, the operations lead must
compare the account, attempt and displayed quantity against that run's
independent account record after the next reconnect. A passing replay alone
leaves that criterion UNVERIFIED. The project decides completion and release.

**Reusable instruction for a coordinating agent**

> Work backwards from the operator's outcome. Show how all cards could pass
> while the delivery fails. For each card, name its consumer, dependencies,
> observable promise and smallest decisive check. Give one plausible failure
> and a passing control. Assign an owner and a check to each remaining
> cross-card risk. Explain which checks require the combined build or a later
> external observation. Challenge the checks before choosing a design and
> remove any obligation that adds no distinct protection or required evidence.

### Build acceptance criteria and evals as the executor

Before you choose a design, write down **what the consumer must be able to
observe** and **how you will tell if it went wrong**. The first is an acceptance
criterion. The second is its eval. You own both and run the eval in the project.
Ask Paranoia to challenge them while changes are still cheap.

1. **Start from the operator's goal.** Give `critique_plan` the strategy in
   `context` and the operating conditions, risk and exclusions in `stakes`.
   Identify the consumer, the entry point they use, the result they need and
   anything that must stay unchanged. Ask the owner about a missing decision
   only if it changes what counts as success.
2. **Write the smallest useful check into the plan.** For a concrete input and
   starting state, name the expected result, its independent source and the
   observation that would disprove it. Include relevant side effects. Justify
   any tolerance. Reuse an existing test if it distinguishes success from failure.
   For an uncertain real-world premise, probe a real input and a control before
   committing to a design. Say which decision the result changes.
3. **Try to fool the check.** Construct a plausible bug that would still pass.
   A checker using the same generator can miss the same records. Compare both
   missing and unexpected rows against an independent population. Then try a
   correct, simpler implementation. If it fails only because the check assumes
   your design, test the observable property instead. Keep methods mandated by
   the operator, policy or an external interface binding.
4. **Show the failure and the fix.** Where feasible, run the check on the
   starting version, then through the real consumer path on the candidate.
   Include a passing control. Preserve a regression case for the underlying
   failure. A small change may need only one example and its regression test.

#### Example of an eval that catches the wrong result

Suppose the owner permits spending the entire balance and forbids overdrafts.
“Run the debit tests” says nothing about what they prove. Checking only the
response code lets a service reject the request **after** writing a debit.
Use the owner's rule and fixed starting balances to calculate the answers
independently of the debit implementation.

| Starting balance | Request through the public API | Expected response and independently read ledger |
| --- | --- | --- |
| 100 cents | Debit 101 cents | Declined, balance remains 100, no debit entry |
| 100 cents on a fresh account | Debit 100 cents | Accepted, balance becomes zero, exactly one debit entry |

The second case catches a repair that declines everything. Either a guard or a
transactional rollback can satisfy the rule if all required effects hold. A log
saying the request was checked cannot establish the final balance.

#### Carry the evidence into CODE

After PLAN converges, pass the exact agreed plan to `critique_branch` as
`plan_text` or an absolute `plan_path` on round 1 of the branch lineage.
During PLAN, start each binding criterion on a separate line with a unique
ID using C or AC, an optional hyphen and digits (`C1:`, `AC-2:`).
Refer to it elsewhere by the bare ID. An undeclared standalone ID such as
`C2` or `AC-2` leaves the inventory ambiguous, including in Markdown headings,
emphasis and tables. The final copies the
ID without punctuation. A period or closing parenthesis also works as the
delimiter at the start of a line or sentence. Prefer the colon form.

On each CODE call, use `diff_intent` to give the goal, candidate revision, inputs,
environment, command or observation source, and actual results against each
criterion. Give each binding criterion a unique label in the plan, for example
`C1: decline overdrafts without changing the ledger` and `C2: allow exact spend`.
Use the same labels for the observed results in `diff_intent`. An example handoff
after running both cases follows.

> Candidate: 0123456789abcdef0123456789abcdef01234567
>
> Isolated integration database, public debit API and ledger reads.
> Ran pytest tests/test_debit.py on Linux with a fresh account per case.
>
> C1: Debit 101 against 100 declined with balance 100 and no debit entry.
>
> C2: Debit 100 against 100 accepted with balance zero and one debit entry.

For PASS, give exactly one `Candidate:` line with the full reviewed commit ID
from `git rev-parse HEAD` (or the reviewed head ref). Working-tree reviews can
settle structural findings. Commit the candidate, run the checks on that
commit and submit a committed review to qualify for outcome credit.
Start each unbulleted result line with the exact ID and one short sentence, with
procedure, environment and supporting test or audit references on separate
lines. Repeat this evidence through the cold final. A lone named criterion
can use a single unlabelled observation if the only other line is `Candidate:`.
Keep qualifications with the
result and state any pending observation and its owner explicitly.

For an already frozen plan whose agreed criteria are one flat numbered list,
put `Acceptance: numbered items` on its own line in `diff_intent`. After any
introductory prose the plan must have one item per line, starting with
`1. `, `2. ` and so on through the end. Supply results as `1: Consumer read two.`
and `2: Ledger contained one debit.` Use those literal numbers, never
translate them into C labels. Use this only when the items themselves are
the agreed criteria. Multiple lists, nested items and mixed ID conventions
need owner clarification. Keep the existing contract and results intact.

The final matches the exact set of labelled criteria and checks each PASS against
an observation in this call. Free-form plans remain reviewable.
Without identifiable criteria or matching observations the overall outcome stays
UNVERIFIED. Matching text checks attribution. The reviewer still judges relevance,
and the project still owns the accuracy of the observations.

Supply only observations you actually made. After edits, rerun affected cases
and interactions. Reuse results only where equivalence is demonstrated and
project policy permits it. Respect required whole-candidate checks. A failing
case calls for a repair. Changing the agreed target requires an explicit owner
decision, preservation of the earlier result and a new lineage.

The independent CODE final reports **outcome acceptance** separately from
`CONVERGENCE`. PASS needs evidence for all binding criteria and constraints.
FAIL identifies a contradiction. UNVERIFIED identifies a gap or absent contract.
A defective check or material counterexample still needs a finding, even with
a green suite. If review is clear and only a future observation remains, name
who will collect it, when and what would settle it. Repeating review cannot
produce that evidence. For an omitted or stale result, run the missing check,
then request a higher round on the same lineage with all current observations.
Changed evidence can trigger a fresh census. Continue through the required cold
final. Repair code only for a demonstrated defect. The project decides completion
and release.

### Review a branch or working tree

`critique_branch` reviews `base_ref..head_ref` in an isolated temporary worktree
by default. To review local edits instead, pass `include_uncommitted: true`; that
mode necessarily reads the live working tree, but the reviewer remains read-only.

Useful inputs are:

- `diff_intent`: the intended outcome and candidate-specific eval observations;
- `project_summary`: neutral project context;
- `stakes`: the actual deployment, trust, scale, and failure consequences;
- `focus`: an optional narrow concern; and
- `already_raised`: short, accepted, `file:line`-cited claims from earlier rounds.

You can bind an approved implementation plan to the branch review with
`plan_text` or an absolute `plan_path`. The first plan-bearing round freezes that
contract for the lineage; later rounds verify the implementation against the same
text. Changing the contract requires a new lineage.

By default (`propose_patch` omitted), the source reviewer is asked for a supplemental
unapplied candidate diff after a blocked census (the successful census lane author) or a blocked
cold final (that final's own session) has settled, using that review's model and effort.
Clean results report `NOT-NEEDED`; correction rounds, dirty, one-shot and
closure-disabled reviews report an inert `UNAVAILABLE` and make no proposal call.
`false` makes zero proposal calls; explicit `true` still rejects unsupported modes. The
proposal is
read-only, bound to the reviewed snapshot and complete target/class context,
locally validated against pinned source, separately audited, and never applied
or tested by Paranoia. The original verdict, durable state, and convergence
trailer remain authoritative. A dirty caller tree blocks branch proposal spend;
later ref or preimage movement marks a returned candidate stale.
Clean expanded Git LFS files are recognized by verified pointer size and SHA-256
without running repository filters. Unsupported pointers remain unavailable;
proposed edits still require exact committed preimages.

For executing agents: inspect and amend the candidate deliberately, run appropriate
checks, and submit the changed artifact in the next round. A proposal is never proof of
repair. Pass `propose_patch: false` for architectural or missing-authority findings or
when you already have a complete verified repair.

On the next tracked round, report what you did with a pending proposal through the
optional `prior_proposal_disposition` argument: the exact `PROPOSAL-AUDIT-JSON` basename,
`status` (`applied`, `partially-applied`, or `departed`), and `departed_targets` mapping
each departed addressed target to a one-line reason. Omission is allowed and reports
`PROPOSAL-DISPOSITION: none-recorded`. Disposition is caller accounting: it never enters
reviewer prompts or clearance and does not establish that a repair works. See the
[caller contract](docs/tool-reference.md#proposal-disposition) and
[its design record](docs/proposal-disposition-138-plan.md); Git LFS handling is
specified in [the LFS cleanliness contract](docs/lfs-proposal-cleanliness-139-plan.md).

### Review a plan

Tracked plan reviews require an explicit, stable lineage because plans do not
have a branch name that can identify their history.

```json
{
  "name": "critique_plan",
  "arguments": {
    "repo_path": "/absolute/path/to/project",
    "plan_path": "/absolute/path/to/project/docs/overdraft-plan.md",
    "lineage": "payments-42-plan",
    "context": "Allow spending the full balance. Declined overdrafts must leave the ledger unchanged.",
    "round": 1,
    "stakes": "Internal API; one service team; about 1,000 requests/minute."
  }
}
```

The reviewer reads the repository to test the plan's claims about current
behavior. By default, it also verifies load-bearing external facts, requirements,
and dependency behavior. Search discovers candidate URLs; Paranoia downloads the
pages, extracts the text, binds exact passages, and uses a separate cold check for
authority and entailment. Search summaries, snippets, and user-generated content
cannot close a claim.

Set `claim_verification: false` only when you deliberately want a structural-only
review. See [external claim verification](docs/how-it-works.md#external-claim-verification)
for the evidence model and limits.

Plan proposals use plan-artifact.md as a virtual diff label and bind the exact
captured plan bytes. The handoff identifies whether the source was plan_text or
plan_path and where a path-backed plan came from. Evidence capture, binding, or
cold-attestation failures remain evidence-work debt; Paranoia will not turn
those operational failures into suggested factual rewrites.

### Ask a focused question

Use `query` for a fast second opinion:

```json
{
  "name": "query",
  "arguments": {
    "question": "Can this retry loop duplicate a payment?",
    "repo_path": "/absolute/path/to/project",
    "files": [{"path": "src/payments/retry.py", "reason": "retry owner"}]
  }
}
```

It returns a direct, cited answer with a confidence level and does not create a
tracked review.

### Challenge a finding

Every review returns a `session_ref`. Pass it to `rebut` with concrete
counter-evidence:

```json
{
  "name": "rebut",
  "arguments": {
    "repo_path": "/absolute/path/to/project",
    "session_ref": "<session_ref from the review>",
    "rebuttal": "The call is guarded by the transaction opened at db.py:74."
  }
}
```

The same reviewer session responds `CONCEDE` or `HOLD` with fresh citations.
The unbound form is non-mutating. One-off debt with an empty class_ids list has no
class-bound rebut authority. Dispute it with unbound rebut using session_ref
and rebuttal, omitting all four binding fields. Carry the counter-evidence and
any concession into the next critique correction's focus; debt stays open until
validated settlement. Zero open classes alone never means convergence: blocking
one-off debt still gates the governing CONVERGENCE verdict.

For a persistently gated class, optional
`lineage`, `class_id`, `debt_id`, and `lineage_mode` arguments bind the result
to one current durable target. `HOLD` is audit-only. A validated `CONCEDE`
closes that debt and closes its class only when no sibling blocker remains; it
never grants clearance, and the next critique still performs the normal final.
The closed debt retains a durable concession record. Later staged reviewers see
that exact prior adjudication and must provide a keyed challenge with new resolved
evidence before the same class can be violated, reopened, or replaced. The record
survives unrelated snapshot and stakes changes, but it is not an exemption from a
genuine changed occurrence.
Bound citations use the staged anchor grammar and must resolve before settlement;
tracked plan reviews retain their line count so repeated `plan:` anchors remain bounded.
When a staged plan citation fails resolution, the bounded same-session retry repeats the legal
`plan:<line-or-range>` grammar and the current plan bound. It explicitly tells the reviewer to
discard any column component rather than concatenate line and column digits; validation never
guesses, clamps, drops evidence, or partially settles an unresolved citation.
Mechanized branch classes remain predicate-owned and must be closed by a normal
`critique_branch` sweep rather than a bound rebut.


Rebut routing uses explicit server-written successful session observations in
the configured and default audit directories. A known session selects its owner
unless an explicitly supplied engine conflicts. Unknown ownership requires
`engine`; conflicting owners always block before spend. An incomplete audit
scan disables automatic routing, while an explicit engine may proceed unless a
known conflict exists. Routing does not replace durable bound-rebut authority.

### Arbitrate a decision

By default both vendors independently propose solutions before comparison. Omit
options or supply up to four. Use `closed_options: true` with two to four
options to skip generation. See [the design](docs/open-arbitration-plan.md).

`arbitrate` runs both vendors independently over one pinned repository snapshot:

```json
{
  "name": "arbitrate",
  "arguments": {
    "repo_path": "/absolute/path/to/project",
    "decision": "Choose the numeric type for the position-size threshold.",
    "options": [
      {"id": "opt-float", "statement": "Store the threshold as a float."},
      {"id": "opt-decimal", "statement": "Store the threshold as a Decimal."}
    ],
    "stakes": "Internal CLI; the threshold is used only in a log line.",
    "files": [{"path": "scripts/lib/registry.py", "reason": "current writer"}]
  }
}
```

Put facts shared by every option in `context`. Put each option's distinct
mechanism, scope, tradeoffs, and consequences in its own `statement`. Research is
enabled by default; Paranoia gives both deciders the same server-captured evidence
with live browsing disabled. Python computes the outcome rather than asking a
third model to choose between the votes.

`arbitrate` is the only tool that consumes both subscriptions in one call. Read
its [full reference](docs/tool-reference.md#arbitrate) before relying on the
outcome or using `retain_snapshot`.

Captured evidence supports text-bearing PDFs and single-document EDGAR SGML
filings as well as ordinary HTML and plain text. Arbitration can use explicitly
labelled quote windows from larger captures; plan verification retains complete
source context. Per-claim binding diagnostics explain capture failure, budget
exclusion and model rejection. See [capture and binding policy](docs/tool-reference.md#captured-filing-evidence).

## Tracked reviews

### Review phases and model routing

Tracking is on by default for branch and plan reviews. A tracked review has three
phases:

1. **Census:** three cold review lanes inspect the complete artifact, followed by
   model consolidation. See the [census execution architecture](docs/census-execution.md).
2. **Correction:** later rounds target durable debt and the effects of your fixes.
3. **Final:** after debt closes, one fresh whole-artifact regression is required.
   A clean census also advances to a final rather than clearing directly.

Model routing (`review_model_policy`, default `tiered`): census lanes, consolidation
and the cold final use `gpt-6.3-astra` at high effort or `claude-fable-5-2` at medium
effort. Targeted correction uses `gpt-6.2-sol` / `claude-opus-5-5` at high effort.
`strongest` uses the strongest model for every structural phase. Use Codex CLI 0.177.1
or later for Astra 6.3. The Sol 6.2 correction route was qualified with CLI 0.169.0.
Unsupported models fail visibly. If Astra works but Sol is unavailable, use
`review_model_policy: "strongest"`. If Astra is unavailable, upgrade the CLI or
explicitly select a supported review model; that is a custom override without
qualified acceptance. Model overrides do not replace the fixed arbitration
attester, which requires Astra 6.3. Set effort per model family with `effort_by_model` (argument or a `.paranoia.toml` `[effort_by_model]` table,
merged per family); a family entry beats the global `effort`, so
`{"sol": "high", "opus": "high"}` keeps correction at high. The model is chosen from
the authoritative durable phase, never from round labels. An explicit `model` (argument or
`.paranoia.toml`) pins every structural phase as a custom override: it can
clear, but its `BETA-ACCEPTANCE` trailer is labelled `custom-override`, and a later run without the
override needs its own strongest cold final. An effort setting counts as a custom
override only when it changes the cold final's release effort. Claim verification, `query`, `rebut` and
`arbitrate` keep the call-level model. `NOT-BLOCKED` requires a cold-final acceptance
record bound to the exact current snapshot; older `clear` state is re-verified by one
final. Each staged trailer begins with `REVIEW-ROUTING` naming the actual phase, model,
effort, policy and its source. The routing release identifier `tiered-review-beta-1` and
the `BETA-ACCEPTANCE` field name are stable wire names retained from the original release;
they do not mark the behavior as optional. The design record is
[`docs/beta-tiered-review-plan.md`](docs/beta-tiered-review-plan.md).

The engine that closes correction debt owns the resulting final-regression gate.
A different engine may still report new debt, but its clean result cannot discharge
that pending gate; the trailer names the required engine. Older unowned final state
re-enters census once rather than guessing an owner.

The retained 2026-08-23 persistent-correction acceptance predates final ownership
and is historical evidence only; it does not certify the current final-selection or
clearance route. Current owner behavior is exercised through both public handlers.

A clear census proceeds to its cold final on the same snapshot. Increase `round`
after you change the reviewed artifact to repair debt. After a clean census or clean correction (`FINAL-REGRESSION: required`), increment `round` and review the unchanged snapshot to run the cold final; edit only to repair debt. Failed or rejected rounds can reuse the
same label; a successfully settled round requires the next label to increase.

Paranoia tracks both concrete findings and reusable defect classes. Blocking
classes remain open across rounds even if a reviewer forgets to mention them.
Mechanized branch classes are rechecked against each snapshot. Plan classes are
procedural and require explicit reviewer closure. `MINOR` and `OUT-OF-SCOPE`
classes remain visible but do not block convergence.

The key trailer fields are:

| Field | Meaning |
|---|---|
| `CLASS-CLOSURE` | Open and closed reusable classes |
| `STRUCTURAL-PHASE` | The next tracked phase: `census`, `correction`, `final`, or `clear` |
| `STRUCTURAL-DEBT` | Remaining blocking findings |
| `CLAIM-CLOSURE` | External-plan-claim status, when verification is enabled |
| `REVIEW-ATTEMPTS` | Claim and structural attempts, including recovered validation retries |
| `CONVERGENCE` | The single governing `BLOCKED` or `NOT-BLOCKED` result |

`NOT-BLOCKED` means the tracked gates are clear under the stated stakes. It is a
review result, not proof that the artifact is correct.

A terminal claim-role failure renders `CLAIM-CLOSURE: AUDIT-FAILED`; claim counts are called
last accepted only when a successful audit is bound to the exact same plan snapshot. Otherwise,
including a first-audit failure or changed-plan structural preflight, preserved rows are omitted
from current actionable packets and labeled non-adjudicated history rather than rewritten as
`unverified` verdicts. Predecessor rows already rewritten by the old failure path receive the
same conservative treatment. A missing correction-control row for an active class is initialized without
discarding the other classes' counters; stale rows for inactive classes still fail closed.

Correction batches independent occurrences of one reusable class into one governing finding with
all distinct evidence anchors and an all-site remedy. Both plan and branch reviewers trace
co-asserting sites, so definitions, call sites, tests, fixtures, and contract sections are repaired
together. Each settlement retains one finding and outcome per class; historical debt IDs may close
and a fresh occurrence may receive a new ID, while the server-owned correction gate still rejects
rephrasing that leaves the class blocking.
For an unmechanized class, correction and final use the durable class invariant and procedure as
the search boundary rather than limiting review to the current debt or its known anchors. Every
site or property category named there must be inspected and accounted for before the class can be
reported satisfied; any surviving occurrences are returned together. Mechanized classes continue
to use their server-run violation predicates.
New class invariants follow the governing requirement within its supported domain; suggested
repair syntax is not a separate blocking obligation. Equivalent compliant repairs are valid
unless an explicit requirement mandates a representation. Mechanized predicates must not
match such valid alternatives: use an unmechanized procedure when a line-level predicate
cannot honestly express the violation. This authoring guidance does not override existing
classes or their canonical closure authority.

Every unmechanized class stores a closed list of stable member IDs. A satisfied census assessment,
correction outcome, or final outcome must provide exactly one separately evidenced row for every
server-supplied member ID; the server checks exact set equality before deriving and deduplicating
the existing flat durable evidence list. Different members may share an anchor. On ordinary runtime
load, a pre-inventory unmechanized class with no stored `members` field receives one deterministic
`legacy-class-<sha256(class-id)>` compatibility member. That singleton preserves the historical
whole-class evidence granularity; it does not pretend to recover an internal member set that was
never stored. Historical artifact replay remains unmigrated. The retained text register still
requires `MEMBERS` for new and replacement unmechanized classes.
An otherwise standalone correction `close` must carry an authored `satisfied` class outcome and
evidence; the server rejects a bare close through the existing bounded validation retry.
A fresh aggregate finding closes the class's narrower prior open debt after incorporating every
still-reachable predecessor occurrence, preventing duplicate blockers for one class.
The correction materializer projects every independently authored current-occurrence anchor from
the matching violated class outcome into its fresh aggregate finding, preserving authored order and
recording the derived extension in the staged audit. The same projection runs before a
non-debt-bound correction finding derives its violated outcome from
`classification.assessment_evidence`. Every projected anchor still passes the normal snapshot and
bounds validation; derivation cannot make an invalid citation valid.
Correction settlement rejects any prospective state with more than one open debt for an active class.
When a same-session validation retry succeeds, `CLASS-REGISTER` reports how many earlier payloads
were discarded, states that none of their operations applied, and includes a bounded first
validation diagnostic. The five-section review repeats bounded diagnostics under `Gaps`; `NONE`
therefore means only that the accepted payload contained no class action, not that no earlier work
was rejected.

Broad plan census and final roles also inspect proactively for one normative contract stated as
authoritative in multiple operative locations, even before the copies visibly disagree. They ask
for one authoritative definition with references or derived projections elsewhere. This is a
semantic review duty, not a repeated-token lint: examples, faithful table explanations, generated
projections, and summaries that explicitly defer to the governing definition remain valid.
Targeted correction does not reopen unrelated plan material for this audit.
The retained real-provider acceptance in
`docs/plan_restatement_acceptance_2026-09-01.json` binds the four-call broad census,
the complete operative restatement cluster, the deferred-example exemption, durable settlement,
and a separate targeted-correction scope control to exact prompts and source bytes. It then
continues that lineage through a real cold final, where the previously out-of-scope duplicate
contract is discovered and persisted. The validator replays every retained raw provider envelope
through the production extractor and public `critique_plan` handler from source-derived initial
lineages, and requires the returned result, replayable audit projection, and complete durable
successor to match. The source inventory covers the complete executable `paranoia_local` package;
raw stdout is the sole text-channel authority. Parsed response, session, usage, and failure detail
are derived from it; the observed subprocess return code is retained separately and drives replay.
Process stderr and local wall-clock duration are deliberately not claimed because neither can be
independently reproduced from stdout.

For lifecycle details, persistence controls, false-positive exemptions, and
failure recovery, read [How Paranoia works](docs/how-it-works.md).

### One-shot reviews

For an exploratory branch review with no durable convergence state, pass both:

```json
{"class_closure": false, "converge": false}
```

For a one-shot plan review, pass `class_closure: false`; `converge` is not a plan
argument. One-shot plan reviews still return structural prose and claim packets,
but no computed convergence verdict. Plan-backed branch contracts are not
available in one-shot mode.

## Configuration

Add `.paranoia.toml` to a repository to avoid repeating branch-review defaults.
Keys can be top-level or under `[paranoia]`. Precedence is call argument, then
repository configuration, then built-in default.

```toml
project_summary = "A Python booking API backed by Postgres."
base_ref = "develop"
stakes = "Internal service; authenticated callers; one team; about 1,000 requests/minute."
web_search = true
isolate = true
```

Supported keys are `base_ref`, `project_summary`, `stakes`, `isolate`,
`converge`, `class_closure`, `max_packet_chars`, `model`, `effort`,
`review_model_policy`, `effort_by_model` (a table), and `web_search`.

For `critique_plan`, `lineage` and `class_closure` are call-only arguments and
are never read from `.paranoia.toml`.

The executable accepts:

```text
paranoia-local --engine {codex|claude} [--log-dir DIR]
```

Audit records default to `~/.paranoia/logs/`. Durable review state defaults to
`~/.paranoia/lineages/` and deliberately does not follow `--log-dir`. Set
`PARANOIA_STATE_ROOT` to relocate lineage state.

For SEC evidence capture, optionally set `PARANOIA_SEC_USER_AGENT` in the server's
environment to your real application/operator identity and contact email, for
example `YourResearchTool contact@your-real-domain.example` (replace the example
with your own details). The authoritative [SEC request identity policy](docs/tool-reference.md#sec-request-identity-policy)
defines accepted contact tokens and limits. It is used only for `sec.gov` and its subdomains, including
after redirects, and retained on the existing single 403 retry. Other hosts keep
the generic headers. Invalid configuration blocks SEC capture with a value-free
diagnostic; unset configuration preserves existing behavior. A declared identity
does not guarantee access or establish source authority.

## Safety and cost

- Reviewers are read-only. The calling coding agent owns all edits and test runs.
- Committed branch reviews use temporary worktrees; dirty reviews read the live
  working tree without writing to it.
- Verified plans and arbitration use inert repository materializations that do
  not execute repository hooks, filters, helpers, symlinks, or executables.
- Reviewer subprocesses ignore user tool configuration and receive only the
  capabilities required for their role.
- Paranoia uses the CLI subscriptions you are already signed into. It needs no
  API keys and sends no Paranoia telemetry.
- Tracked census reviews use multiple model calls. `query` is the lower-cost
  choice for a single question; `arbitrate` is the most expensive tool.
- `arbitrate` normally creates no durable Git ref. Opting into
  `retain_snapshot: true` creates `refs/paranoia/arbitrate/<stamp>` until you
  delete it with `git update-ref -d <ref>`.

Read the complete [safety, evidence, state, and rate-limit model](docs/how-it-works.md).

## Troubleshooting

**The MCP call times out in Codex.** Set `tool_timeout_sec = 15000` in the MCP
configuration shown in the quickstart.

**The reviewer executable is unavailable or too old.** Run `codex --version` or
`claude --version`, update the CLI, and confirm it is signed in in the same
environment that launches the MCP server.

**A tracked plan call rejects `lineage`.** Use a globally unique, mode-qualified
key such as `myproject-42-plan`. Do not reuse a branch lineage for a plan.

**A continuing review reports `STATE-UNAVAILABLE`.** Follow the absolute state
path in the diagnostic. Repair or deliberately remove that lineage before
starting again; audit logs are not backup authority for convergence state.

**You only need a quick opinion.** Use `query`, or deliberately select the
one-shot settings described above.

## Documentation

- [Complete MCP tool reference](docs/tool-reference.md)
- [Review lifecycle, evidence, safety, state, and limits](docs/how-it-works.md)
- [Dense LLM/agent operating reference](docs/llm-reference.md)
- [Standard LLM documentation index](llms.txt)
- [Claim-verification design and acceptance notes](docs/claim_verification.md)
- [Arbitration design](docs/arbitration_plan.md)
- [Developer and acceptance documentation](docs/)

## Development

The proposed architecture/performance work is specified in
[the implementation plan](docs/review-architecture-performance-plan.md).
Its acceptance distinguishes deterministic avoided calls and bounded teardown from
provider-quality claims; it does not promise faster or more accurate reviews on
every repository. Existing review guarantees remain in force during this work.

```bash
pip install -e '.[dev]'
python -m pytest
python scripts/run_staged_protocol_mutation_checks.py
```

Tests use dependency-injected fake CLIs and do not consume subscription quota.
The [`docs/`](docs/) directory contains design records and signed-in acceptance
artifacts for provider-sensitive paths.

## Help and maintenance

Paranoia Local is maintained by Andrew Hillel. Open a GitHub issue with a minimal
reproduction, the tool name, bounded error text, and relevant CLI versions. Do
not publish secrets or a complete private audit log.

## License

MIT © 2026 Andrew Hillel

### Correction checkpoints

For a tracked CODE review with a plan, reassess open blockers before editing.
Test the original failure. If it is repaired, distinguish newly discovered
failures and explain their material consequences independently. A preference
for more diagnostic detail alone can wait. False agreement on unshared evidence
cannot. Keep one concise observed sentence per criterion on its own line.
For quote-only discrepancies after a clear final, keep the evidence, snapshot
and review settings unchanged. Use a higher round label and omit already
applied `exempt` additions. Changing evidence can start a new census.

After each four settled rounds with blocking findings still open, expect a
zero-call pause until the coordinator accounts for each blocker. See
[acceptance guards](docs/acceptance-guards-plan.md). Continue the same lineage.

Use the printed checkpoint token and the exact open debt IDs in
`critique_branch.review_triage`. For example, with one open finding, send
`{"checkpoint":"<token>","blockers":[{"id":"D1","basis":"C2","check":"The original input still selects a hidden option.","consequence":"The operator can ship the wrong change."}]}`.
Use a captured criterion ID, `independent` for a separate material defect or
`disputed` to explain why the alleged consequence does not apply. Each check
and consequence takes 1–600 characters. This is coordinator accounting only.
Reuse the same pending round and proposal disposition. The checkpoint uses
the total settlement count, including clean rounds, and ignores label gaps.
