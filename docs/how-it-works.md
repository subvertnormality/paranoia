# How Paranoia Local works

This guide explains the behavior behind the public tools. Start with the
[README](../README.md) for installation or the [tool reference](tool-reference.md)
for exact inputs.

[Lifecycle](#the-tracked-lifecycle) · [Classes](#findings-classes-and-closure) ·
[Plan contracts](#plan-contracts-in-branch-review) · [Claims](#external-claim-verification) ·
[Arbitration](#arbitration) · [Safety](#safety-model) · [State](#audit-logs-and-durable-state)

## Cross-agent review

Paranoia Local is a local MCP server. The calling coding agent sends a review
request; Paranoia starts the other vendor's signed-in CLI as a read-only reviewer
and returns the result through MCP.

The reviewer is intentionally cold. It receives the artifact, repository
evidence, request context, and durable state required for its role. It does not
inherit the calling conversation's rationale or its normal user tool configuration.

## Stakes define the boundary

`stakes` should describe the deployment, operators, trusted actors, untrusted
inputs, active adversary capabilities, concurrency, network boundary, scale,
useful latency, consequences of false clear versus false block, and exclusions.

The reviewer drops or labels concerns that require conditions outside this
boundary. If `stakes` is omitted, Paranoia assumes a modest internal tool with
trusted operators and no hostile local process. Pass `stakes: "unstated"` when
that default is deliberate.

## The tracked lifecycle

Tracked review is the default for `critique_branch` and `critique_plan`.

1. **Census:** three independent cold lanes inspect the complete artifact. A
   separate call consolidates their validated findings into durable debt.
2. **Correction:** later rounds target open debt, claimed fixes, and their
   transitive effects.
3. **Final:** after debt closes, one fresh whole-artifact regression must pass.

For plan review only, a correction that starts with one or two blocking units is
a closure candidate. Its existing single reviewer call also receives the full
nine-item checklist and must search the complete plan for sibling occurrences,
cross-reference contradictions, and repair-created regressions before closing
debt. A blocking unit is an active blocking class, plus an unbound blocking debt
that has no such class. This broader search is intended to reduce repeated
correction/final cycles; it does not guarantee a fixed round count and cannot
clear the lineage. The independent cold final remains mandatory. Branch
correction is unchanged and remains targeted.

Use a higher `round` after settlement. Keep the snapshot unchanged only when the
final is the sole remaining step. A pending final describes structural work.
For verified plans check claim closure and actionable packets first. Correct
refuted assertions, resolve evidence gaps and preserve wording when only
processing failed. A rejected request that never advanced durable state can
reuse the pending label. After an ambiguous failure check the durable state.

### Why a review pauses

Repeated correction can pull attention away from the original failure.
For a branch with a frozen plan, the server checks the persisted findings
before the next review at every positive multiple of four settled rounds.
If any blocking finding remains, [triage it](workflows.md#correction-checkpoints).
This records the coordinator's assessment independently of the reviewer's
decision. It consumes neither the pending label nor the proposal receipt.
The separate class-level `CORRECTION-GATE` still applies.

### Phase routing and independent acceptance

Tracked review selects the structural model from the durable phase
chosen by `review_transitions.incoming` under the lineage latch, never from round labels
or caller prose. With the default `tiered` policy, census lanes, consolidation and the
cold final use the engine's strongest model at high effort for Astra or medium for Fable. Correction uses
`gpt-6.2-sol` / `claude-opus-5-6` at high effort. `strongest` keeps every structural phase
on the strongest model. Effort resolves per model family: an `effort_by_model` entry,
then the global `effort`, then the release family default. Validation retries keep their role's model, effort and session.
Claim discovery and attestation keep the call-level model. Passage selection
uses the separate binding policy, which defaults to Terra or Sonnet.
Model IDs pass verbatim; an unsupported model fails the round visibly and is never
substituted. Use Codex CLI 0.177.1 or later for Astra 6.3. The Sol 6.2 correction
route was qualified with CLI 0.169.0. If Astra is available
but Sol is not, `review_model_policy: "strongest"` keeps correction on Astra.
If Astra is unavailable, upgrade or explicitly select a supported review model;
that is a custom override without qualified acceptance. The fixed arbitration
attester requires Astra 6.3 regardless of decider-model overrides.

A clean census advances to a cold final owned by its engine instead of clearing.
A final that settles clear writes a closed `acceptance` record (release, engine, model,
effort, policy, override flag, snapshot). `CONVERGENCE: NOT-BLOCKED` requires that
record on the exact current snapshot; `clear` state without it (lineages settled before this routing, the
zero-call legacy claim-only migration) renders `FINAL-REGRESSION: required` and the next
round runs one strongest cold final. A custom model/effort override may clear but is
labelled `custom-override`; a later run without the override re-verifies with its own
final. Leaving `clear` drops the record. The final receives `closed_class_history`
(closed classes' invariants and closing debt) as context only; closed classes still owe
their ordinary outcome, and a violation reopens through the existing evidenced path.

The `REVIEW-ROUTING` trailer names the routing release `tiered-review-beta-1`, and clear
results carry a `BETA-ACCEPTANCE` field; both are stable wire names from the original
release, not an opt-in. The design record is [`beta-tiered-review-plan.md`](beta-tiered-review-plan.md).

### Patch supplement (default-on)

Omitting `propose_patch` requests one supplemental candidate after a blocked census
(resuming the successful census lane author) or a blocked cold final (resuming that
final's own session, never an older census session), using the source review's model and
effort. Correction rounds, cached-census reuse, dirty, one-shot and closure-disabled
reviews render an inert UNAVAILABLE reason and make no call; false makes zero calls;
explicit true keeps its preflight rejection of unsupported modes. The author is
resumed once to produce closed structured edits and once more only for local
validation repair. This happens after the normal review is durably settled. The
proposal route is read-only and web-disabled; Paranoia never applies the patch,
runs repository code, or runs tests.

Branch validation retains the complete Git tree (including directories),
reserves trusted blob sizes before any source read, and shares one 2 MiB source
allowance and cache across the initial reply and retry. Creation cannot replace
an existing directory. Exact preimages must occur once, counting overlapping
occurrences. Individually valid replacement groups that cancel back to the
original bytes are rejected through the same validation retry; valid adjacent
edits remain supported. A clean caller checkout is required before dispatch, and the
caller ref plus application preimages are checked again before return.
Both cleanliness checks compare the reviewed HEAD, index, untracked inventory,
filesystem kinds/modes, and raw content identities without invoking repository
clean/process filters. Clean expanded Git LFS files gain the bounded exception
in [issue #139's contract](lfs-proposal-cleanliness-139-plan.md): streamed bytes
must match the pinned pointer's size and SHA-256, with the cached LFS attribute.
This never changes exact committed patch sources or edited-file preimages.
Every tracked leaf is reached only through real checkout
directories; a symlinked or non-directory ancestor refuses admission or makes
the returned proposal stale. Proposed creates are checked as one prospective inventory:
case-folded file/file, file/directory, and ancestor-component collisions reject
through the existing validation retry.
Existing tracked names remain in that collision inventory even when they are
non-ASCII; proposed paths themselves retain the portable ASCII restriction.
An absent or empty uninitialized tracked submodule is clean, including when its
checkout parent is absent, while initialized submodules are checked recursively.
Ignored checkout entries do not dirty admission, but
an ignored destination or non-directory ancestor makes a returned create patch
STALE.

Plan review captures bytes once. Normal review, claim, digest, and structural
identity continue to use the historical universal-newline text view; proposal
eligibility and patch validation use the exact captured bytes and require
strict UTF-8 LF-only text. plan-artifact.md is a virtual display label.
Source capture, binding, or attestation failures are retried as evidence work,
not offered as factual rewrite targets.

Every provider-authored public field is emitted as an inert JSON value. A local
proposal exception or missing supplemental audit yields PATCH-PROPOSAL:
UNAVAILABLE while preserving the settled review and its exact existing
trailer. Completed proposal attempts and rejected replies remain bounded in
the supplemental failure audit even when retry prompt or schema preparation
fails before another dispatch. Known proposal-only author or continuation
handles cannot authorize rebut, even when the caller supplies an engine;
runner fallback provenance covers both the requested author handle and any returned
proposal handle. Only an independent completed critique or query can establish
that authority. When claim verification is active, omission or
localized-validation claim debt with no current semantic target reports
proposal UNAVAILABLE, not a clean NOT-NEEDED result. When verification is
explicitly disabled, retained inactive claim history does not create proposal
targets or change a structurally clean NOT-NEEDED result.

### Proposal disposition

Proposal disposition is bounded caller accounting in the existing atomic lineage
state. After a successful supplemental audit, a receipt pins its basename, round,
snapshot, patch digest and addressed targets. Only the next successfully settled
round consumes its pending status; failed rounds retain it. The caller SHOULD use
the proposed diff after inspecting and validating it, explaining each departed
target. The server validates and renders this declaration before provider admission,
then copies the same object to the audit and `PROPOSAL-DISPOSITION` trailer. It is
never reviewer evidence and cannot clear debt. Omission reports `none-recorded`;
historical receipts are inert. A receipt-save failure preserves the settled review,
reports supplemental `UNAVAILABLE`, and retains the existing pending latch so an
ambiguous write cannot be silently reused.

## Findings, classes, and closure

A finding is one observed defect. A class is its reusable violated invariant.
Every governing finding is classified as a one-off, the first instance of a new
class, or an instance of an active class.

Blocking findings and classes gate convergence. `MINOR` and `OUT-OF-SCOPE`
entries remain durable but advisory.

### Branch classes

Mechanized branch classes have a pattern and literal path scope. Paranoia reruns
the predicate against later snapshots; zero matches closes it and a new match
reopens it. Invariants that cannot be represented safely carry a review procedure
and require an explicit reviewer decision.

Before a new or replacement predicate is stored, it must match a repository line
cited for that violation. Admission and closure sweeps share one bounded grep-time
budget and reuse exact results for the immutable reviewed snapshot; an exhausted
budget blocks an uncached candidate instead of admitting an unchecked class, while
an already computed exact result remains usable without more execution.
Retained public acceptance for this lifecycle is source-bound to both admission
validation and the class-closure executor that performs the durable successor sweep.

An exact match can be marked as a false positive with `exempt`. The exemption
binds class, path, line, and exact line text and expires when the text changes.
`unexempt` revokes it. Later reviewers see and may challenge exemptions.

### Plan classes

Plan classes are procedural because a regex over prose could disappear while the
design defect remains. Later reviewers receive the invariant and procedure, and
blocking plan classes require explicit evidenced closure.

Plan review judges whether an in-scope future obligation is bound to named scope,
executable acceptance evidence, and fail-closed behavior. It does not require
runtime artifacts that can exist only after implementation. Code review owns the
implemented result.

### Persistence and rebuttal

A persistence notice can offer [bound rebut](tool-reference.md#rebut) during
correction before a gate applies. When a blocking class persists across enough round-label span or repeatedly
reopens, Paranoia stops accepting another ordinary correction. The class must
close, be replaced with a more accurate invariant, or receive a class-bound
`rebut` using the reported current session and exact debt ID. `HOLD` is
audit-only. A validated `CONCEDE` withdraws only that debt and closes the class
only when no sibling blocker remains. It does not grant clearance; the normal
cold-final lifecycle still decides convergence. Its citations use the staged
anchor grammar and must resolve against the repository or retained plan line bound
before settlement.
The concession is retained separately from the original finding. Each later staged
role sees the latest concession for every non-superseded class and must explicitly
challenge it with new resolved evidence before recreating the same blocker. Unrelated
snapshot or stakes changes preserve that adjudication; relevant changed evidence can
still reopen the class.

## Plan contracts in branch review

`critique_branch` can receive `plan_text` or an absolute `plan_path` as an
implementation contract. On the first plan-bearing round, Paranoia reads it once,
computes its full SHA-256, stores a versioned authority record, and binds that
captured contract to the Git snapshot, every staged role, class state, and audit.

Reviewers check plan obligations for implementation or traceable deferral, named
acceptance criteria through their named production entry points, and new public
or persisted contracts for correspondence with the plan. The contract remains
declarative data and cannot instruct the reviewer.

Later rounds reuse the exact stored text. Adding, removing, or changing the
contract requires a new lineage. One-shot review rejects plan contracts because
it cannot provide the same binding.

## External claim verification

`critique_plan` verifies eligible external premises by default before structural
review.

### Eligible claims

The register contains only atomic, load-bearing propositions in three categories:

- `fact`: external state, event, quantity, identity, or history;
- `design_principle`: a requirement or recommendation from the governing
  external standard, regulator, protocol, platform, or vendor; and
- `behavior`: behavior promised by an external dependency, API, platform,
  protocol, service, or runtime.

Repository state, implementation conformance, internal history, and
project-authored choices stay in structural review and tests.

### Evidence boundary

Verification has four stages:

1. The reviewer uses built-in search only to inventory claims and discover URLs.
2. Paranoia downloads public HTTP(S) sources and extracts HTML text with Trafilatura
   or PDF text with pypdf under the [contained capture policy](tool-reference.md#captured-filing-evidence).
3. Terra or Sonnet binds exact captured passages without browsing. Select
   `binding_policy: session` to resume the discovery session instead.
4. A separate cold, tool-free attester judges authority and entailment.

Provider summaries, snippets, and provider-fetched bodies are never evidence.
Claude `WebFetch` is not used. Known UGC can provide leads but cannot govern
closure. A repository's own web URL remains self-context, not evidence for its
plan. Redirect destinations determine source eligibility and identity.

HTTP 403 receives at most one same-URL retry with a fresh redirect counter and the
original deadline. Paranoia checks the destination and selects headers again
on every redirect. It does not add cookies, browser automation, mirrors or
access-control bypasses.

### Outcomes and later rounds

A claim is `supported` only when authoritative captured text entails its exact
wording; otherwise it is `refuted` or `unverified`. Both latter states block
combined plan convergence without rewriting independently settled structural
state.

Actionable packets include plan wording, atomic proposition, canonical URL,
location, publisher/authority, exact passage, and a replacement only when the
replacement is itself entailed. Refutation does not prove substitute wording.

Round 1 performs exhaustive inventory. Exact unchanged supported claims keep
their packets without new search. Edited, new, refuted, and unverified claims
re-enter full verification. Claim identity includes the assertion-bearing block,
heading ancestry, and list ancestry.

The executable budget authority is the evidence policy in `handlers.py`, including
`_plan_evidence_batch_limit` and `_plan_capture_reserve`. The current worked limits
are 200 candidate sources, five batches per role through 25 claims, scaling to ten
at 46 claims, and 42 possible model calls including reserved corrections.
These are pathology circuit breakers. Oversized or unavailable sources fail for
the affected claim rather than being silently truncated.

Local evidence failures retain their server-owned phase, kind and exact bounded
reason, separately from provider output and the actual attempt ledger. Rerun
`critique_plan` on the same lineage at a higher round after addressing the cause.
A `limit` failure shows the count and allowance: reduce redundant candidate sources
or split independently reviewable plans with explicit cross-plan obligations;
identical retries cannot repair that ceiling. Unresolved, refuted and changed
packets re-enter discovery, capture, binding and attestation. Unchanged independently
supported packets may freeze; their failed siblings are not retried unless the
assertion re-enters verification. There is no standalone phase-retry API. Preserve
assertions and authoritative-evidence requirements when recovering.

See [`claim_verification.md`](claim_verification.md) for protocol-level detail.

## Arbitration

`arbitrate` pins one Git snapshot and gives both deciders separate inert views of
the same regular-file bytes and bounded history. It does not run repository Git
filters, hooks, text conversion, configured transports, executables, or symlink
traversal. Ref movement during setup fails before model spend; later movement is
reported but cannot alter the pinned evidence.

In open mode, before cleaning, each vendor proposes two self-contained options from a shared
brief in a fresh text-only call. Neither receives the candidate list. Exact
matching statements share one ID. With research enabled, Terra and Sonnet
select passages by default. Both voters receive the same combined evidence.
The same models vote in fresh sessions so
they have no author session history. Set `closed_options: true` for a fixed
ballot of two to four caller options and no generation calls.

With `clean: true`, Claude Opus removes advocacy and presentation asymmetry, and
Codex attests that substantive meaning was preserved. The cleaner cannot change
`context` or effective `stakes`. Context stays verbatim. Paranoia trims stakes
and expands `unstated` to the default. Disabling cleaning skips advocacy
attestation. Voting workspaces are prepared after any generation, cleaning
and research calls. Check the audit for spend if setup fails. Deciders
see opposite option order under opaque labels and are unaware of each other.
With cleaning enabled, if caller context or effective stakes advocates for an option, the run
fails with `CLEANING: caller-framing-rejected` and names the exact actionable
passage. For cleaner-owned decision, option, and hint fields, an original-
neutrality failure instead disables original fallback: a terminal fidelity,
cleaned-neutrality, or candidate-shape rejection remains `cleaner-rejected` and
retains the original field/passage separately as fallback-ineligibility evidence.
Malformed or oversized attester output remains `attestation-rejected`. Semantic
neutrality is model-attested, so Paranoia does not claim a zero-provider local
lint can establish it reliably.

Research is on by default. Both vendors discover URLs; Paranoia downloads,
extracts, deduplicates, and binds the sources, then sends identical captured
evidence to both deciders with live web disabled. A decisive vote must cite a
repository line in the snapshot or a captured source that passes authority,
entailment, and decision-relevance checks.

Python compares the votes. One fact-only reconciliation can run on divergence
when both sides gain complete regions within the shared prompt budget. It
carries server-read bytes and citations, never the
sibling model's prose. Excluded regions cannot justify a changed vote. Schema errors may precede any report. Results are `CONVERGED`, `BLOCKED`, `REFRAME_REQUIRED`,
`UNRESOLVED`, or `FAILED`.

The whole call has a 10,200-second circuit breaker. Generation, cleaning and attestation calls use
420-second phase limits, decision calls 1,800 seconds, and the research group
4,440 seconds. Each research vendor gets up to 900 seconds for discovery
and 600–1,200 seconds for binding, scaled to the rendered packet. A validation
retry has the same limit as its original call. See [`arbitration_plan.md`](arbitration_plan.md) for residual risks.

## Safety model

- Reviewer subprocesses are read-only; the calling coding agent owns edits and tests.
- Codex starts without user-configured MCP servers or tools. Claude starts
  without user/repository settings that could expand its allowlist.
- Packet reviews use a temporary worktree, including a snapshot of local edits
  for dirty reviews. Legacy dirty review reads the live tree. Verified plans and arbitration use inert materializations.
- A hard crash can leave temporary worktree registration or unreferenced Git
  objects until `git worktree prune` or `git gc`; the working tree and index are
  not changed.
- Paranoia uses authenticated CLIs. Prompts and repository evidence can
  reach the providers. Local run diagnostics can contain sensitive data.
- Ordinary reviewers have web access by default, including Claude's `WebFetch`.
  Set `web_search: false` per request to disable browsing. This still sends
  evidence to the reviewer provider.
- Separately, the server captures public HTTP(S) evidence for enabled plan
  claim verification and arbitration research. Capture connects directly to
  vetted public addresses at each hop and ignores environment proxy settings.
  HTTPS still validates the original host. For structural-only plans
  disable `claim_verification`. For repository-only arbitration disable
  `research`. Disable `web_search` as well to turn off reviewer browsing.

## Audit logs and durable state

Logging is best effort. Look under `~/.paranoia/logs/` by default. Records
can include inputs, engine/model identity, round, sessions, timings, attempt ledgers,
bounded provider channels, review text, and the returned trailer.

Tracked state lives under `~/.paranoia/lineages/` and atomically stores findings,
classes, phase, claim packets, contract authority, and persistence controls. Set
`PARANOIA_STATE_ROOT` to relocate it. `--log-dir` never moves lineage state.

If state is unreadable, unwritable, or ambiguous, Paranoia reports
`STATE-UNAVAILABLE` and does not present unconfirmed in-memory counts as durable.
Audit logs are diagnostic, not a recovery protocol.

## Usage and failure behavior

- A tracked census normally uses three concurrent calls plus consolidation.
- Correction and final use one main call; each staged role can receive one
  bounded same-session validation correction.
- Keyed correction schemas include one required slot per active class because
  provider structured output requires every declared property to be required.
  Slots outside the correction's semantic outcome set are nullable and are
  projected away before canonical validation and settlement.
- A late plan correction may broaden the search within that same main call; it
  does not add a role or another provider call.
- Verified plan round 1 adds discovery, binding, and cold attestation.
- `query` is the lower-cost focused operation.
- `arbitrate` is the only tool that spends from both subscriptions in one call.

Malformed output, unsupported structured output, provider errors, timeouts,
missing executables, capture failures, and ambiguous persistence block visibly.
None becomes an empty successful review. Validation-invalid responses receive at
most one role-specific correction; execution failures remain distinct.

The primary staged-failure headline preserves that taxonomy: provider and local
engine outcomes render as `engine failed (<kind>)`, schema or semantic rejection
as `staged rejected (validation)`, and reserve exhaustion as
`staged blocked (deadline)`. These labels also appear in `CLASS-REGISTER`, so a
transient provider failure cannot be mistaken for repeated structural rejection.

If a validation-invalid payload is repaired in-session, the successful `CLASS-REGISTER` line still
reports the rejected payload count, states that none of its operations applied, and includes the
bounded first validation issue. The review's `Gaps` section carries bounded validation diagnostics,
so an accepted empty retry cannot erase evidence that an earlier nonempty payload was discarded.

Persistent correction control stores `reset_round`, `reopen_count`, and
`last_session_ref`. A load-bearing `CORRECTION-GATE` is projected from
`correction_gates` into the exact `rendered_trailer`; a fully validated
architecture checkpoint atomically replaces current session authority without a
formatting retry. Invalid output retains its one validation repair attempt.

After any public error warning the staged failure body begins `# STAGED REVIEW FAILED` and states
whether failure occurred before settlement or after unconfirmed persistence. It
never renders a clean-review scaffold.


## Architecture and performance behavior

Phase decisions are pure functions in `review_transitions.py`; canonical class
validation and the existing atomic lineage save still own settlement. A newly
validated correction that closes finding debt but leaves blocking classes schedules
one cold final, owned by that correction's engine. That final checks every active
class and the whole artifact. Existing owned finals retain their owner; old
ownerless class-only state remains on the conservative census route.

A fully valid correction that leaves a persistently gated class blocking returns
an **ARCHITECTURE CHECKPOINT**. No proposed class/debt operations or round/correction
counters apply, and persistence alone does not consume a formatting retry.
Malformed output still receives one repair attempt. The current validated session
and reviewed snapshot/plan bounds must save atomically before bound rebut is
available; absent sessions or ambiguous saves cannot provide authority. Existing
failure debt remains blocking. Repair the architecture coherently or use an
evidence-bearing bound HOLD/CONCEDE; a checkpoint never grants clearance.

Public dispatch attempts to write a linked `run` audit alongside existing tool audits for
all five review modes. `total_elapsed_ms` measures local dispatch wall time, not
the sum of overlapping attempts. Attempts record prompt/schema digests, engine
settings, the actual timeout supplied, session, return code, local elapsed time
and separate provider duration. Source fingerprints observe on-disk package bytes
at import and finish; they are diagnostics, not proof of loaded Python code or a
replacement for authoritative snapshot/contract bindings. Audit failure cannot
discard a review.

Both runner modes use strict UTF-8 and a common process-group lifecycle. Timeout
cleanup is bounded by two additional seconds on POSIX and four on Windows,
including the Windows tree-termination command. Ordinary descendants retaining
pipes cannot extend review execution indefinitely; hostile daemon escape is
outside the supported model. Normal role timeout budgets are unchanged.

Large branch plan contracts include an ATX heading index derived from the captured
LF line collection, outside fenced examples. The complete contract, digest,
line coordinates and authority fence are preserved. Reviewers inspect source and
test code through read-only capabilities; they do not execute repository tests.

Reproduce the deterministic call comparison with
`python scripts/benchmark_review_transitions.py --baseline /path/to/baseline --output /tmp/comparison.json`.
Its fixed lifecycle fixtures prove avoided calls and preserved outcomes, not
real-provider latency or general review precision/recall. Repeated paired live
quality trials remain tracked in GitHub issue #49.

The typed census execution boundary and the withheld empty-census experiment are documented in [census execution](census-execution.md).
