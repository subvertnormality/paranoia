# Working on Paranoia

If you only need to **call** Paranoia, see [the agent guide](docs/llm-reference.md).
For repository changes, apply this file and the relevant binding instructions
below. Read every applicable section before editing. Cross-cutting work
requires all affected guides. User instructions take precedence.

## Find the rules for your change

| Area | Required instructions |
|---|---|
| Branch or plan review, staged schemas, state, retry, classes, triage, rebut | [Review protocol](docs/maintainers/review.md) |
| Plan claims, discovery, capture, extraction, SEC, binding, attestation, claim retry | [Evidence](docs/maintainers/evidence.md) |
| Arbitration, research, cleaning, reconciliation, patch proposals, Git admission | [Arbitration and proposals](docs/maintainers/arbitration.md) |
| Acceptance harnesses, historical receipts, class fixtures, benchmarks | [Qualification](docs/maintainers/qualification.md) |

Some rules span guides. For each task above, also follow these links when applicable.

- **Class authoring and closure** require [class definitions](docs/maintainers/qualification.md#class-definitions-and-harnesses)
  and [member coverage, correction aggregation and final ownership](docs/maintainers/evidence.md#discovery-and-continuation).
  Apply that latter section for any correction, final or plan discovery change.
- **Consolidation and rebut** also require [shared recovery](docs/maintainers/arbitration.md#shared-recovery-rules).
- **Arbitration, Git admission and proposal evidence** also require
  [source boundaries](docs/maintainers/evidence.md#external-scope-and-source-authority)
  and [capture rules](docs/maintainers/evidence.md#sec-and-filing-extraction).
- **Proposal and routing changes** require both [proposal execution](docs/maintainers/arbitration.md#proposal-execution)
  and [tiered eligibility](docs/maintainers/review.md#routing-and-tiered-acceptance).

For shared provider or model changes read all four. For user-facing changes
update the [human](README.md), [agent](docs/llm-reference.md) and
[reference](docs/tool-reference.md) paths together. Check current request
examples against the registered tools. Preserve historical inputs and results.

Keep [human prompts](docs/workflows.md), the [caller procedure](docs/llm-reference.md#from-request-to-result)
and MCP discovery consistent. Test discovery outside this checkout. Preserve
standalone review without a contract and respect the caller's authority.

## Plan, implement and verify

For multi-card delivery, follow the README coordinator guidance. Name the
consumer of each card's promise and the owner of the combined-revision check.
Keep delivery evidence separate from individual card verdicts.

Start each binding plan criterion with a unique ID such as C1:. In each CODE
diff_intent include Candidate: followed by the full reviewed hash on its own
line, then the procedure, supporting artifacts and one observed sentence per ID.
Outcome PASS requires a committed review and exactly one matching Candidate line.
Commit and evaluate the reviewed revision before seeking credit for working-tree changes.
For previously agreed numbered criteria use the README's numbered-item handoff.
Undeclared standalone C or AC IDs leave coverage unverified even in mixed Markdown.
A Markdown table row (first non-blank character `|`) cites criteria and never declares one.
On UNVERIFIED collect the specific missing observation before reassessment.

The pre-outcome proposal replay binds the five source files listed in
tests/test_proposal_disposition_acceptance.py. Inspect their diff before refreshing
the combined before/after digest on any edit. This only pins the reviewed change
for replay of historical evidence. Test the current routes separately.
Preserve the original lineage, contract and evidence. Keep future runs pending.

For a CODE final, reconcile explicit acceptance IDs against the captured plan
and ground PASS observations in the current diff_intent. Unmatched coverage or
observations leave acceptance unverified. Keep the original reviewer assessment
in the audit and preserve independent structural settlement.

Reject duplicate frozen declarations before the first provider call. A cold
final on a structurally clear, plan-bound commit may reassess changed
`diff_intent` alone when the durable code scope still matches. Bind the new
acceptance to the full packet. Never reuse a verdict on revised evidence. A
CODE criterion FAIL blocks overall clearance even with no structural debt.
Preserve all three lanes when limiting census workers and budget every wave.
Share only verified inert regular bytes, never working files or launch roots.

Keep broad correctness review in PLAN and CODE at every round. Require a material
consequence under the operator's stakes for blockers. PLAN challenges independent
evals before design. CODE accepts demonstrated equivalent means within binding
constraints. Report criterion evidence in the cold final separately from structural
authority. Pending external observations belong to the project. Preserve advisory
accounting, manifest-only consolidation, claim verification and the tiered schedule.

## Model defaults

Verified PLAN binding defaults to fresh Terra or Sonnet workers at medium
effort, with no browsing and one correction on the selected reviewer.
Preserve independent cold attestation and the complete call budget.

The default Codex model is `gpt-6.3-astra` at high effort. The fixed arbitration
attester uses that model at low effort.
PLAN and arbitration default to fresh Terra/Sonnet for binding only.
Tiered correction uses `gpt-6.2-sol`. Use CLI 0.177.1 or later for Astra 6.3.
Structural `review_models` overrides are per phase. Bounded post-final deltas use the
correction route and still require a whole-artifact cold final.
Preserve the general evidence-profile CLI minimum. Explicitly disable web search
on ordinary fresh and resumed calls when web_search is false.

The default Claude model is `ClaudeEngine.default_model` (`claude-fable-5-2`).
Current tool descriptions and documentation follow that default. Keep historical
provider evidence and frozen benchmark model pins bound to their original models.

These instructions govern work in paranoia-local. User instructions take precedence but do
not silently expand scope.

## Freeze proportionate stakes

Before any convergence loop, state one concrete, stable operating model: deployment,
operators, trusted actors, untrusted inputs, active adversary capabilities, concurrency,
network boundary, expected files/claims/rounds/latency, consequences of false clear versus
false block, and explicit exclusions. Avoid vague labels such as “production”, “malicious
repository”, or “high stakes”. Distinguish untrusted static bytes from repository-selected
code execution, a hostile local process racing paths, a compromised OS, and hostile web
content. A material stakes change requires user direction and retriage; never strengthen
stakes merely to keep a review loop generating work.

Default local-tool calibration unless the task says otherwise: trusted single user and OS;
plan/repository/fetched content untrusted as data; no hostile local race; ordinary edits must
block/retry; tens to low hundreds of claims; evidence useful within minutes; false
`NOT-BLOCKED`, authority errors, and wrong evidence binding high impact; recoverable blocking
acceptable. Formal proof, multi-tenancy, hostile same-user races, and deliberately corrupted
state recovery are not implied.

## Review the right artifact

Do a plan review to validate the design, then implement it. Once implementation begins,
paranoia convergence reviews the **code branch/diff**, not the old plan, unless the user
explicitly asks to reopen plan design. Never spend repeated rounds polishing a plan while
reporting implementation progress. Label every run in commentary as PLAN or CODE.
After implementation begins, do not invoke `critique_plan` again merely as acceptance for
plan-role mechanics unless the user explicitly authorizes that return. Use deterministic
production-handler lifecycle coverage and keep convergence on the code artifact.

Before review, update public documentation and these agent instructions. Before opening a PR,
run the primary capability end to end; fake-backed tests alone do not establish usability.

## Classes are architectural hypotheses

An open class is not a patch instruction. Triage all open/reopened classes together: concrete
reachable failure, required actor capabilities, user/public invariant, shared root cause,
proportionate disposition, and smallest coherent remedy. Stop patching and hold an architecture
checkpoint when a class recurs, a late round opens an architectural class, two fix cycles do
not reduce blockers, a fix adds a subsystem/trust boundary/persistence protocol, or the change
budget is materially exceeded. Choose refactor, narrower contract, staged rollout, or no-go.

At a checkpoint, do not “fix every class” line by line. Re-read the request, group patterns,
measure current diff/runtime, and simplify. A clean review means no in-scope blocking class
under frozen stakes—not defense against every imaginable environment.

## Optimize for a workable product

Priority order:

1. accurate domain behavior and verdicts;
2. reliable ordinary operation and recoverable failures;
3. useful latency and bounded resources;
4. maintainable, small architecture;
5. security against actors explicitly in scope;
6. excluded hardening.

Never improve speed by dropping a load-bearing claim, accepting weak authority, reusing a stale
verdict, weakening evidence-to-claim entailment, or falsely clearing debt. Do not add CAS,
journals, custom transports, all-pair protocols, or hostile-race defenses when existing atomic
state and reviewer-native capabilities meet the supported model.
Treat operational timeouts as generous circuit breakers, not review-quality budgets. Do not
shorten a normal thorough review to control cost; use bounded model-call counts, batches, packet
sizes, and convergence phases to stop pathological work while allowing valid calls to finish.

In plan review, judge whether an in-card implementation obligation is completely bound by named
scope, executable acceptance evidence, and fail-closed behavior; never require the plan itself
to produce future runtime artifacts. New plan classes must state plan-reviewable invariants. Replace
an inherited class whose invariant demands implementation execution with a phase-correct invariant
instead of recurring on the absent artifact or pretending implementation has passed. A routed
out-of-card blocking obligation needs a named durable residual, owner, and acceptance boundary.
Ownership never substitutes for in-card scope, and advisory, OUT-OF-SCOPE, stakes-excluded, and
declared non-goal work is not promoted to blocking debt. Branch review remains the broad cold proof
of the resulting code and tests.

## Correction checkpoints

Before editing, compare every new demand with the original request even
when counts fall. Dispute extra deliverables without material consequences.
For open blocking findings after every two tracked PLAN settlements or
four plan-bound CODE settlements, follow the [triage protocol](docs/workflows.md#correction-checkpoints).
Use the CHECKPOINT DUE template before editing after a blocked settlement.
Account for each original failure and its material effect or dispute. Retry
the same pending label with any proposal disposition. A pause never clears
debt. Keep this separate from class persistence, whose durable controls
include `reset_round`, `reopen_count` and `last_session_ref`.

## Delivery discipline

For verified plans, measure preparation through snapshot and preflight. Preserve
the complete evidence budget and keep the client timeout above the whole-call cap.

PLAN binding budget recovery shares the existing discovery correction, capture
ceiling and non-model reserve. Keep unchanged captures and claim scope intact.

Keep network capture on vetted socket addresses with hostname-based TLS checks.
Reject nonliteral lineage keys at the shared state path boundary.

For releases, match the package metadata and `paranoia_local.__version__`
to the tag. Verify the built distributions outside the source checkout.
For open arbitration preserve [generation limits and receipts](docs/maintainers/arbitration.md#generation-and-receipts).

Use `apply_patch` for edits and preserve unrelated user changes. Add focused tests for root
invariants and the real model-facing schema. Model JSON examples must contain concrete valid
literals—never `"fact|decision"` or similar pseudo-enums—and correction prompts must name the
actual validation error. Record production diff size, largest modules, model-call count, and
real elapsed time.

After implementation and docs pass locally, run Codex paranoia against the code with the frozen
stakes. Accepted findings trigger one coherent change followed by a focused rerun; recurring
classes trigger an architecture checkpoint, not endless patching. Do not open/merge a PR while
real acceptance, tests, implementation convergence, or documented stakes remain unresolved.

See [Contributing](CONTRIBUTING.md) for setup and verification commands.
