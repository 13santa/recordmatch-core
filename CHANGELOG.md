# Changelog

## 0.2.0 (initial public alpha)

- Preserve precise decimal comparisons and fingerprints for large integers and small decimal values.
- Add literal text identifier comparison and optional review-on-fuzzy rules.
- Bound input size, remove shared input caches, validate rule flags and use local decimal arithmetic.
- Reuse validated rules in ranking and duplicate grouping.
- Add cross-version regression tests, synthetic benchmark and release workflow documentation.

## 0.1.0 (private prototype)

- Core validation, weighted comparison, ranking, grouping and evidence-span checks.
