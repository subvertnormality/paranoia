# Plan and verify a change

A **card** is one independently reviewed unit of work. An **eval** is a check
that can distinguish the promised result from a plausible failure. The owner
of the change runs it. The reviewer examines the evidence.

- Coordinating multiple changes? [Start with the combined result](#design-acceptance-across-cards-as-the-coordinator).
- Implementing one change? [Design a decisive check](#build-acceptance-criteria-and-evals-as-the-executor).
- Already tested the commit? [Submit the observed results](#carry-the-evidence-into-code).

For an existing [specification](specification-delivery.md) or
[mockup](workflows.md#work-from-a-mockup), start with the user's intent
and criteria. Ask what could go wrong while those criteria still pass.

## Design acceptance across cards as the coordinator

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

### Worked example — recovery after a disconnect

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

### Hand off and close the delivery

Put each card's criteria and evaluations in its own agreed plan when cards
are reviewed separately. Use unique IDs within each plan and identify
dependencies by card name and promised behavior. A Markdown table row cites
criteria and never declares one, so declare each ID on its own prose line.
Give each executor the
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

## Build acceptance criteria and evals as the executor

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

### Example of an eval that catches the wrong result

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

### Carry the evidence into CODE

After PLAN converges, pass the exact agreed plan to `critique_branch` as
`plan_text` or an absolute `plan_path` on round 1 of the branch lineage.
Retain the approved bytes at PLAN clearance. Send those bytes as text or
supply their `plan_digest` with the path so an edited file fails admission.
Use [LF-only contract text](tool-reference.md#branch-contract-format). For a CRLF file,
pass the normalized text reviewed in PLAN and verify its digest.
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
After a structurally clear 1.1.0 final on a committed, plan-bound branch,
change only `diff_intent` to get a fresh cold final without repeating the
three census lanes. Keep the commit, base, contract and review scope fixed.
Repair code only for a demonstrated defect. The project decides completion
and release.

## If the review clears but the outcome does not

First check `BETA-ACCEPTANCE`. A custom model or non-release final effort can
clear structural findings without qualifying for outcome credit. Remove that
override from the call and repository configuration and use the owning engine's
release settings. Check that the same commit and contract are under review.

- For missing, stale or conflicting observations, collect the missing evidence.
  Include every observation again. The new final judges the complete packet.
- If the reviewer misquoted a valid observation on a qualified clear final,
  keep the effective evidence, snapshot and settings. Use a higher label and
  omit already applied `exempt` additions. This allows one fresh final.
- When the required result depends on a future deployment, name its owner,
  observation date and decision rule. Leave the outcome pending.

[Return to review workflows](workflows.md#tracked-reviews)
