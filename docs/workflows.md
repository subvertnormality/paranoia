# Use Paranoia on a project

[Implement a feature](#implement-a-feature) · [Choose a tool](../README.md#choose-a-tool) · [Interpret a review](#tracked-reviews) ·
[Resume a pause](#correction-checkpoints) · [Fix setup problems](#troubleshooting)

Copy a quoted prompt into your coding agent. The JSON blocks are for direct MCP calls. Replace example paths, branch names, IDs and
session references with values from your project. A host may ask for the
arguments alone. Verify the paths exist and use a fresh lineage for new work.

## Implement a feature

> Use Paranoia to prevent overdrafts. Customers can spend their full balance.

Start with the [human walkthrough](../README.md#implement-a-feature).
Your agent should inspect the current debit path, agree on observable
success and challenge the plan before coding. It should exercise both
a refusal and a valid payment through the API, then read the ledger
independently. A new helper or a green test count alone proves neither.

Ask for the reviewed revision, each observed result, the independent verdict
and anything still unverified. Before review, confirm the tested fix is in
the commit. If it exists only locally, defer the branch comparison. An
authorised local review can check those edits in a separate history. It
cannot establish committed clearance.
[Agent procedure](llm-reference.md#from-request-to-result) ·
[Worked acceptance checks](acceptance.md#example-of-an-eval-that-catches-the-wrong-result)

### What we learned building Paranoia

The [arbitration change](https://github.com/subvertnormality/paranoia/pull/165)
took 23 code review rounds. One real risk was that a misspelled option field
could silently replace a fixed shortlist with generated choices. A good
check sends the typo through the public interface and verifies rejection
before any model call, then sends a valid shortlist and checks the choices
reach the vote. This protects the decision without prescribing a parser.

In the [documentation review](https://github.com/subvertnormality/paranoia/pull/168)
a green suite missed a bad instruction. Two plans both needed a final review.
One had a supported claim and the other a refuted claim. Only the first was
ready to rerun unchanged. We added a [paired regression](../tests/test_reader_docs.py)
and fixed each affected guide together.

Use the same approach when a review stalls. Ask which result is still wrong,
what would expose it and whether one change resolves several findings.
A long review is a reason to reassess the approach. It doesn't prove quality.

## Implement a specification

> Use Paranoia to migrate customer records to the new directory. Keep old
> exports readable, skip archived records and make interrupted imports safe
> to retry. Customers must see only their own data.

Or point to the authoritative document.

> Use Paranoia to implement `specs/import.md` revision 3 with amendment A.

Expect your agent to check what governs, turn the promises into tests,
challenge the plan and verify the assembled change. See the
[worked migration](specification-delivery.md) and [agent procedure](llm-reference.md#from-request-to-result).
For planning alone, make the boundary explicit.

> Use Paranoia to draft and review a plan for `specs/import.md`. Stop before implementation.

## Work from a mockup

> Use Paranoia to implement the attached Edit profile mockup. Match the
> mobile layout at 390 px. Keyboard users must be able to save with Enter.

An agent with image access should describe what it sees and separate it
from what you told it. If it can't see the attachment, supply a readable
reference or describe the layout. Confirm only ambiguities that affect
success, such as whether exact spacing is contractual. A screenshot
doesn't specify desktop behavior, focus order or what a save persists.

For this demo, suppose you also agree that Save comes first in the tab
order and allow one pixel of alignment tolerance. The host can now write
two separate checks.

- **C1.** At a 390 CSS pixel viewport, Save changes sits above Cancel.
  Their left and right edges align within one pixel and neither clips.
- **C2.** From a fresh page Tab reaches Save changes first. Enter shows
  Saved. In a real profile editor also reload and check the changed field
  if persistence is part of the request.

A host can measure both rectangles and record the focused control and
result. In a local Chromium exercise, both buttons started at 24 px and
were 342 px wide. A version that skipped Save in the tab order produced
the identical screenshot. Tab reached Cancel and Enter never showed Saved.
Both grid and flex layouts passed when keyboard access worked.

The host does the browser work. Send the approved criteria and observations
as text through the [normal handoff](acceptance.md#carry-the-evidence-into-code).
The review calls have no image attachment field. Don't assume a reviewer
saw the chat image. Keep visual fidelity unverified if the required
comparison is unavailable.

## Ask a focused question

> Ask Paranoia whether the payment retry loop can charge twice. Keep web search off.

Use `query` for a focused second opinion.

```json
{
  "name": "query",
  "arguments": {
    "web_search": false,
    "question": "Can this retry loop duplicate a payment?",
    "repo_path": "/absolute/path/to/project",
    "files": [{"path": "src/payments/retry.py", "reason": "retry owner"}]
  }
}
```

It returns a direct, cited answer with a confidence level and does not create a
tracked review.

## Review a plan

> Use Paranoia to review docs/overdraft-plan.md. What bug could pass these checks?

Expect design findings and evidence gaps. This request stops before coding.
To authorise plan revisions too, try this.

> Improve docs/overdraft-plan.md with Paranoia until it clears. Leave the code alone.

Tracked plan reviews require an explicit, stable lineage (the key for one review history) because plans do not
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
review. See [external claim verification](how-it-works.md#external-claim-verification)
for the evidence model and limits.

Plan proposals use `plan-artifact.md` as a virtual diff label and bind the exact
captured plan bytes. The handoff identifies whether the source was `plan_text` or
`plan_path` and where a path-backed plan came from. Evidence capture, binding, or
cold-attestation failures remain evidence-work debt; Paranoia will not turn
those operational failures into suggested factual rewrites.

## Review a branch or working tree

> Review this branch against main using Paranoia.

This works without a plan or acceptance criteria. Ask for changes explicitly
if you want the agent to act on the findings.

> Use Paranoia to review this branch, fix confirmed issues and rerun the checks.

Without permission to commit, the agent can review local repairs against
HEAD separately. Resume the original branch comparison against its base
after an authorised commit. A local review cannot cover those earlier commits.

If a plan already exists, name it.

> Use Paranoia to check this branch against docs/overdraft-plan.md.

This request binds the existing plan from the first code review.
It doesn't ask for a new design review. Expect gaps where observations are missing.

> Review my uncommitted changes using Paranoia. Report findings only.

For committed work, make sure the base and head resolve locally. The example
below starts a **standalone committed review**. For the plan-bound version
use the [paired PLAN and CODE examples](llm-reference.md#critique_plan).
Choose the route before starting a new code history. The two explicit flags
keep this request tracked even when repository defaults select one-shot review.

```json
{
  "name": "critique_branch",
  "arguments": {
    "repo_path": "/absolute/path/to/project",
    "base_ref": "main",
    "lineage": "payments-42-standalone",
    "class_closure": true,
    "converge": true,
    "round": 1,
    "diff_intent": "Decline overdrafts without changing the ledger.",
    "stakes": "Internal API with authenticated clients. Losing a debit is serious.",
    "web_search": false
  }
}
```

For local edits, use `include_uncommitted: true`. This changes the comparison
to the working tree against HEAD. The default packet route snapshots local
content for review. Commit and test before requesting outcome credit.

Choose inputs for the decision you need.

- `diff_intent`: the intended outcome and candidate-specific eval observations;
- `project_summary`: neutral project context;
- `stakes`: the actual deployment, trust, scale, and failure consequences;
- `focus`: an optional narrow concern; and
- `already_raised`: short, accepted, `file:line`-cited claims from earlier rounds.

You can bind an approved implementation plan to the branch review with
`plan_text` or an absolute `plan_path`. Use the [LF-only branch format](tool-reference.md#branch-contract-format),
including for plans approved from CRLF files. Retain the approved text
and pass its `plan_digest` when using a path. Round 1 freezes that
contract for the lineage; later rounds verify the implementation against the same
text. Keep the same state root. After switching environments restore that
root, supply the same plan at the higher label and verify `PLAN-DIGEST`.
Stop if state is unavailable. Changing the contract requires a new lineage.

[Prepare a plan-bound review](acceptance.md#carry-the-evidence-into-code)
before starting the code lineage. The example above starts without a contract.

## Tracked reviews

> Continue the existing Paranoia review using the fixes I just committed.

Read the last server verdict and its reasons. The **round** is a label you
supply. The **phase** tells you what the reviewer will do. A clean census can
still return BLOCKED because the independent final has yet to run.

1. **Census.** Three reviewers search independently. A fourth call combines
   their findings. Check whether the blockers contradict the promised result.
2. **Correction.** Reproduce the original failure, fix the cause and test the
   repair. Use a higher label after a settled review. Keep the lineage and
   stakes stable. If you dispute a finding, [present evidence](#challenge-a-finding).
3. **Final.** A pending structural final can coincide with a blocked claim.
   For verified plans read the governing `CONVERGENCE`, `CLAIM-CLOSURE` and
   actionable source packets first. Correct refuted wording. Resolve missing
   evidence for unverified claims. On audit failure fix the processing problem
   and preserve the wording. Continue on the same lineage at a higher round.
   Repeat unchanged only when the final is the sole remaining step.
   Use the engine that owns the final. See [final routing](tool-reference.md#final-routing)
   if the report omits the engine.
4. **Delivery.** Check the governing `CONVERGENCE` and any separate
   [outcome assessment](acceptance.md#if-the-review-clears-but-the-outcome-does-not).
   Structural clearance by itself cannot establish the promised behavior.

### Review a suggested patch

> Check Paranoia’s proposed fix against the failing case. Explain any gaps before applying it.

By default (`propose_patch` omitted), the source reviewer is asked for a supplemental
unapplied candidate diff after a blocked census (the successful census lane author) or a blocked
cold final (that final's own session) has settled, using that review's model and effort.
Clean results report `NOT-NEEDED`; correction rounds, dirty, one-shot and
closure-disabled reviews report an inert `UNAVAILABLE` and make no proposal call.
`false` makes zero proposal calls; explicit `true` still rejects unsupported modes. The
proposal is read-only, bound to the reviewed snapshot and complete target/class context,
locally validated against pinned source, separately audited, and never applied
or tested by Paranoia. The original verdict, durable state, and convergence
trailer remain authoritative. A dirty caller tree blocks branch proposal spend;
later ref or preimage movement marks a returned candidate stale.
Clean expanded Git LFS files are recognized by verified pointer size and SHA-256
without running repository filters. Unsupported pointers remain unavailable;
proposed edits still require exact committed preimages.

Inspect and amend the candidate deliberately, run appropriate
checks, and submit the changed artifact in the next round. A proposal is never proof of
repair. Pass `propose_patch: false` for architectural or missing-authority findings or
when you already have a complete verified repair.

On the next tracked round, report what you did with a pending proposal through the
optional `prior_proposal_disposition` argument: the exact `PROPOSAL-AUDIT-JSON` basename,
`status` (`applied`, `partially-applied`, or `departed`), and `departed_targets` mapping
each departed addressed target to a one-line reason. Omission is allowed and reports
`PROPOSAL-DISPOSITION: none-recorded`. This record never enters
reviewer prompts or clearance and does not establish that a repair works. See the
[caller contract](tool-reference.md#proposal-disposition) and
[its design record](proposal-disposition-138-plan.md); Git LFS handling is
specified in [the LFS cleanliness contract](lfs-proposal-cleanliness-139-plan.md).

## Correction checkpoints

> Use the Paranoia checkpoint to retest the original failures before editing.
> Dispute anything the evidence already rules out.

When a settled review prints `CHECKPOINT DUE`, use its `review_triage`
template **before editing**. It already contains the next checkpoint token
and every blocking ID. Fill the blank fields and include it on the next
higher round. If you missed the notice, the next call pauses as described below.

Count settled rounds, including clean ones. With open blocking findings the
check is due every **two** rounds for tracked PLAN and every **four** for
a tracked branch with a frozen plan. Skipping labels changes nothing.
Contract-free branches and debt-free finals are unaffected.

Compare the work to the original request even if the blocker count falls.
If a reader guide proposes a future study, flag a sentence that falsely
claims the study succeeded. Asking for a study runner adds a new deliverable.
Dispute that demand before editing. If the decision requires more scope,
stop and ask the owner. A checkpoint cannot judge the truth of your answer.

If you receive `REVIEW-PAUSED`, use the printed `CHECKPOINT` token and debt IDs.
For example, after four settlements you may still be waiting to start round 5.

1. Compare each original test with current evidence. A different failure needs
   its own material impact. A preference for more detail can wait. A decision
   based on evidence the voters didn't share can change the result.
2. Add the following **argument fragment** to the pending call. Replace the
   token and example ID. Supply exactly one row per blocking finding.
3. Retry the same pending label, keeping the same lineage and pending
   `prior_proposal_disposition`. The pause consumed no review or proposal.
   Triage records your reasoning. The independent reviewer still decides.

```json
{
  "review_triage": {
    "checkpoint": "<copy the CHECKPOINT token>",
    "blockers": [
      {
        "id": "D1",
        "basis": "C1",
        "check": "A 101-cent request against 100 was declined but posted a debit.",
        "consequence": "The customer loses money on a payment reported as declined."
      }
    ]
  }
}
```

For `basis`, use `requested` for a PLAN obligation or the exact criterion ID
for CODE, `independent` for another material
risk or `disputed` to explain why the alleged harm does not apply. Give 1–600
characters each for `check` and `consequence`. Do not reuse another token.
If the triage audit is unavailable, keep a local copy of your submission.

## Challenge a finding

> Ask the same Paranoia reviewer to reconsider the race finding using the lock at db.py:74.

When a completed review supplies an eligible `session_ref`, use it with
specific counter-evidence. Replace the example session before submitting.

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
The unbound form is non-mutating. One-off debt with an empty `class_ids` list has no
class-bound rebut authority. Dispute it with unbound rebut using session_ref
and rebuttal, omitting all four binding fields. Carry the counter-evidence and
any concession into the next critique correction's focus; debt stays open until
validated settlement. Zero open classes alone never means convergence: blocking
one-off debt still gates the governing CONVERGENCE verdict.

During correction, a persistence notice can offer [bound rebut](tool-reference.md#rebut)
before any gate. For an eligible active blocking class, optional
`lineage`, `class_id`, `debt_id`, and `lineage_mode` arguments bind the result
to one current durable target. `HOLD` is audit-only. A validated `CONCEDE`
closes that debt and closes its class only when no sibling blocker remains.
It never grants clearance. Check the remaining blocking findings. If any
survive, address them before requesting another correction. If the concession
closed the last one, [check claims before the required final](#tracked-reviews).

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

## Arbitrate a decision

> Use Paranoia to arbitrate how to represent a threshold in our logs.
> It must round-trip four decimal places. Use repository evidence only.

To restrict the ballot, specify the alternatives.

> Use Paranoia to compare only Decimal and scaled integers for the logging
> threshold. It must round-trip four decimal places. Use repository evidence only.

For repository-only arbitration disable both research and web search.
Treat a provisional choice as unresolved. Neither prompt authorises edits.

For an open question, give both vendors the same requirements. Each proposes
two alternatives before fresh sessions vote. Omit
options or supply up to four. Use `closed_options: true` with two to four
options to skip generation. See [the design](open-arbitration-plan.md).

`arbitrate` runs both vendors independently over one pinned repository snapshot.
This example implements the fixed shortlist above.

```json
{
  "name": "arbitrate",
  "arguments": {
    "repo_path": "/absolute/path/to/project",
    "research": false,
    "web_search": false,
    "decision": "Choose the numeric type for the logging threshold.",
    "context": "The logged threshold must round-trip four decimal places.",
    "closed_options": true,
    "options": [
      {"id": "opt-scaled", "statement": "Store the threshold as an integer in ten-thousandths."},
      {"id": "opt-decimal", "statement": "Store the threshold as a Decimal."}
    ],
    "stakes": "Internal CLI; the threshold is used only in a log line.",
    "files": [{"path": "scripts/lib/registry.py", "reason": "current writer"}]
  }
}
```

Put facts shared by every option in `context`. Put each option's distinct
mechanism, scope, tradeoffs, and consequences in its own `statement`. This example disables external research. With default research enabled, Paranoia gives both deciders the same server-captured evidence
with live browsing disabled. Python computes the outcome rather than asking a
third model to choose between the votes.

`arbitrate` is the only tool that consumes both subscriptions in one call. Read
its [full reference](tool-reference.md#arbitrate) before relying on the
outcome or using `retain_snapshot`.

Captured evidence supports text-bearing PDFs and single-document EDGAR SGML
filings as well as ordinary HTML and plain text. Arbitration can use explicitly
labelled quote windows from larger captures; plan verification retains complete
source context. Per-claim binding diagnostics explain capture failure, budget
exclusion and model rejection. See [capture and binding policy](tool-reference.md#captured-filing-evidence).

For a repository-only decision disable both `research` and `web_search`.
Make constraints explicit. Each creator sees at most 16,000 bytes of complete
hinted UTF-8 files in total and cannot explore the repo. A skipped file can
leave a proposal uninformed. Check the [outcome table](tool-reference.md#arbitrate)
before acting. A provisional choice is never a settled selection.

## One-shot reviews

> Give me a one-off Paranoia review of this branch. No fixes or follow-up rounds.

For a design sketch, try this instead.

> Give me a one-off Paranoia review of docs/overdraft-plan.md. Don't implement it.

Expect advice without tracked clearance. One request can still make multiple calls.

For an exploratory branch review with no durable convergence state, use this **argument fragment**.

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
with your own details). The authoritative [SEC request identity policy](tool-reference.md#sec-request-identity-policy)
defines accepted contact tokens and limits. It is used only for `sec.gov` and its subdomains, including
after redirects, and retained on the existing single 403 retry. Other hosts keep
the generic headers. Invalid configuration blocks SEC capture with a value-free
diagnostic; unset configuration preserves existing behavior. A declared identity
does not guarantee access or establish source authority.

## Troubleshooting

| Symptom | Next step |
|---|---|
| No tools after registration | Verify the saved absolute executable path, reviewer argument and scope with the [host checks](../README.md#quickstart). Restart the host. |
| Server connects but the reviewer fails | Check the reviewer CLI version, sign-in, model access and quota in the environment that starts the host. A connection alone proves none of these. |
| Codex times out | Set `tool_timeout_sec = 15000` in the existing server section. Check the audit and durable round before retrying. |
| Missing verdict or schema error | Check the tool's fields and spelling. Input rejection can occur before a report exists. Do not treat it as clearance. |
| Plan lineage rejected | Use a stable mode-specific key. Never share a lineage between plan and code. |
| `STATE-UNAVAILABLE` | Stop. Preserve the state and pending marker. Inspect the reported path and resolve the underlying cause before continuing. Logs cannot replace state. |
| Claim verification failed | Check the recorded phase and reason. Repair retrieval or input limits, then rerun the same lineage at a higher label. A processing error does not refute the claim. |
| `PASS quote differs` | Follow [outcome recovery](acceptance.md#if-the-review-clears-but-the-outcome-does-not) before spending another call. |

For quotas and provider refusals, see [provider recovery](tool-reference.md#provider-recovery).
