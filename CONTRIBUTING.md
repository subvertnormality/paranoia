# Contributing to Paranoia

For installation as a user, see the [quickstart](README.md#quickstart).
For a change to Paranoia, review [the repository rules](AGENTS.md) and
follow the links for the components you touch.

## Set up a development checkout

From a full Git clone with history, use Python 3.11 or later. Some tests
read historical Git objects. A shallow clone can fail those checks.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest -q
.venv/bin/python scripts/run_staged_protocol_mutation_checks.py
```

The test suite uses controlled provider responses. Signed-in acceptance
scripts can spend real quota. Read the script and its output paths before
running it. [Fixed cleaning replays](docs/tool-reference.md#replaying-fixed-cleaning-cases)
have separate instructions.

## Before opening a pull request

1. Describe who consumes the change, what can go wrong and which observation
   would prove it. [Plan acceptance](docs/acceptance.md) before coding.
2. Add a regression at the boundary the caller uses. Run the focused tests,
   then the full suite. Report the revision, commands, results and limitations.
3. Update the relevant [reader paths](docs/README.md). Check examples, link
   targets and the current CLI or MCP behavior. For a changed capability,
   exercise the shipped entry point before opening a PR.
4. Keep old provider receipts intact. Check any affected source inventory and
   refresh only allowed digest and scope metadata. A historical replay cannot
   qualify new behavior. See [the review rules](AGENTS.md#plan-implement-and-verify).
5. Review the committed change against its plan. Resolve material issues and
   keep outcome evidence separate from structural clearance.

## Find the implementation

Start with the [execution map](docs/census-execution.md#maintenance-map).
The [server](src/paranoia_local/server.py) declares request shapes.
[Review handlers](src/paranoia_local/handlers.py) and the
[arbitration handler](src/paranoia_local/arbitrate_handler.py) enforce
cross-field and runtime constraints. The [checkpoint validator](src/paranoia_local/review_triage.py)
owns coordinator accounting. Check both handlers and tests before documenting defaults.
