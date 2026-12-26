# Changelog

## 1.1.8

- Fix evidence extraction on macOS by applying the 512 MiB address-space growth limit above the worker's starting size (#205).
- Reject invalid lineage keys before accessing review state (#44).
- Connect evidence capture directly to vetted public addresses at each hop and verify HTTPS against the original hostname. Server capture bypasses environment proxies (#45).
- Require pypdf 7.1.x while the strict PDF worker depends on its PNG predictor helpers.

## 1.1.7

- Record a malformed URL or HTTP reply as one failed capture instead of losing every source captured alongside it (#195, #196, #203). `capture()` now catches `http.client.HTTPException`, which covers `InvalidURL`, `BadStatusLine`, `LineTooLong` and `IncompleteRead`.

## 1.1.6

- Use Claude Opus 5.6 (`claude-opus-5-6`) for the Claude roles that ran on an older Opus: tiered targeted correction and `balanced` passage binding (from Opus 5.5) and the arbitration cleaner (from Opus 5). Census, cold final, query, rebut and decider defaults stay on Fable 5.2, and `economy` binding stays on Sonnet.

## 1.1.5

- Stop one over-length arbitration binding from failing the whole arbitration (#197). When the binder's validation retry still returns a usable binding whose location exceeds 400 characters or whose passage exceeds 1,200, that claim stays unbound as `binding-invalid` with the reason and the researcher's other bindings proceed. The text is never truncated into evidence. Other retry validation errors still fail the researcher.

## 1.1.4

- Stop treating criterion labels in Markdown table rows as declarations (#198). A frozen contract whose table cites `C103:` in two rows no longer fails the duplicate check before round 1. A table-only ID still blocks outcome credit as ambiguous.

## 1.1.3

- Configure census, correction and cold-final models separately in tracked reviews with `review_models`.
- Review small PLAN edits and committed CODE deltas on the correction route after a clean cold final. Every eligible delta still requires a new whole-artifact cold final.
- Send full claim evidence to the plan census integrity lane. The domain and execution lanes receive claim IDs, anchors, propositions and verdicts.
