# Paranoia Local tool reference

[Branch](#critique_branch) · [Plan](#critique_plan) · [Query](#query) ·
[Rebut](#rebut) · [Arbitrate](#arbitrate) · [Review output](#review-output) ·
[Configuration](#configuration-reference) · [Provider recovery](#provider-recovery)

Use this page for exact arguments. For an end-to-end task, start with
[workflows](workflows.md). For programmatic calls, see the [agent guide](llm-reference.md).
The installed [schema](../src/paranoia_local/server.py) describes request
shapes. Handlers also check field combinations, permissions, Git objects,
available models and the current review state.

## How a caller finds the workflow

For the [1.1.8 release](../README.md#1-install-the-server), check the installed
package version with `.venv/bin/python -m pip show paranoia-local`.
Tiered review retains its separate beta designation.

Only use Paranoia when requested or already authorised for the task.
On SDKs supporting initialization instructions the server supplies a short
operating guide at connection time. Review tool descriptions also give the
essential steps and the [caller guide](llm-reference.md) address. Hosts vary
in what they expose. The caller chooses each subsequent action. A tool call
cannot grant edit permission, schedule an automatic repair or publish code.

## Shared review arguments

The server accepts `PARANOIA_CENSUS_WORKERS` of 1, 2 or 3 (default).
Each wave allows 1,800 seconds per lane plus 600 for format repair.
Consolidation and its validation retry each allow 1,200 seconds.
Verified PLAN discovery and its retry each allow 3,600 seconds.
Keep the client timeout at or above 21,300 seconds.

Both reviews accept `review_triage` as an object. Use the printed checkpoint
and a blockers array of objects with string fields `id`, `basis`, `check`
and `consequence`. Stale tokens leave the round paused.
Duplicate criterion declarations stop contract capture with line numbers.
A frozen CODE criterion FAIL blocks clearance independently of structural debt.

`critique_branch`, `critique_plan`, `query`, and `rebut` accept these overrides:

| Argument | Values | Default |
|---|---|---|
| `engine` | `codex` or `claude` | Server configuration |
| `model` | Provider model name | `gpt-6.3-astra` or `claude-fable-5-2` |
| `effort` | `low`, `medium`, or `high` | Fable `medium`, Astra/Opus/Sol `high`. Other models use `high` (`query` `medium`). |
| `web_search` | Boolean | `true` |
| `review_model_policy` (`critique_branch`, `critique_plan`) | `tiered` or `strongest` | `tiered` |
| `review_models` (`critique_branch`, `critique_plan`) | Object with model names keyed by `census`, `correction`, or `final` | Routing policy |
| `review_delta_max_lines` (`critique_branch`, `critique_plan`) | Nonnegative integer, where `0` disables delta re-entry | `400` |
| `effort_by_model` (`critique_branch`, `critique_plan`) | Object mapping `astra`, `sol`, `fable`, `opus` to `low`/`medium`/`high` | Release family defaults |

Use Codex CLI 0.177.1 or later for the Astra 6.3 default and fixed arbitration
attester, which runs at low effort. Ordinary calls with explicit older-model
overrides require at least the general evidence-profile minimum of 0.144.6.
Binding also requires support for `--disable view_image`. Upgrade to 0.177.1
or later if the CLI rejects the flag. Unsupported models fail visibly.

Structural model routing applies only to tracked staged `critique_branch` and
`critique_plan` roles and is resolved after the authoritative durable phase:

| Phase | Codex model / effort | Claude model / effort |
|---|---|---|
| Census lanes and consolidation | `gpt-6.3-astra` / high | `claude-fable-5-2` / medium |
| Correction (`tiered`) | `gpt-6.2-sol` / high | `claude-opus-5-6` / high |
| Correction (`strongest`) | `gpt-6.3-astra` / high | `claude-fable-5-2` / medium |
| Cold final | `gpt-6.3-astra` / high | `claude-fable-5-2` / medium |
| Proposal and its validation retry | Source review's model and effort | Source review's model and effort |

Effort for a routed phase resolves as: that model family's `effort_by_model` entry, then
the global `effort`, then the release family default (Fable medium, Astra/Sol/Opus high).
`effort_by_model` merges per family: an argument key beats the same `.paranoia.toml`
`[effort_by_model]` key, and other configured keys still apply. Unknown families or
values are rejected before any provider call. For each phase, model precedence is the
call's `review_models` entry, the call's `model`, the repository's `review_models` entry,
the repository's `model`, then `review_model_policy`. For example, use
`review_models = { census = "gpt-6.2-sol", final = "gpt-6.3-astra" }` in `.paranoia.toml`.
The `REVIEW-ROUTING` trailer reports the selected `model-source`. A global pin
used by the cold final or a change to its release model or effort affects qualification.
Changing the census or correction model alone keeps the release cold final. Claim discovery,
attestation, one-shot review, `query` and `rebut` keep the call-level `model`/`effort`.
Passage selection follows `binding_policy` and defaults to Terra or Sonnet. Model IDs are
release-pinned and passed verbatim; an unsupported model is a visible staged execution
failure, never a silent substitution. The Sol 6.2 correction route was qualified
with CLI 0.169.0. If Astra works but Sol is unavailable,
`review_model_policy: "strongest"` avoids Sol correction. If Astra is unavailable,
upgrade or explicitly select a supported review model; that is a custom override
without qualified acceptance and does not replace the fixed arbitration attester.

After a clean cold final, a tracked review can use one correction call to assess a
small delta and open or reopened classes. The next cold final still reviews the
whole artifact. CODE requires committed heads, the same base, contract and stakes,
and a descendant of the cleared head. PLAN uses a unified text diff under the same
stakes and requires matching repository content outside the plan file being edited.
The limit counts added plus removed lines, with at least one per changed CODE file.
Above the limit or the patch-size ceiling (200,000 bytes in CODE, characters in PLAN), use a census. A census
also handles missing baselines, changed review boundaries and staged failure,
validation debt or format debt on re-entry. A different CODE contract starts a new
lineage under the existing immutable contract rule.

In a verified PLAN census, integrity gets the full claim register. Domain and
execution get each claim's ID, anchor, proposition and verdict. Claim adjudication
and the full register available to the cold final are unchanged.

`engine` names the reviewer. `arbitrate` has no single `engine` or `model`
argument because it always uses both vendors.

When PLAN binding would exceed its batch ceiling, Paranoia reports the
largest contributors as serialized capture text. A page can contribute
more than once if it appears in several batches. If discovery’s correction
is still available, Paranoia can use that slot once to replace identified
sources for the same claims. Both capture passes share the source ceiling
and local processing time. If the revised packet still exceeds the limit,
the external audit stays blocked before binding.

## `critique_branch`

After a structurally clear, committed, plan-bound final, changing only
`diff_intent` schedules another cold final. Supply the complete evidence at
a higher round. The eligibility check binds repository, base, head, contract,
stakes, summary, focus, prior findings, class context, packet budget and
web setting. Acceptance always binds the full new packet. Older records
without a scope digest require a census on changed evidence. Upgrade all
hosts sharing review state before resuming a lineage.

Reviews a committed Git range or the dirty working tree. The tracked path is the
default and returns cited findings plus a computed convergence trailer.

| Argument | Type | Default | Description |
|---|---|---|---|
| `repo_path` | string | Required | Absolute Git repository path |
| `base_ref` | string | `main` or config | Diff base |
| `head_ref` | string | `HEAD` | Diff head |
| `round` | integer ≥ 1 | Required unless `class_closure: false` | Increase after every settled tracked round |
| `include_uncommitted` | boolean | `false` | Review working-tree changes against `HEAD` using a snapshot on the packet route |
| `isolate` | boolean | `true` | Controls committed legacy review. Packet review uses a temporary worktree |
| `converge` | boolean | `true` | Use the immutable-packet tracked review path |
| `max_packet_chars` | integer | `400000` | Tracked packet budget; file evidence may be trimmed, but `already_raised` is retained |
| `plan_text` | string | — | Optional frozen implementation contract; mutually exclusive with `plan_path` |
| `plan_path` | string | — | Absolute path to the optional contract; mutually exclusive with `plan_text` |
| `plan_digest` | string | — | Optional 16-hex frozen digest or full 64-hex SHA-256 assertion; requires a plan |
| `project_summary` | string | — | Neutral project description |
| `review_triage` | object | omitted | Required at a [correction checkpoint](workflows.md#correction-checkpoints). Send the printed token and one row per blocking ID. Retry the pending label. |
| `diff_intent` | string | — | Intended result and current observations, e.g. `C1: Loader returned all three IDs.` Use one sentence per frozen ID. PASS requires a committed review and exactly one separate `Candidate:` line with the full reviewed commit hash. Working-tree reviews retain structural authority. See [evidence handoff](acceptance.md#carry-the-evidence-into-code) for existing numbered plans, procedures and supporting evidence. |
| `focus` | string | — | Optional review focus |
| `stakes` | string | Modest internal-tool assumptions | Deployment, trust boundary, scale, and consequences |
| `already_raised` | string array | `[]` | Accepted one-line `file:line` findings from earlier rounds |
| `class_closure` | boolean | `true` | Track findings/classes and compute convergence |
| `lineage` | string | Derived | Explicit key; required for a detached head or raw commit |
| `exempt` | object array | `[]` | Exempt exact `{class_id,path,line,line_text}` predicate matches |
| `unexempt` | object array | `[]` | Revoke exact `{class_id,path,line}` exemptions |
| `propose_patch` | boolean | omitted = automatic | Omitted: request a supplemental unapplied candidate after a blocked census or blocked cold final; `false`: zero proposal calls; `true`: explicit request |
| `prior_proposal_disposition` | object | omitted | Caller accounting for the pending proposal; see [proposal disposition](#proposal-disposition) |

Rules:

- Pair `converge: false` with `class_closure: false` for a one-shot branch review.
- Confirm the tested fix is committed before choosing the committed range.
  Packet review snapshots local edits against HEAD with `include_uncommitted: true`. Legacy dirty review uses the live tree.
- A plan-bearing branch review requires tracked convergence and `round: 1` for
  the first contract reservation.
- `plan_path` is resolved and read once. Its captured text and server-computed
  digest are frozen for the lineage.
- Later rounds on the same lineage and state root may omit the plan input. Adding, removing, or changing the
  contract requires a new lineage.
- A contract is declarative requirements data, not reviewer instructions.
- Lost or ambiguous substantive lineage state blocks with `STATE-UNAVAILABLE`.
- Omitted `propose_patch` proposes only after a blocked census (census lane
  author) or blocked cold final (that final's session). Clean results are
  `NOT-NEEDED`; correction rounds, cached-census reuse, dirty, one-shot and
  closure-disabled reviews render an inert `UNAVAILABLE` reason with no call.
- `propose_patch: true` requires committed tracked review (`converge: true`,
  `class_closure: true`, `include_uncommitted: false`) and a clean caller
  checkout. It never changes the review verdict, durable state, or returned
  convergence trailer. The candidate is validated against pinned blobs but is
  not applied and no tests are run. Stale caller ref/preimages are reported.
- Executing agents inspect every candidate and run their own checks. Pass `false`
  for architectural/authority gaps or an already complete repair.

Example:

```json
{
  "repo_path": "/repo",
  "base_ref": "main",
  "round": 1,
  "diff_intent": "Reject withdrawals that exceed available funds.",
  "stakes": "Internal API; authenticated callers; one region; 1,000 requests/minute."
}
```

### Branch contract format

Use nonempty strict UTF-8 text of at most 1,000,000 characters with LF line
separators only and no NUL. Preserve the final newline if present. When PLAN
reads a file it normalizes CRLF and CR to LF. CODE reads the bytes strictly.
For an approved CRLF file pass the exact normalized PLAN text as `plan_text`
or point `plan_path` at an equivalent LF copy. Check the SHA-256 of the
normalized UTF-8 bytes against the agreed text and supply the full lowercase
hex digest as `plan_digest` to detect drift before reservation.

## `critique_plan`

For a [specification](specification-delivery.md) or [mockup](workflows.md#work-from-a-mockup),
use text criteria. At a PLAN checkpoint provide `review_triage` as in the
[example](workflows.md#correction-checkpoints), using `requested`,
`independent` or `disputed` for the basis.

Reviews a plan against the repository it describes. External claim verification
runs before structural review by default.

| Argument | Type | Default | Description |
|---|---|---|---|
| `repo_path` | string | Required | Absolute relevant repository path |
| `plan_text` | string | Exactly one plan input required | Plan Markdown |
| `plan_path` | string | Exactly one plan input required | Absolute path to plan Markdown |
| `round` | integer ≥ 1 | Required unless `class_closure: false` | Caller round label |
| `lineage` | string | Required unless `class_closure: false` | Globally unique, mode-qualified durable key |
| `class_closure` | boolean | `true` | Track procedural plan classes and compute convergence |
| `claim_verification` | boolean | `true` | Verify eligible external premises before structural review |
| `binding_policy` | string | `economy` | Verified PLAN only. Select how to extract exact passages from captured sources. |
| `context` | string | — | Background needed to judge the plan |
| `focus` | string | — | Optional review focus |
| `stakes` | string | Modest internal-tool assumptions | Scope and consequence boundary |
| `already_raised` | string array | `[]` | Accepted cited findings from earlier rounds |
| `propose_patch` | boolean | omitted = automatic | Omitted: request a supplemental unapplied plan-text candidate after a blocked census or blocked cold final; `false`: zero proposal calls; `true`: explicit request |
| `prior_proposal_disposition` | object | omitted | Caller accounting for the pending proposal; see [proposal disposition](#proposal-disposition) |

Rules:

- Provide exactly one of `plan_text` and `plan_path`.
- Use a unique, mode-qualified lineage such as `project-issue-42-plan`. Path
  separators, drive syntax and glob characters are rejected before state access. A plan
  lineage cannot be shared with branch review.
- `lineage` and `class_closure` are call-only values; `.paranoia.toml` does not
  supply them for plan reviews.
- `claim_verification: true` requires `web_search: true` on bundled engines.
- `binding_policy` is call-only. The default is `economy`. `session` resumes discovery.
  `fresh` starts the selected model per batch. `balanced` starts
  `gpt-6.2-sol` or `claude-opus-5-6` at high effort. `economy` starts
  `gpt-6.1-terra` or the CLI alias `sonnet` at medium effort.
  These choices override the call model for initial binding only. A fresh
  worker's invalid output gets one fresh correction on the selected reviewer.
  Unavailable workers can block the review. No policy bypasses cold attestation.
- Verified rounds report `PLAN-PREPARATION` in seconds and log `preparation_ms`.
  This measures snapshot and preflight time before claim verification.
  See [admission and timing](claim_verification.md) for the deadline rules.
- The external claim register excludes repository facts, code paths, internal
  conformance, and local design choices.
- One-shot plan review uses `class_closure: false`. It returns review prose and
  claim packets but no computed convergence verdict.
- `propose_patch: true` requires tracked closure. The candidate binds the exact
  captured plan bytes and uses `plan-artifact.md` only as a virtual diff label;
  apply it deliberately to the original buffer or named path. Capture, binding,
  or attestation failures remain evidence-work debt and never authorize a
  factual rewrite.

```json
{
  "repo_path": "/repo",
  "plan_path": "/repo/docs/change-plan.md",
  "lineage": "project-issue-42-plan",
  "round": 1,
  "stakes": "Single-team service; trusted operators; authenticated public requests."
}
```

## `query`

Asks one focused question without creating a tracked review.

| Argument | Type | Default | Description |
|---|---|---|---|
| `question` | string | Required | Specific question |
| `repo_path` | string | — | Optional repository grounding |
| `files` | object array | `[]` | `{path, reason?}` starting hints; the reviewer may read elsewhere |
| `focus` | string | — | Additional framing |

The response is a direct answer with citations and a stated confidence level.

## `rebut`

Resumes the reviewer session that produced a disputed finding.

Rebut routing uses explicit server-written successful session observations in
the configured and default audit directories. A known session selects its owner
unless an explicitly supplied engine conflicts. Unknown ownership requires
`engine`; conflicting owners always block before spend. An incomplete audit
scan disables automatic routing, while an explicit engine may proceed unless a
known conflict exists. Routing does not replace durable bound-rebut authority.


| Argument | Type | Default | Description |
|---|---|---|---|
| `repo_path` | string | Required | Same repository used for the review |
| `session_ref` | string | Required | Session reference from the review footer |
| `rebuttal` | string | Required | Concrete counter-evidence |
| `lineage` | string | — | Optional correction lineage; requires all other binding values |
| `class_id` | string | — | Optional active blocking class |
| `debt_id` | string | — | Optional exact open debt bound only to `class_id` |
| `lineage_mode` | `plan` or `branch` | — | Optional lineage mode |

During correction, a `PERSISTENCE` notice can offer bound rebut before any
correction gate. Use the current session and one open debt bound solely to
the active blocking class. All blocking classes need bound blocking debt.
Resolve outstanding structural failures first.

The unbound form returns prose `CONCEDE` or `HOLD` with fresh citations and does
not mutate lineage state. The four class-binding arguments are all-or-none. A
bound response is closed structured output: `HOLD` is audit-only; `CONCEDE`
closes only the named debt and closes the class only when no sibling blocker
remains. It never grants convergence. The session must be the durable current
session for the active blocking class, and ambiguous or invalid state refuses
settlement. Bound citations use the staged anchor grammar and resolve before any
write; plan anchors may name any strictly parsed in-bounds coordinate in the latest
reviewed plan, including coordinates absent from the original finding. The stored
checkpoint snapshot and line bound govern; a newer unreviewed plan is not rebut
authority. Mechanized
branch classes are refused before provider spend because
their canonical predicate sweep, not a model concession, owns closure.
A conceded debt retains the original finding and a separate durable concession.
For one-off debt with an empty class_ids list, no class_id can provide that binding.
Use unbound rebut with session_ref and rebuttal, omitting all four binding arguments.
Carry the counter-evidence and any concession into the next critique correction's
focus. This route is audit-only: the debt remains open until validated correction
settles it. Zero open classes does not clear blocking one-off debt.
Later staged decisions must submit a keyed, evidence-backed challenge before they
can target that class again; an unrelated snapshot or stakes change does not erase
the concession.

## `arbitrate`

Codex and Claude each propose two solutions in parallel before fresh sessions
judge the combined set. These two extra text-only calls share the problem,
stakes, context, hints and up to 16,000 bytes of complete UTF-8 files from the
pinned snapshot in hint order. Large, binary and nonregular files are skipped.
With no hints the creators use the shared specification alone. Keep alternatives
out of shared inputs and hinted files to avoid anchoring. Creators receive no
candidate list, web search or peer response.

If one generated statement exceeds 1,200 characters after trimming or contains a protocol marker,
Paranoia drops it and keeps its valid sibling without truncation or a
retry. The report names the vendor, slot and omission reason, including length for oversized statements. The audit
records these details in `generation.attempts` under that vendor's `omitted`
list and keeps the original reply. Each vendor must still supply a usable
option. Two unusable statements from one vendor, a malformed pair or
fewer than two distinct combined choices stop the run before voting.
Caller options over the limit still fail before generation.

Open model names, including the cleaner override, require 1–1,024 printable
characters, no whitespace and no leading hyphen. Open caller statements must be distinct after trimming, printable on one line
and free of protocol markers. Start with prose. Leading JSON brackets or braces
and carried-region headers beginning with three hyphens are reserved. State mandatory constraints in the shared brief.
A missing constraint or skipped file can leave creators underinformed.

Python retains caller IDs, assigns content-based IDs to new candidates and
combines exact matches after trimming. Near duplicates remain distinct, so
inspect split votes for equivalent wording. The audit records origins. Use
opaque caller IDs of 1–100 ASCII letters, digits, dots, underscores or hyphens like `opt-01` because an ID in visible prose rejects the run.
The combined two to eight candidates undergo the selected cleaning and research
settings. A seed repeats ordering for an identical set, not generation. To
compare a fixed shortlist or avoid generation costs, set `closed_options: true`.
Both modes retain the terminal reframe safeguard.

| Argument | Type | Default | Description |
|---|---|---|---|
| `repo_path` | string | Required | Repository whose snapshot supplies context |
| `decision` | string, max 2,500 chars | Required | Neutral question and relevant properties |
| `closed_options` | boolean | `false` | Skip generation and require 2–4 caller options |
| `options` | 0–4 objects | `[]` | Unique `{id, statement}` options; statement max 1,200 chars |
| `stakes` | string, max 20,000 chars | Required | Scope and consequence boundary; use `unstated` deliberately if needed |
| `context` | string, max 20,000 chars | — | Facts and specification shared by every option |
| `files` | object array, max 32 | `[]` | Snapshot-relative `{path, reason?}` hints; reason max 1,200 chars |
| `subject` | string | — | Short label for the record |
| `clean` | boolean | `true` | Neutralize framing with Claude Opus and cross-vendor attestation |
| `models` | object | Provider defaults | Optional `{codex, claude}` model overrides |
| `cleaner_model` | string | `claude-opus-5-6` | Cleaner override |
| `order_seed` | string | Generated | Reproduce labels and ordering from an earlier run |
| `retain_snapshot` | boolean | `false` | Create `refs/paranoia/arbitrate/<stamp>-<first 12 hex characters of commit ID>` to survive Git GC |
| `binding_policy` | string | `economy` | Research passage selection for open and closed arbitration. Ignored after validation with `research: false`. |
| `research` | boolean | `true` | Discover and server-capture shared authoritative web evidence |
| `effort` | `low`, `medium`, or `high` | Astra/Opus/Sol `high`, Fable and other models `medium` | Both creators’ and deciders’ effort |
| `web_search` | boolean | `true` | Discovery authorization; required by `research: true` |

For each vendor, `economy` starts Terra or Sonnet at medium effort and
`balanced` starts Sol or Opus at high effort. `fresh` starts the selected
reviewer and `session` resumes discovery. Binding must use only the packet.
Claude gets an empty tool list. Codex disables web, shell and local image
access and rejects reported tool activity, even after a successful turn.
The CLI may still expose internal coordination functions. A malformed
answer gets one correction on the selected reviewer with the full packet
in a new session unless using `session`. Execution failures stop the run.
Inspect research attempts for the model, effort and session. A valid quote
can still omit context and influence the vote. Voting models are unchanged.

Input design is load-bearing:

- Put only shared facts and specification in `context`.
- Put each option's unique mechanism, scope, qualifications, consequences, and
  tradeoffs in its own self-contained statement.
- Do not refer to another option by ID inside a statement. Deciders see different
  opaque labels and counterbalanced orders.
- Keep file hints balanced; both deciders receive the same list.
- Paranoia preserves `context` verbatim, trims `stakes` and expands `unstated`
  to the default. The cleaner cannot rewrite either effective value.
  `clean: false` skips advocacy attestation.

Processing sequence:

1. Pin a Git snapshot and generate alternatives unless closed.
2. Clean and cross-attest framing unless `clean: false`.
3. With `research: true`, let both vendors discover URLs, then capture and bind
   the sources server-side.
4. Prepare separate inert voting workspaces. Give both deciders identical
   evidence with live web disabled and counterbalanced presentation. Setup
   can fail after paid calls. Check the attempt audit before retrying.
5. Resolve citations and compute the result in Python.
6. On divergence, run one fact-only reconciliation only when new evidence exists.

| Outcome | Meaning |
|---|---|
| `CONVERGED` | Unanimous, unblocked, and substantiated by resolved evidence |
| `BLOCKED` | Same option, but at least one decider marks it major/fatal |
| `REFRAME_REQUIRED` | A decider found a better unlisted option; add it and rerun |
| `UNRESOLVED` | Split decision or unsubstantiated agreement |
| `FAILED` | Preflight, execution, cleaning, capture, parsing, or protocol failure |

An MCP or dispatch schema error can return a tool error before arbitration starts.
If there is no verdict, fix the request before acting. An arbitration report includes `ARBITRATION`, `SELECTED`, `PROVISIONAL-SELECTED`, `ADVISORY`,
`AUTHORITY-POLICY`, `CLEANING`, `SNAPSHOT`, `ORDER-SEED`, `REFS-MOVED`, `AUDIT`,
`ROUNDS`, `RESEARCH`, and `RESEARCH-DIGEST`.

`CLEANING: caller-framing-rejected` means the terminal verdict found advocacy in
unchanged caller-owned context or stakes; a closed `{field, passage}` diagnostic
is validated against the exact caller text and the failure names what the caller
must restate. Original-neutrality evidence from cleaner-owned decision, option,
or hint fields only disables fallback and is retained separately. A terminal
fidelity, cleaned-neutrality, or candidate-shape rejection is `cleaner-rejected`;
malformed or oversized attester output is `attestation-rejected`.
Paranoia may discard a meaning-changing cleaner candidate and safely use an
independently attested neutral original, but never sends the changed candidate to
the deciders.

When the final votes are unanimous but not substantiated, the result remains
`UNRESOLVED`: `SELECTED` is `none`, while `PROVISIONAL-SELECTED` reports the
common option as non-binding diagnostic information.
`REASON` names each unsubstantiated engine, its decisive citation, and the failed
substantiation condition. A resolving citation outside gained carried evidence is
distinct from an unresolved repository citation: movers must ground their decisive
reason in the carried evidence, while already-substantiated holders need only a
resolving citation. Supporting citations do not discharge that requirement.

Reconciliation carries complete merged repository regions of at most 16,000
raw bytes per region, measured across the lines joined with LF. It fits the
shared evidence into both composed decider prompts with room for one format
correction each. Both deciders must gain a region from this bounded set before
round two runs. A size or invalid UTF-8 exclusion leaves the original snapshot citation
available for first-round substantiation. The audit records excluded regions
and reasons under `carried_evidence_omissions`.

Research completion is separate from evidence availability. `RESEARCH` reports
`no-claims 0 packets` for empty discovery, `unbound N captures; 0 packets` for
usable captures with no accepted binding, and `unavailable 0 packets` when all
captures failed or were excluded. A nonempty normalized union reports
`complete N packets`. Every research result includes the same numeric summary
stored under `research.summary` in the audit: `claims`, `usable_captures`,
`capture_failures`, `binding_budget_exclusions`, `bound_sources`,
`unbound_captures`, `packets`, and `governing_packets`. Capture and binding
counts are per-claim rows from completed research runs, including repeated URLs;
packet counts are after normalization and deduplication. `unbound_captures`
counts usable captures without a binding. `capture_failures` includes retrieval,
response-size and extraction failures, and excludes binding-budget exclusions.
These counts also appear after a subsequent decision failure. Research execution
failure keeps its failure status prefix and retained attempt/capture diagnostics,
and appends these counters whenever a completed research run is available, even
before shared-packet establishment. Summary rows cover only completed research runs.

HTTP 200 alone does not establish usable evidence. Oversized binding inputs may
use explicit quote windows as described below; remaining budget failures are
excluded with a server-owned reason. Research counts never replace decisive-evidence
substantiation or make a context-only packet governing.

### Retained snapshots

Arbitration snapshots the working tree, including local edits and non-ignored
untracked files. Check for sensitive files before calling. By default there
is no persistent ref. With `retain_snapshot: true` the snapshot remains
reachable until you remove its ref. List refs in the reviewed repository
with `git for-each-ref --format='%(refname)' refs/paranoia/arbitrate/`.
When you have finished using the evidence, copy the exact full ref from
that list and substitute it for `<ref>` in `git update-ref -d <ref>`.
Removing the ref does not immediately erase Git objects or audit records.

### Neutral ballot example

Use comparable factual options and a shared decision criterion. Replace the repository path in these example arguments. This open ballot may gain alternatives.

```json
{
  "repo_path": "/absolute/path/to/repository",
  "stakes": "One trusted local operator and OS; repository bytes are data, no repository execution or hostile local race. Configuration should become visible within one minute. Recoverable blocking is acceptable; exclude multitenancy and compromised OS.",
  "decision": "Choose the cache lifetime for configuration reads.",
  "options": [
    {"id": "opt-01", "statement": "Reload configuration on every request."},
    {"id": "opt-02", "statement": "Reload configuration once per minute."}
  ],
  "context": "One process; configuration changes at most hourly. Assess freshness, failure recovery and request latency."
}
```

State any measured costs with evidence. Avoid labels such as “safe solution” or “reckless workaround”.
Cleaning makes the smallest faithful edits, preserves substantive asymmetry and
leaves neutral wording unchanged; independent fidelity and advocacy checks remain.

### Captured filing evidence

#### Extraction and binding limits

The shared capturer accepts HTML, XHTML, plain text and `application/pdf`.
Text-bearing PDF extraction uses pypdf; encrypted, empty/scanned, malformed and
over-limit documents remain retrieval failures. HTML first uses Trafilatura
precision extraction, then recall and clean HTML-to-text only when extraction is
empty. A response beginning with an EDGAR `DOCUMENT` envelope must contain exactly
one balanced `DOCUMENT` and `TEXT` block with an HTML payload; multipart or malformed
envelopes fail closed. Capture metadata identifies the payload byte offsets and
FILENAME, while digests bind the entire response and complete extracted text.

Extraction workers have a 512 MiB limit on address space on Linux, address-space
growth on macOS, or committed memory on Windows. They run within the original capture deadline and are
killed and reaped on timeout or output overflow. Missing containment fails that
source. PDF limits are 500 pages and 20,000,000 decoded bytes per page. No OCR,
document scripts or external image decoder is used.
PDF parser warnings, recovered Form decoding failures and decoded page/Form
resource budgets fail the entire source; readable remainder text never becomes
usable partial evidence.
Text extraction supports unfiltered streams and complete zlib `/FlateDecode`
streams, including a single-element filter array. Other filters, filter chains
fail visibly as unsupported. Flate permits identity prediction or complete 8-bit
PNG predictor rows with bounded geometry; other predictors fail visibly. The worker validates
end-of-stream and rejects recovery, truncation and trailing data before pypdf can
admit decoded text, font maps or object streams. Additional encodings are a
maintainer-owned follow-up requiring complete-decoding and omission regressions;
the current extractor does not fall back to partial evidence.
Forms must carry their own nonempty Resources dictionary, including nested Forms.
PDFs requiring page-resource fallback for a Form fail as unsupported before any
text is admitted; readable sibling pages do not make such a capture usable.

Plan capture keeps 5,000,000 response bytes and 1,000,000 extracted characters,
with complete-source binding and the existing cold attestation. Arbitration alone
admits complete captures through 25,000,000 response bytes and 5,000,000 extracted
characters. Its discovery may supply an optional exact quote locator through
1,200 characters. When the aggregate binding input exceeds 400,000 characters,
the server may select a single contiguous window containing a matching quote and
up to 8,000 characters on either side. The first exact occurrence governs repeated
quotes. A missing/mismatched locator keeps whole-source admission or explicit
budget exclusion; provider text never becomes evidence.

Binding rows label window offsets (zero-based, end-exclusive), full text length
and window digest alongside the original capture digests. Deduplication includes
the window, and passages must match the text actually supplied for that row.
Complete original captures are retained under `original_captures` in research
audits, including budget exclusions and binding failures. Both deciders receive
the same bound packet and independently assess its authority and entailment.

`research.diagnostics` and the report's binding diagnostics share per-claim status:
`capture-not-completed`, `capture-failed`, `binding-budget-excluded`,
`binding-not-completed`, `model-rejected`, `binding-invalid`, or `bound`. The binder supplies a reason
through 600 characters for rejection; legacy replies without a reason visibly say
`no reason supplied`. `binding-invalid` means the binder's validation retry still
returned a usable binding whose location (400 characters) or passage (1,200
characters) broke its bound. That claim stays unbound with the server's
validation reason; the text is never truncated into evidence, and the
researcher's other bindings proceed. These diagnostics include failed research lanes but the
numeric summary still counts completed runs only. They never alter the independent
arbitration verdict, source authority or two-round/call limits.

`ADVISORY: human-owner` is informational. `SNAPSHOT` is provenance, not a durable
replay handle, unless `retain_snapshot: true` was used. That option is the only
ordinary Paranoia mode that writes a Git ref.

## Review output

A completed review uses these headings in order: `What works`, `What doesn't
work`, `Risks`, `Gaps`, and `Improvements`.

A plan-bound CODE cold final reports `Outcome acceptance` under `What works` for PASS or
`Gaps` for FAIL and UNVERIFIED. PASS requires a qualified clear final, complete
coverage, satisfied constraints and grounded PASS rows for the frozen IDs.
The audit's `staged_settlement.outcome` retains the original reviewer assessment.
The displayed report can withhold credit for mismatched observations or IDs.
Use the governing `CONVERGENCE` trailer for structural clearance and the
criterion gaps for the project's remaining evaluation work.

Tracked reviews accept `FATAL`, `BLOCKER` and `MAJOR` as blocking severities
in either mode. Plan reviews normally use `FATAL` as the highest label and
code reviews use `BLOCKER`. `MINOR` and `OUT-OF-SCOPE` are advisory.
Staged findings with class IDs show `[classes: ...]`. Check `CLASS-REGISTER`,
`CLASS-CLOSURE`, `STRUCTURAL-DEBT` and the governing `CONVERGENCE` for
recurring problems and unresolved blockers.

The staged failure body may follow a public error warning. It begins `# STAGED REVIEW FAILED`, contains a bounded
diagnostic, and never implies that missing findings mean success.

Tracked plan correction uses a broader closure-candidate search when the round
starts with one or two active blocking-class/unbound-debt units. The task packet
includes the complete checklist, but settlement remains correction: clearing its
debt advances to the independent `final` phase, never directly to `clear`.
Tracked branch correction and all final prompts retain their existing scope.
This is a convergence-efficiency heuristic, not a fixed-round guarantee.

In both plan and branch correction, independently anchored occurrences of one active class are
reported together as one governing finding whose evidence and remedy cover every site. The server
still permits only one finding and outcome per class in a settlement. A fresh occurrence may mint
a fresh debt ID; correction gates prevent rewording the same site from satisfying a blocking class.
For each unmechanized class being assessed, the durable invariant and procedure define the search
scope. The reviewer must enumerate and inspect every site/property category they name, explicitly
account for empty or inapplicable categories, and cannot close the class merely because all anchors
from its current debt were repaired. Mechanized classes remain bounded by the server-run predicate.
An outcome-optional unmechanized class may still use a standalone correction `close`, but only with
an authored `satisfied` outcome and evidence; a bare close is validation-invalid.
A fresh aggregate finding must close the class's prior open debt after incorporating every
still-reachable predecessor occurrence, so one class does not accumulate duplicate blockers.
Before that transition, the correction materializer copies every current-occurrence anchor
independently authored in the matching violated class outcome into the aggregate finding, in
authored order, and records the extension in the staged audit. Non-debt-bound correction findings
receive the same projection from authored `classification.assessment_evidence` before the server
derives a violated class outcome. Projected anchors remain subject to normal resolution and bounds
validation.
The canonical correction validator also rejects any resulting state with multiple open debts bound
to one active class.

| Trailer field | Meaning |
|---|---|
| `REVIEW-ROUTING` | Routing release (`beta=tiered-review-beta-1`, a stable wire name), policy and its source, and this round's actual phase, tier, model, effort and model source; `custom-override=yes` when a model/effort override pinned it |
| `CLASS-REGISTER` | Class operations applied in this settlement, plus any earlier validation-rejected payload count, discarded-operation warning, and bounded first diagnostic |
| `CLASS-CLOSURE` | Durable open/closed class status |
| `STRUCTURAL-PHASE` | `census`, `correction`, `final`, or `clear` |
| `STRUCTURAL-DEBT` | Blocking governing findings |
| `PERSISTENCE` | A class has remained blocking long enough to need special handling |
| `REOPEN-WAVE` | Previously closed classes reopened |
| `STAGED-ATTEMPTS` | Provider and validation attempt counts |
| `REVIEW-ATTEMPTS` | All claim and structural attempts, including recovered validation retries |
| `CLAIM-REGISTER` | Active and retired external claims, or retained non-adjudicated history after audit failure |
| `CLAIM-CLOSURE` | Supported/refuted/unverified claims, or `AUDIT-FAILED` when no current adjudication completed |
| `FINAL-REGRESSION` | A cold final is required. See [routing and omitted owners](#final-routing). |
| `BETA-ACCEPTANCE` | On clear: `qualified` or `custom-override (not beta-qualified)`, with the final's engine, model, effort and policy |
| `CONVERGENCE` | Governing tracked result |
| `STATE-UNAVAILABLE` | Lineage state could not be trusted or persisted |

`CONVERGENCE: NOT-BLOCKED` is not a correctness proof.

### Final routing

Check [claim closure and other blockers](workflows.md#tracked-reviews) first.
Follow `engine=` when shown. A class-only final can show `STRUCTURAL-PHASE: final`
with class closure still open and no explicit `FINAL-REGRESSION` line.
Continue with the engine that scheduled the final. Check the saved
`final_engine` if needed. A different engine cannot discharge an owned final.
For a clear state lacking current acceptance, `required tier=strongest` can
appear without a named owner. Keep the release settings for a qualified final.

### Consolidation and validation

Consolidation consumes canonical lane manifests whose evidence is bare citation
strings. It derives required output citation rationales from validated source
summaries, remedies and evidence, on both initial and validation-retry calls.
Missing rationale objects in that canonical input are not reviewed-artifact defects.
Both consolidation attempts include the complete list of validated lane finding
IDs. The governing findings must cover every ID, including advisory findings.
An empty governing list is valid only when the source list is empty.
The initial prompt adds the measured checklist length to the existing
consolidation allowance, within the overall staged prompt limit.

## Configuration reference

`.paranoia.toml` accepts top-level keys or a `[paranoia]` table. Resolution order
is call argument, repository config, then built-in default.

Supported keys: `base_ref`, `project_summary`, `stakes`, `isolate`, `converge`,
`class_closure`, `max_packet_chars`, `model`, `effort`, `review_model_policy`,
`review_models` (a table), `review_delta_max_lines`, `effort_by_model` (a table),
and `web_search`.

```text
paranoia-local --engine {codex|claude} [--log-dir DIR]
```

| Location | Purpose |
|---|---|
| `~/.paranoia/logs/` | Best-effort audit records and local run diagnostics |
| `~/.paranoia/lineages/` | Atomic tracked finding, class, phase, and claim state |
| `PARANOIA_STATE_ROOT` | Optional lineage-state root override |

Changing `--log-dir` does not move or reset lineage state.

## Proposal disposition

The executing agent SHOULD use the proposed diff as the repair starting point after
inspection and validation. If it departs from the diff, give a concrete reason for
each addressed target handled differently. Both tracked tools accept this optional
argument fragment on the next round in the same lineage. Replace
`example-proposal.json` with the exact `PROPOSAL-AUDIT-JSON` basename.

```json
{
  "prior_proposal_disposition": {
    "proposal_audit": "example-proposal.json",
    "status": "applied",
    "departed_targets": {}
  }
}
```

Use the addressed target IDs from the proposal. `applied` requires an empty map;
`departed` requires a reason for every addressed target; `partially-applied` requires
a nonempty proper subset. Reasons are nonblank single lines, at most 500 characters,
without controls. Unknown keys/targets, mismatched proposal basenames, absent or
historical receipts and one-shot input reject before provider spend. `proposal_audit`
is the basename, not a path. Omission with a pending receipt reports `none-recorded`.

The `PROPOSAL-DISPOSITION:` trailer contains the status and escaped canonical JSON
with the exact receipt and reason map also stored as `proposal_disposition` in the
main audit. A receipt identifies the issuing round, full structural snapshot and
patch digests, audit basename and ordered addressed IDs. A successful next round
consumes its pending status, including a forward round jump; failed rounds retain
it for retry. Only a validated proposed/partial candidate with a successful
supplemental audit and receipt save creates a new receipt. Other statuses do not.
No pending receipt means no accounting line and a null audit field. Disposition is
the caller's declaration: it never changes reviewer prompts, debt or clearance.

## Provider recovery

Claude model quota exhaustion is a failed provider attempt, not a structural
finding. Recognized model-limit diagnostics name an explicit recovery route;
Paranoia never automatically substitutes a model or retries the exhausted one.
Wait for quota recovery, or choose another available Claude model using the model
argument on review/query/rebut calls. For arbitrate's Claude creator/research/decider, use the models
mapping with its claude key. For exhausted economy or balanced binding workers,
also set `binding_policy: fresh` to use that available reviewer for binding.
This leaves the fixed cleaner and attester unchanged.
For Fable exhaustion, claude-opus-5-6 is a possible alternative, not a promise of
availability. Model choice remains explicit and audited; no review is cleared by
quota failure or by changing the model.

A recognized Claude safeguard refusal is also a failed provider attempt, never
a finding, decision, or convergence result. Paranoia retains the original
provider channels and names the recovery path without weakening the safeguard:
after the bounded retry, stop replaying the unchanged request; preserve the
audit; then either start a new run with a faithful, neutral restatement that
removes accidental trigger wording or escalate the false positive to provider
support. In `arbitrate`, a `models.claude` override affects Claude generation, research and
decider calls only; it does not select the separate cleaner or attester role.
Changing `cleaner_model` to evade a safeguard is unsupported.

## Maintainer replays

### Replaying fixed cleaning cases

Use `python scripts/run_fixed_cleaning_cases.py` to run the two retained cleaning
inputs on the current closed route. It writes new audits and reports to a new
temporary directory. Files under `docs/cleaning_attestation_evidence/` are
historical artifacts. Do not execute the archived launchers or timed wrapper
against current code. They use historical defaults and output locations.

The four `run_arbitration_*_acceptance.py` launchers print a fresh temporary output location. Copy new receipts to durable storage before temporary cleanup. Historical evidence stays in `docs/`.

## Long CODE reviews

Open blocking findings after every two tracked PLAN settlements or four
plan-bound branch settlements require [coordinator triage](../README.md#correction-checkpoints).
The check uses persisted debt before stakes or snapshot changes. A pause has
no reviewer session and no proposal disposition. Retry the pending label on
the same lineage with the printed token. The tool records admitted triage in
the review audit and reports unavailable logging. It does not send the record
to reviewers or grant credit for a dispute. The token is a binding to prior
state, not an authorization secret.
