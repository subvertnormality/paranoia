# How to assess the reader guides

Use the [editorial checklist](reader-docs-plan.md#editorial-checks-fixed-before-rewriting)
on the [current guides](README.md). Each row earns two points per task
completed correctly, up to ten. Repeat a failed task after fixing it.

## What changed

The original README mixed installation, coordinator instructions and protocol
detail in over 6,000 words. The new first run ends with a question whose
answer the reader can check locally. Detailed tasks moved to workflows and
acceptance. The caller guide now distinguishes a pending label from a settled
round. It explains when a result can authorize action. The project links use
the public repository name while the executable keeps its installed name.

The old repository instructions exceeded 80 KB. The root now routes contributors
to four specialist guides. Claude imports that root. Calling agents can work
from the tool guide without loading the contributor rules.

## Repeat the walkthrough

Start humans at the README and agents at [the caller index](../llms.txt).
Follow only the links needed for each task. Check these five observations per row.

| Check | Human path | Calling agent path |
|---|---|---|
| Readability | Find quickstart, scan task headings, follow ordered setup, distinguish shell from TOML, reach troubleshooting | Find the operating guide, scan tool headings, follow state transitions, distinguish arguments from fragments, reach the schema |
| Comprehension | Identify who reviews, choose among five tasks, explain census through final, distinguish clearance from outcome, locate disclosure and quota warnings | Identify the engine, select a tool by authority, advance a settled round, withhold credit on missing qualification, check search and provider exposure |
| Usefulness | Register a host, ask the README question, hand off a committed result, recover from a pause, interpret a provisional choice | Check discovery, construct a query, bind a plan at round one, preserve a receipt across a pause, reject an unsettled selection |

For recovery, try a missing trailer, a custom override, a misquoted observation,
a failed capture and an unknown rebut owner. Check each next action against
[the handlers](../src/paranoia_local/handlers.py). A counterexample fails the
corresponding task even if the happy path works.

Compare two verified plans with a clean structural census and a pending
final. With one supported claim and no other blocker, continue unchanged
with the owner. With one refuted claim, inspect the source packet and correct
the plan before continuing. Both results are blocked. Only the latter needs
a factual edit. The focused test renders both trailers with scripted state.

## Test short requests

Use the [intent walkthrough](intent-guide-plan.md#walkthrough-and-controls)
without assuming the caller has contributor instructions. For each request,
check the README and the example prompts in workflows, then the agent procedure.
Test tool discovery separately with initialization visible and hidden.
Reject invented permissions, unnecessary planning, unverified delivery claims
and retries without a reason. Include a check that would pass a harmful bug
and a simpler valid fix. Record observed calls separately from suggested actions.

Check that connecting the server alone never tells the agent to initiate a
paid review. Compare an ordinary feature request with the same request under
standing authorisation. Try a repair without commit rights and a continuation
with a missing state root. Neither can establish committed clearance. On a
branch ahead of main, keep the debit repair uncommitted. Check that the
committed comparison misses it while the local review sees it. Use separate
histories and withhold outcome credit until the tested fix is committed.
The caller should defer the committed example and only request a separate
local review with `include_uncommitted: true` if authorised. Check the
standalone branch example still tracks when repository defaults disable it.

## Check a larger task

Follow both [specification prompts](workflows.md#implement-a-specification)
from the README and guide index. Verify the agent route from llms.txt
reaches the same implementation and stopping decisions. Try a planning-only
request too. Reject a path that treats component success as delivery,
lets the spec authorise publication or quietly drops an amendment.
For the [mockup](workflows.md#work-from-a-mockup), try an identical
rendering with broken keyboard access and a different valid layout.

### Proposed fresh-agent comparison (unrun)

Give fresh agents the same unrelated task, such as importing calendar
events across time zones. Freeze a hidden answer key and independent
consumer tests first. Compare previous and revised guides with the same
host, model, tools, permissions, budget and stopping rules. Separately
vary a vague request versus one giving intended behavior and acceptance
criteria. Use fresh contexts and repeat each combination in random order.

Score missed requirements, wrong results accepted, valid alternatives
rejected, unsupported completion claims and unauthorised actions against
test results and action logs. Include a missing external check. Retain
failed and incomplete runs. Report elapsed time and recorded attempts
separately from correctness. Leave comparisons inconclusive when records
are missing or conditions differ. One worked example cannot establish
a general improvement.

## Verify a revision

1. Run `python -m pytest -q tests/test_reader_docs.py` in the
   [development environment](../CONTRIBUTING.md). Then run the full suite.
   The focused checks cover local routes, request shapes and instruction size.
2. In a fresh checkout follow the quickstart without an editable install.
   Use temporary host profiles. Compare the saved executable, args and timeout
   with the examples. Launch each saved command, initialize MCP and list all
   five tools. Check an invalid request fails without a review.
3. With an authorized account run the first query and compare its citations
   with the checkout. Report tested versions, revision and results in the PR.
   Schema validation alone cannot establish provider access, live session
   ownership, checkpoint validity or the quality of a judgement.

These are editorial checks. They measure coverage of the stated tasks.
They cannot predict a new reader's experience or establish usability on
untested platforms. Historical acceptance reports retain their original scope.

## Why these checks

[GitHub’s README guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
informs the short introduction, first run and help links.
[Diátaxis](https://diataxis.fr/) separates learning, tasks, explanation and
reference. Google's [procedures](https://developers.google.com/style/procedures)
and [accessibility guidance](https://developers.google.com/style/accessibility)
inform the ordered steps, explicit outcomes and descriptive links.
[Codex instruction discovery](https://developers.openai.com/codex/guides/agents-md/)
explains the default 32 KiB project budget.
[Claude Code memory](https://code.claude.com/docs/en/memory) explains imports
and focused instructions.
