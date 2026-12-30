# Synthetic evaluation (v0.2.0)

Run from the repository root:

```sh
python -m benchmarks.synthetic_evaluation
python -m examples.rank_benchmark
```

For the optional comparison, install RapidFuzz 4.0.1 in a separate environment. It is not a dependency of RecordMatch Core. The adapter uses the same family and quantity constraints and a maximum of RapidFuzz ratio and token-sort similarity. It is not an evaluation of all RapidFuzz capabilities.

## Results

100 query groups × 12 deliberately constructed scenarios = 1,200 labelled pairs (400 matches, 500 rejects, 300 reviews). Values are invented. All conditions and the fixed seed are visible in the benchmark. Timings are median of five cloud CPU runs; no external validation or deployment is claimed.

| Approach | Correct 3-way decisions | Match precision | Automatic match recall | False automatic matches | Median seconds |
|---|---:|---:|---:|---:|---:|
| Raw exact | 700/1200 | 100.00% | 25.00% | 0 | 0.0009 |
| Default policy | 1114/1200 | 82.30% | 100.00% | 86 | 0.0294 |
| Conservative policy | 914/1200 | 100.00% | 50.00% | 0 | 0.0281 |
| RapidFuzz adapter | 1114/1200 | 82.30% | 100.00% | 86 | 0.0075 |

Both fuzzy default approaches incorrectly accepted 86 of 100 deliberately similar but distinct names. The conservative mode accepted none of these, but routed 200 genuine matches to human review. All 300 labelled review cases were routed to review by both RecordMatch policies and the RapidFuzz adapter. The default policy is not suitable for unattended identity verification. This test is purpose-built, not representative of a naturally distributed population, and must not be treated as real-world accuracy. Use additional discriminating fields and independent, representative labelled evaluations.

Ranking: all 10,000 generated rows produced exactly the same top 20 as full sorting. The dependency-free implementation is designed for small, policy-sensitive workflows; RapidFuzz was faster on this specific comparison. No claims of outperforming Splink or Record Linkage Toolkit.

## References for alternatives
- RapidFuzz: https://rapidfuzz.github.io/RapidFuzz/reference/process.html
- Python Record Linkage Toolkit: https://recordlinkage.readthedocs.io/en/latest/
- Splink: https://moj-analytical-services.github.io/splink/
