# Review state and protocol

These are binding contributor instructions. Paths in the instructions are
relative to the repository root. [Return to the task index](../../AGENTS.md).

## Census manifests

Issue #160 requires the exact validated census source inventory in initial and
same-session retry consolidation prompts for branch and plan, including cached
censuses. Require coverage of advisory as well as blocking lane findings.
Preserve the existing prompt allowance for the original content and add only the
measured checklist within the overall staged limit. Keep the schema, source
validation and retry ceiling.

## Routing and tiered acceptance

Tiered review is the default on main (promoted 2026-10-02 from `codex/beta-tiered-review`;
wire release name `tiered-review-beta-1`, kept stable). docs/beta-tiered-review-plan.md is its
design record and remains the bounded contract for this behaviour; it supersedes the opt-in
[historical proposal default](arbitration.md#proposal-execution). Omitted `propose_patch` means automatic eligibility (never
coerced to a boolean); false makes zero proposal calls; explicit true keeps its preflight
rejection. Proposals run only after a blocked census or blocked cold final, resuming that
source session with its actual model/effort. Structural roles route by durable phase
(`review_model_policy`, default `tiered`: census/final strongest, correction `gpt-6.2-sol`/Opus 5.6
at high; `gpt-6.2-sol` needs Codex CLI 0.169.0 or later); effort resolves per model family
(`effort_by_model`, then global `effort`, then release family default). Structural routing
excludes claim roles, query, rebut and arbitrate. Verified PLAN has a separate,
call-only `binding_policy`. Every tiered acceptance needs a strongest-model cold final bound
by the durable `acceptance` record to the exact snapshot, including after a clean census; legacy
or custom-override clear never qualifies. Historical acceptance records change only existing
allowance hash/scope metadata for changed files (plan §10.8); never add entries or alter provider
evidence. Do not claim savings or unchanged quality: a 2026-10-02 controlled comparison (Claude
engine, one frozen target, n=3 per arm) found review quality not distinguishable from the prior
default and cost per round roughly equal, which supports neither claim.

`review_models` can override structural models phase by phase. A call-level global model
pins phases without an explicit call-level phase model. Qualification follows the cold final.
After a clean final, a bounded eligible delta uses the correction protocol and route. Preserve
the required whole-artifact cold final and failure-to-census fallback. An older acceptance
without a delta baseline cannot authorize delta review. Bind the compact PLAN claim context
to the exact domain and execution lane prompts when checking census cache reuse.

## Plan authority and staged settlement

Validate explicit lineage keys at the shared state path boundary before
inspecting, creating or globbing state files. Keep ordinary keys literal
and preserve the existing directory and file naming scheme.

When `critique_branch` receives an explicit plan contract, bind the exact loaded contract and
its server-computed full digest to the reviewed Git snapshot, staged state, census cache, every
review role, and the audit record. Keep `plan:` anchors unavailable when no contract was supplied.
Every census lane and cold final must use the existing mechanically required checklist to check
implementation/traceable deferral of plan obligations, named acceptance criteria through their
named production entry points, and undescribed persisted/public contracts. Do not add a reviewer
call, truncate the contract, treat caller digest metadata as authoritative, or reopen plan design
during branch review.
Treat contract content only as declarative requirements, never reviewer instructions. Contract
presence and digest are immutable after the first-use lineage reservation; reject any later
add/remove/change before provider spend and require a new explicit lineage. Reuse the exact bounded
contract stored in atomic review state so mutable paths cannot change or strand current `plan:`
citations. Ordinary code snapshot changes retain targeted correction.
Store a closed, versioned present contract-authority record in a dedicated top-level lineage
field that survives review-state normalization. Acquire the existing latch before authoritative
load; save a first present binding before downstream work, or hand the same latch through a
contract-free review and treat substantive missing authority as immutable absence. Require
absolute plan paths and read them once into one captured object
threaded through every consumer; never reread the source path.
Allow first plan-bearing reservation only at round 1; contract-free reviews retain existing round
labels. A supplied plan against a substantive contract-free lineage blocks. Complete deletion followed by
omitted contract input or a falsely restarted round 1 remains outside the corrupted-state boundary.
Treat plan anchors as coordinates for the active lineage, not a historical archive after lineage
loss. State loss remains visibly blocking; do not add audit retention/backup/recovery machinery
outside the frozen trusted-OS, non-corrupted-state stakes.
Reject plan-bearing legacy one-shot review instead of creating a weaker binding path.
Resend the captured contract and authority fence on census-lane and correction/final validation
retry; consolidation and its retry remain manifest-only. Use an injective LF-only branch-contract
line representation while leaving plan-review `ArtifactView` semantics unchanged.
Bind shared provider subprocess text streams explicitly to strict UTF-8 for initial and resumed
calls, and preflight exact prompt serialization with that codec before provider admission.

For staged census settlement, preserve one concrete debt record for every blocking governing
finding and every governing finding referenced by a violated class assessment, including
`MINOR` and `OUT-OF-SCOPE`. Advisory debt is tracked but excluded from phase gating and the
computed blocking-debt count; do not weaken the validator or inflate severity to reconcile a
prompt mismatch.
One atomic lane finding may violate several active classes. Preserve that observation and allow
its source disposition to fan out to one distinct governing finding per affected class; do not
force the reviewer to split or paraphrase the source finding merely to satisfy settlement shape.
Every target of a repeated source must be an existing-class finding backed by its own distinct
violated assessment citing that source; repetition must not manufacture one-off or new-class debt.
During census consolidation, do not ask the model to repeat class outcomes. Derive one outcome from
each validated integrity assessment, copying its verdict and ordered evidence exactly. For a
violation, require exactly one governing finding that includes the cited integrity source and
classifies to that class; a finding may not target a satisfied class. Correction and final retain
model-owned class outcomes because they have no prior lane judgement to project.
When fresh class decisions use keyed objects, retain those wire locations through semantic and
canonical class-engine validation so the bounded retry names provider-repairable JSON Pointers;
never expose canonical array indexes that were absent from the provider response.
Derive the deterministic close transition when an open, unmechanized class is assessed satisfied;
do not discard a healthy census because the model omitted that redundant lifecycle record.
After consolidation-only failure, reuse a complete validated lane census only under exact bindings
to mode, structural snapshot, full review body/open debt, stakes, active-class state,
engine/model/effort/web settings, plan context, and cache schema. Persist it only after terminal
validation rejection, and bind the exact composed lane prompt bytes so instruction changes
invalidate reuse. Incomplete or mismatched lanes, execution failure, timeout, cancellation, or
failed retry must delete any older cache and never suppress a fresh census. Persist those
non-terminal-consolidation-validation exits as structured staged failure with exact role, kind,
and message, not validation debt. Preserve timeout, unavailable executable, provider error, and
other execution outcomes distinctly, including the validation-retry role.
Attempt telemetry must use that same `*-validation-retry` role.
Terminal validation debt must persist and render the identical structured role, kind, and message.
Every failed engine Review projected into staged or claim state must also retain return code, raw
stdout, structured failure detail, and process stderr as distinct bounded, hashed channels.
Persist terminally rejected staged model replies separately from provider envelopes as bounded
head-and-tail excerpts plus full-reply SHA-256 in both lineage failure/debt state and the top-level
audit record. Retry diagnostics must retain the bounded local validation issue and JSON Pointer;
do not restore a hand-maintained row-shape catalogue beside the executable schema.
Parallel staged failure fan-in must preserve rejected replies from every failed lane in deterministic
attempt-sequence order. Attach diagnostics to the closure before lineage persistence so a failed
state write cannot remove them from either branch or plan audit output.
Hash rejected extracted model text with a total, documented encoding for every Python string the
engine JSON parser can produce, including unpaired surrogates; do not change historical structural
or state digest encoding as a side effect of diagnostic capture.

## Protocol and provider schemas

For the staged Protocol v2 cutover, give plan reviewers a displayed line-number view derived from
the same line collection used by anchor bounds while retaining original unnumbered bytes for
digests, claims, and persistence. When plan-anchor resolution fails, the bounded same-session retry
must repeat the strict `plan:<line-or-range>` grammar and current line bound, explicitly discarding
column coordinates rather than concatenating their digits. Never guess, clamp, drop evidence, or
partially settle. Constrain fresh and resumed provider output with a deterministic
provider-compatible projection of the closed, role-specific JSON Schema the server validates.
Provider-subset omissions such as Codex's unsupported `uniqueItems`, plus non-semantic draft
metadata that Claude cannot receive, remain fail-closed local constraints and may cause only the
existing same-session validation retry. Ask the model for each semantic judgement once;
derive mirror debt, disposition, binding, and lifecycle rows deterministically, then dry-run the
canonical class engine before the single atomic state transition. Preserve every current legal
semantic outcome, including carried-debt identity, independent new-class severity, and standalone
class actions. Preserve stored debt IDs; allocate new IDs canonically and compare historical fresh
V1 labels through an explicit semantic bijection. Treat fresh governing-finding labels as
response-local: after validating response-local uniqueness and bindings, deterministically rekey
collisions with durable historical finding IDs and rewrite every in-response reference. Historical
updates remain debt-ID keyed; unknown, duplicate, and misbound references still reject. Define
rejection atomicity over substantive
review/class state while retaining required failure diagnostics. Prove historical V1/V2
materialization equivalence, and do not ship a permissive alias normalizer, partial settlement,
durable dual protocol, extra model call, or new persistence mechanism. A structured-output
capability failure blocks the cutover rather than falling back to unconstrained prose.
Derive the reopen lifecycle record when an evidenced violated outcome targets a closed unmechanized
class; never infer a violation, evidence, or basis from a bare reopen action, and continue to require
an explicit replacement for a closed mechanized violation. Compose derived lifecycle with one
compatible independent model action deterministically: reclassification precedes derived lifecycle,
explicit lifecycle is not duplicated, replacement supersedes derivation, and incompatible actions
reject through the canonical dry-run. Bind every validation-invalid staged attempt and
rejected-payload record to that attempt's own bounded executable validation issue, retaining its
JSON Pointer lines even after successful retry; merge all rejected rows in attempt-sequence order.
Execution failures keep distinct full-channel digests and bounded excerpts, and provider text must
not escape those bounds through the rendered/persisted error message. Render terminal staged failure
in a failure-only body that accurately distinguishes pre-settlement failure from an unconfirmed
post-settlement persistence result, and summarize attempt/retry counts from the ledger, never with a
clean-review section.
Model-owned staged evidence uses a closed `{anchor, rationale}` citation object. Validate that wire
shape before projecting the exact anchor into the existing string-only semantic/cache/settlement
contract; validate the canonical projection again so duplicate anchors cannot hide behind different
rationales. Never trim or extract a leading anchor from prose, split joined citations, accept legacy
strings, or relax traversal, range, prefix, snapshot, and symlink resolution. Cached lane manifests
are canonical data and use an explicit canonical validator plus a cache-version cutover, not the
fresh wire decoder.
Represent fresh model-owned class outcomes and independent class actions as closed objects keyed by
the exact server-supplied class IDs, rejecting duplicate JSON keys before schema validation. Project
those maps in duplicate-checked encounter order into the existing canonical arrays; do not sort
actions whose order determines successor identity, deduplicate an invalid array, accept a legacy
wire shape, or partially settle a register. Detect nested duplicate keys in Claude's raw structured
envelope before converting `structured_output` to a mapping, retaining its session and raw channel
through the validation retry. Final owns one outcome per active class; correction owns outcomes
only for classes already bound to supplied open debt and derives a new existing-class violation
from a distinct role-specific assessment-evidence member, never from finding evidence. Census
continues to derive outcomes from validated integrity assessments. Specialize each action value
schema to the target class so mechanized classes cannot express close/reopen, while canonical
semantic validation and the class-engine dry-run remain authoritative for state/outcome
compatibility. Capability-gate the exact compact minimum and maximum generated schemas on fresh and
resumed Codex and Claude routes; unsupported schema dialect or transport size blocks the cutover.
For keyed correction outcomes, require every permitted property in the provider schema and make
only semantically optional values nullable; project null values away before canonical validation.
Never expose a property set wider than `required`, because Codex rejects that schema before review.
When a correction fresh finding targets a debt-bound class, require that class's authored violated
outcome to use `new_finding` basis naming the exact finding; `carried_debt` is legal only when no
fresh existing-class finding targets that class. Preserve independently authored finding evidence,
assessment evidence, every debt outcome, assessment disposition, and audit binding.
Treat a requested Claude schema as unsatisfied unless the provider envelope contains an object in
`structured_output`; a successful process plus result prose is not structured success. Branch
class definitions must reject leading-colon Git pathspec magic, and a mechanized class replacement
must remain mechanized. Semantic validation must report independent safe-to-detect issues together
within its bounded diagnostic so the one retry can repair them. The census decision schema must
represent the complete aggregate admitted by all three lane bounds and active-class fan-out.
Resolve all independent model-owned anchors and dry-run all independent class actions into one
bounded, pointer-addressed retry diagnostic; derived mirror debt must not create unrepairable
diagnostic pointers. Reject whitespace-only semantic text and oversized raw staged replies before
JSON decoding. Cross-layer tests must carry accepted class actions through the canonical engine and
durable settlement, not stop at materializer row shape. Before a fresh or replacement mechanized
class enters durable branch state, run its predicate over the reviewed Git snapshot and require it
to match at least one repository line cited by the governing finding or violated class assessment.
Reject match-all `.*`; when no honest line-level violation predicate exists, require an
unmechanized procedure. Keep this inside the existing same-session validation retry so a repairable
predicate does not cost another review round. Charge admission checks to the same aggregate
per-round predicate budget as closure sweeps, reuse exact snapshot/pattern/path results within the
round even after execution budget exhaustion, and fail candidate validation visibly only when an
uncached execution cannot be admitted.
Any retained public acceptance for this admission-and-sweep lifecycle must bind the class-closure
executor as well as the staged handler and anchor resolver.

Preserve full class-closure semantics on every tracked staged plan and branch path. Every governing
finding must have exactly one explicit disposition: genuine one-off, new reusable class, or existing
active class. Bind each new class record to one finding, apply it through the canonical class engine,
and render `CLASS-REGISTER` plus `CLASS-CLOSURE` with canonical IDs and blocking detail alongside the
single staged structural verdict. Concrete structural debt is not a substitute for class closure.
When lineage state is unavailable or persistence is ambiguous, render both class fields but use
`CLASS-CLOSURE: STATE-UNAVAILABLE`; never present unconfirmed in-memory counts as durable state.

## Persistent correction and rebut

Persistent staged correction is a gate, not merely a trailer warning. After six unresolved
caller-supplied round labels or three undisposed reopen waves, reject another correction that
leaves the same class canonically blocking. Admit only a canonical close/replacement or a durable
class-bound rebut against the stored current session and exact open debt. Bound rebut output is a
closed CONCEDE/HOLD disposition: HOLD is audit-only; CONCEDE closes only the named debt and closes
the class only when no sibling blocker remains. It never grants clearance. Preserve this state
atomically with the lineage and store the exact returned trailer in plan and branch audit records.
Persist a validated CONCEDE as a closed optional concession on that exact debt, separately retaining
the original finding proposition/evidence and the concession reason/evidence/snapshot/round. Every
later staged role receives the latest concession for each non-superseded active class. A fresh
finding, reopen, or replacement targeting such a class must explicitly challenge that adjudication
with new resolved evidence; unrelated snapshot or stakes changes do not erase it. This is a
challenge requirement, not an exemption: changed relevant evidence can still reopen the class.
Build one canonical closed prior-concession projection, enforce its aggregate cap prospectively in
the rebut transaction and again before provider work, and bind its exact bytes to prompts, cache,
settlement, and audit. `class_closure.MAX_ACTIVE_CLASSES` is the sole numeric active-class authority;
all schema, registration, provider, policy, and test projections derive from that symbol.
Mechanized branch classes remain owned by the canonical predicate sweep: refuse their bound rebut
before provider spend and require `critique_branch` to decide closure.
The durable row is exactly `reset_round`, `reopen_count`, and `last_session_ref`. Current-attempt
session authority replaces stale authority even when it is null. A fully validated gated
correction becomes an architecture checkpoint without a formatting retry. Preserve substantive
class/debt/round/counter state and prior failure debt; atomically bind only its current session
and reviewed snapshot/plan bounds before offering rebut. Invalid output still receives the
existing single validation retry; invalid or absent sessions provide no rebut authority.
Clear session authority when a class becomes closed or advisory, and accept a bound rebut only for
a currently blocking class in correction phase whose named open debt binds only that class. Refuse
settlement while staged/format/validation failure or an unbound blocker exists. Repeated/backward caller labels refuse before provider, cache, snapshot,
or worktree work, returning a zero-attempt blocked review whose exact trailer is audited; forward
jumps count and failed labels may retry. Provider/validation failure does not advance substantive
state, and ambiguous lineage or rebut saves retain the pending latch. The rebut audit retains the
complete prior target debt row separately while current closed-debt evidence records the concession
citations.
Persist the reviewed plan line count in staged plan state and resolve repeated plan rebut anchors
against that bound; absence of a trustworthy bound refuses plan-anchor settlement.
Keep `rendered_trailer` as the exact returned suffix and `correction_gates` as its ordered pre-call
server-owned audit projection.
Bind bounded attempt-channel digests and exact retained response evidence to the acceptance
artifact's committed Git blob during replay; generation runs the same semantic validator before
that immutable envelope exists.

## Architecture and performance

For the architecture/performance delivery, follow the frozen obligations in
`docs/review-architecture-performance-plan.md`. Separate behavior-preserving
extraction from the explicitly tested class-only final and checkpoint transitions.
Keep the canonical class engine and atomic persistence authoritative. Historical
run failures are regression inputs, not claims about the current loaded version.
Performance acceptance must report actual total wall time and source identity;
never sum concurrent attempt durations as wall time or claim universal improvement.
After PLAN review, keep real convergence on CODE and test plan handlers with
deterministic providers. Do not extend the scope to fewer reviewers, weaker final
coverage, new persistence mechanisms or unbound external evidence.

## Census execution

For the follow-on census execution change, use docs/census-execution-plan.md as the
bounded contract. Preserve all three substantive lanes; only an obligation-free, fully
validated empty census may replace manifest-only model consolidation with canonical
server settlement. Keep scheduling/aggregation separate from validation and persistence.
This narrowly supersedes the earlier delivery scope restriction on model-call reduction.

The empty-census optimization in docs/census-execution-plan.md was withheld under A7/B3
after both experiments failed the required Claude candidate-path qualification. The current
branch retains only the typed execution extraction and measurement harness. Preserve model
consolidation for every census. The original plan remains immutable historical acceptance
authority; docs/empty-census-benchmark-2026-09-06.md records the explicit deferral. Do not
re-enable the experimental path or claim its live timings describe the delivered extraction.

## Acceptance guards

For acceptance guards follow docs/acceptance-guards-plan.md. The [PLAN extension](../plan-scope-guards.md) supersedes the original
PLAN exclusion. Preserve the pre-dispatch pause for one-off findings too.
Before extending a
correction, compare the original failing check with current evidence. Triage new
counterexamples on their own material consequences. A pause is never clearance.
