# Lower-cost claim binding

## Decision and stakes

A trusted local operator runs verified PLAN on tens to low hundreds of claims.
Plan and source text may be misleading or adversarial. The OS and installed
CLIs are trusted. No hostile local race, repository code execution or shared
service is assumed. Only discovery can search, and only the capture service
fetches evidence. Batches run serially under the existing time and call limits.
Useful results should arrive in minutes. False support is worse than recoverable
debt. This experiment changes neither structural review nor arbitration.

## Acceptance

C1: Compare resumed review with isolated batches on the review model, the
middle tier (Sol or Opus) and the small tier (Terra or Sonnet). Use identical
captures and predeclared expected passages. Include direct support, an
exception, unsupported text, a repeated capture and a replacement target.
Record misses, misleading selections, retry calls, timing, input, cache,
output and available provider cost. Keep unknown costs unknown.

C2: With no opt-in, preserve the existing discovery continuation. With opt-in,
start each batch independently, without web or repository tools. Supply the
exact target, source identity and complete numbered text, retaining deduplication.
No agent creates another agent. Keep discovery and cold attestation on the
call-level reviewer. Record the model and effort used for each binding attempt.

C3: Preserve exact index, passage, session, capture and cold attestation checks.
Use at most the existing one correction slot on invalid output, escalating to
the selected reviewer. Keep failed executions visible. Do not retry every
negative result or accept omitted rows as support. Test malformed, omitted,
mismatched and rejected evidence, expanded sources and the 42-call ceiling.

C4: Keep the default until paired trials on both providers show no new false
clearances or lost qualifying evidence, lower measured total cost including
retries, and acceptable time on ordinary and large real captures. A small
pilot can rule out a route or qualify it for further testing only. Avoid a
live campaign or a new persisted benchmark subsystem.

## PLAN assessment

The server already packs each binding target and complete capture. A fresh
worker needs no discovery transcript, but it needs explicit instructions to
treat text as data and preserve exceptions. The independent reviewer normally
sees just the selected passage. It cannot reliably detect a missing qualifier.
Therefore score passage selection against the full source separately from the
cold verdict. Compare fresh review-model calls as a control for session cost.
Separate cumulative usage from per-call usage. Never infer billed savings
from raw token counts or treat an unavailable model as a successful trial.

## Pilot outcome

The first trial exposed a missing output marker and an invalid session
placeholder on the pilot correction path. Exclude that trial from comparison.
The revised binding instructions explicitly require the marker for every arm.
A fresh worker's correction now runs in a separate reviewer session and
contains the entire schema, diagnostic and evidence. It cannot resume the
short seed or the worker.

Run `PYTHONPATH=src:. python scripts/pilot_claim_binding.py codex` and repeat
with `claude` in a development install. Each command uses real provider calls.
The six synthetic source rows cover five propositions. The null cases are a
metered-link exception and an unsupported format beside injected instructions.
Two rows refute the old retention period and support the replacement. No live
search or real publisher qualification is included. The session control uses
a short offline seed, which understates the size of real discovery history.

One run per arm with Codex CLI 0.177.1 and Claude Code 2.1.346 gave the
expected passages, two supported claims, two unverified claims and one
refutation on all eight runs. There were zero corrections, missed passages
or misleading selections. Each arm used one binding and one independent
attestation call. The two session controls each used one extra seed call.
The table excludes seed costs. Time and token counts cover binding only.
Codex inputs include cache hits and subtract the cumulative seed counters.
Claude inputs include reads and writes to cache. USD amounts are CLI-reported
estimates, not subscription charges.

| Route | Seconds | Input | Cache read | Cache write | Output | Binding USD | Binding + attestation USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Astra session | 10.92 | 10,286 | 8,670 | 0 | 210 | unknown | unknown |
| Astra fresh | 11.90 | 10,218 | 7,552 | 0 | 210 | unknown | unknown |
| Sol | 12.93 | 12,157 | 9,600 | 0 | 226 | unknown | unknown |
| Terra | 7.99 | 10,746 | 7,936 | 0 | 233 | unknown | unknown |
| Fable session | 9.37 | 4,963 | 2,567 | 2,392 | 310 | 0.06338 | 0.11950 |
| Fable fresh | 10.29 | 4,869 | 1,841 | 3,026 | 310 | 0.06120 | 0.11831 |
| Opus | 10.97 | 4,739 | 1,711 | 3,026 | 576 | 0.03608 | 0.09291 |
| Sonnet | 9.55 | 5,602 | 2,572 | 3,028 | 494 | 0.01731 | 0.07403 |

**Decision:** Keep session binding as the default. Sonnet warrants broader
evaluation. Terra was fast but used more uncached input than resumed Astra.
A single small fixture cannot qualify either model for large, real captures.
