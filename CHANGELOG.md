# Changelog

## 1.1.3

- Configure census, correction and cold-final models separately in tracked reviews with `review_models`.
- Review small PLAN edits and committed CODE deltas on the correction route after a clean cold final. Every eligible delta still requires a new whole-artifact cold final.
- Send full claim evidence to the plan census integrity lane. The domain and execution lanes receive claim IDs, anchors, propositions and verdicts.
