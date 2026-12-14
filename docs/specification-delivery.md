# From a specification to a working migration

Start with either [implementation prompt](workflows.md#implement-a-specification).
Your agent coordinates the work. Paranoia challenges the plan and the
tested change. Here's a fictional example of what you should see.

## Agree on the result

The support team needs a new directory. A customer's old CSV must still
import safely after a restart. The operator names revision 3 and its CSV
appendix, then approves amendment A to skip archived rows. That replaces
the original rule to copy them. A later draft suggests deleting the source.
Leave it untouched. If two approved rules conflict about archived rows,
ask which governs before implementing that behavior.

Before designing the importer, read the complete source and list its
promises independently. If the spec is too large for one context, work
section by section and reconcile references, amendments and gaps before
assigning work. Check both directions. Did the plan lose the old format?
Did it invent a requirement to use a particular database?

## Challenge the plan with real examples

Use this tiny old-format export. The two customers share a local ID.

| Customer | ID | Name | State |
|---|---|---|---|
| North | 7 | Ada | active |
| South | 7 | Ben | active |
| North | 8 | Cam | archived |

Derive expectations by hand from the source and amendment. A short plan
can make each promise observable.

- **C1.** Import the old export through the normal command. Verify the
  source bytes remain unchanged and the old format still reads.
- **C2.** Sign in as each customer. North sees only 7 Ada and South sees
  only 7 Ben. Attempt a direct read of the other customer's record and
  require denial. No Cam appears in either directory or destination data.
- **C3.** Interrupt after the first write, restart and replay the input.
  Require the same two records and no duplicate writes to the audit log.
  Run an uninterrupted import as a control.

The parser could emit two active rows and the directory could display two
rows, yet **North sees Ben**. Counts miss a crossed mapping. Challenge
the checks in PLAN before writing code. A single transaction is fine if
it preserves the required results under interruption.

## Choose the smallest useful split

Keep one plan if a single owner can exercise the whole path. Split only
when a separate risk or dependency merits its own review.

| Owner | Promise to the next consumer | How to check it |
|---|---|---|
| Import owner | The directory gets the customer and local ID together. Missing ownership stops the write. | Inspect stored keys after import and try a row without a customer. |
| Directory owner | Readers use both keys and deny access across customers. | Try both accounts against known records, including a direct forbidden read. |
| Delivery owner | Both parts together preserve the export, access rules and retry behavior. | Run all three checks through the assembled build. Hold delivery if any required check lacks an owner or result. |

Give each separately reviewed card its full obligations, inputs and
[handoff](acceptance.md#hand-off-and-close-the-delivery). A probe that
reproduces the bug can finish while the repair remains open. Keep the
failure as a regression. Paranoia doesn't combine verdicts or schedule
extra reviews. Use a separate combined review only when warranted.

## Correct the cause and check the combined result

Follow the [agent procedure](llm-reference.md#from-request-to-result).
Keep the approved LF text or its digest before the first CODE call.
If the file changes, use the approved text or stop to resolve the change.
Bind the full agreement in a separate CODE history from round one.
Keep ordinary fixes on that history. A changed agreement needs approval
and a fresh history. Preserve earlier results.

Suppose North saw Ben. Correct the mapping, then rerun both account reads,
the forbidden read, source comparison and both import paths on the fixed
commit. Record all component revisions, fixture and check versions,
configuration, environment and run evidence. A local repair leaves the
committed result open.

Even at the same commit, changing an import limit to one row makes the
second customer unreachable. A passing capped run can't prove both
customers were handled. Restore the intended settings and rerun. Keep
the hand-derived expected names while their source is unchanged. A previous
“two rows” result can't establish identity after the check gets stronger.

## Read the report

An illustrative summary after the repair might read like this.

> The old CSV loaded unchanged. North saw only Ada and South only Ben.
> Both cross-customer reads were denied. Cam was absent. The restarted
> and uninterrupted imports each left two records and two audit entries.

For actual CODE evidence include the [full candidate and observations](acceptance.md#carry-the-evidence-into-code)
for each ID. Report structural clearance and qualified outcome separately.
If the operator also requires a staging run, keep that obligation UNVERIFIED
until the release owner repeats the account checks on the staged build.
Don't spend another review waiting for staging. A real contradiction needs
repair. Older card records can inform the checks without earning a new PASS.
