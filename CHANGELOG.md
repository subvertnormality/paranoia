# Changelog

## 1.1.4

- Stop treating criterion labels in Markdown table rows as declarations (#198). A frozen contract whose table cites `C103:` in two rows no longer fails the duplicate check before round 1. A table-only ID still blocks outcome credit as ambiguous.

## 1.1.3

- Configure census, correction and cold-final models separately in tracked reviews with `review_models`.
- Review small PLAN edits and committed CODE deltas on the correction route after a clean cold final. Every eligible delta still requires a new whole-artifact cold final.
- Send full claim evidence to the plan census integrity lane. The domain and execution lanes receive claim IDs, anchors, propositions and verdicts.
