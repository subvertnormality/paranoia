# Paranoia documentation

## Use Paranoia

| What do you need? | Start here |
|---|---|
| Take a feature through review and verification | [Human walkthrough](../README.md#implement-a-feature) · [Agent procedure](llm-reference.md#from-request-to-result) |
| Start from a spec or screenshot | [Migration](specification-delivery.md) · [UI example](workflows.md#work-from-a-mockup) |
| Install it and confirm that your host can see it | [Quickstart](../README.md#quickstart) |
| Ask a question, review a change or compare designs | [Workflows](workflows.md) |
| Get a stalled review moving again | [Troubleshooting](workflows.md#troubleshooting) |
| Call the server from an agent | [Agent operating guide](llm-reference.md) |
| Split a project across cards or prove an outcome | [Acceptance and handoffs](acceptance.md) |
| Look up an argument, limit or result | [Tool reference](tool-reference.md) |
| Understand what reviewers see and how a round settles | [How it works](how-it-works.md) |

## Change Paranoia

Start with [contributor setup](../CONTRIBUTING.md) and the
[maintainer instructions](../AGENTS.md). For a specific question, follow
the [census execution map](census-execution.md), [review lifecycle](typed-lifecycle.md),
[claim verification](claim_verification.md) or [claim disposition format](claim-disposition-wire.md).
See [the reader audit](reader-audit.md) to repeat the documentation checks.

## Interpret older records

Issue plans, benchmarks and acceptance reports preserve the conditions of
their runs. Some plans also bind future changes, as listed in the maintainer
instructions. For example, the [tiered review design](beta-tiered-review-plan.md)
explains the beta name. Tiered review is now the default. For the behavior of
your installation, check its tool schemas, version and matching source revision
before relying on a historical example.
