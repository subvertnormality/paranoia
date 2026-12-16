# PLAN binding budget recovery for #189

The operating model is a trusted single local operator, OS and CLI with
untrusted static plan, repository and web content. Evidence processing
can use the existing provider and public HTTP(S) connections. It usually
handles tens of claims through concurrent capture and should finish
within minutes. False support or loss of a governing condition has high
impact, and recoverable blocking is acceptable. This excludes hostile
local races, repository code execution, compromised providers and new
review rounds for pagination.

C1: Reject aggregate overflow before binding dispatch. Measure the
number of real packed batches and report the largest serialized text
contributors, their copy counts and claim/source slots. Test a capture
shared across batch boundaries.

C2: When discovery's existing correction slot is free, resume discovery
once and allow it to replace identified candidates. Accept only evidence
changes at those slots with a new URL and the same relation. Require an
unchanged inventory, dispositions and coverage. Recapture only replaced
candidates through the existing capture stack, preserve unused non-model
time and remeasure against the same limit. No binding or cold attestation
starts if the revised packet still exceeds the limit.

C3: Exercise the public PLAN handler with a repair that fits, one that
remains too large, an invalid inventory edit, and a discovery correction
that already used the slot. Prove that admitted evidence still undergoes
exact binding and cold authority and entailment checks. Preserve existing
historical inputs and results. Update the human, agent and tool guides.

C4: Verify the full suite, a native discovery continuation with controlled
captures, and installed MCP discovery on the release candidate.

After candidate acceptance, merge, publish 1.1.2 and verify the local installs.
The PLAN review added cumulative capture admission, a shared-deadline
boundary test and verification that corrected digests reach cold attestation
and durable claim state.

Native recovery was exercised with scripted initial discovery, a forced
overflow and real HTTP capture of smaller official Python release evidence.
The model completed recovery on one run. A separate run rewrote metadata
for a retained URL and was blocked before binding. The correction prompt
now explicitly requires copying retained evidence entries verbatim.
