# RecordMatch Core

A lightweight, offline Python toolkit for validating structured records, comparing records conservatively, ranking candidates, and grouping possible duplicates. It prioritizes hard constraints and evidence over optimistic matching scores.

**Version 0.2.0 — alpha release.** A small deterministic library, not a replacement for probabilistic record linkage.

## Why use it?

Matching inventories, catalogs, form submissions or imported tables often requires more than a string-similarity score. A nearly identical record can still be wrong because a mandatory attribute differs. Missing fields should not produce false confidence.

- Unicode-aware text normalization and finite numeric validation.
- Configurable normalized exact, literal identifier, fuzzy text, and precise decimal tolerance rules.
- Optional conservative review for non-identical fuzzy comparisons.
- Hard conflicts reject a pair; absent required information produces review.
- Scores account for missing evidence, and are not probabilities.
- Streaming, stable top-K ranking with bounded overhead.
- Complete-link duplicate grouping which avoids transitive bridge merges.
- Optional fingerprint and literal-span evidence checks.
- No runtime dependencies, network calls, database or telemetry.

## Quickstart

With Python 3.10+, from this directory:

```sh
python -m pip install .
python -m unittest discover -s tests -v
python -m examples.catalog_demo
```

```python
from recordmatch_core import Rule, compare, rank

rules = [
    Rule("category", hard=True),
    Rule("title", mode="fuzzy", weight=2, threshold=.8),
    Rule("quantity", kind="number", mode="tolerance", absolute=2, hard=True),
]
query = {"category": "stationery", "title": "Blue notebook", "quantity": 50}
candidate = {"category": "stationery", "title": "blue notebooks", "quantity": 49}
decision = compare(query, candidate, rules)
print(decision.status, decision.score, decision.coverage)
```

All example records are invented. The toolkit accepts caller-provided mappings; it neither provides nor collects any external dataset.

## Decisions

- **match**: complete required information, sufficient coverage and score, no hard conflict.
- **review**: missing/invalid required evidence or insufficient coverage; an explicit hard conflict still rejects.
- **reject**: hard disagreement or score below the configured threshold.

Reason codes identify rule and condition, not actual data. You can intentionally permit some missing optional fields with a lower coverage threshold. A permissive threshold can increase incorrect matches, so validate against relevant labelled examples before production use.

`rank` returns input indices and decisions; hard rejections never appear, review results are opt-in. `deduplicate` returns groups of input indices; it does not discard records and is order-dependent. It compares every candidate with group members, so one near match cannot bridge incompatible records. Large inputs should be partitioned by an appropriate known key. Fingerprints are deterministic equality helpers, **not privacy-preserving hashes**, and may reveal low-entropy input through guessing.

The library does not infer record fields from unstructured content, resolve identities automatically, authenticate input data, or prove real-world accuracy. A literal span check confirms only that the supplied text contains the value, not that it is true or applies to that record. Text normalization can intentionally collapse punctuation distinctions; use `Rule("id", mode="literal", hard=True)` for exact identifiers. Text is bounded to 1,024 characters (both original and normalized), fuzzy values to 64 tokens. Numeric values use bounded Decimal arithmetic (64 significant digits, adjusted exponents −324 through 308); numeric normalization now returns Decimal or None. Oversized inputs fail closed. Floats are interpreted via their decimal string representations.

## Choosing a review policy

When incorrect automatic matches are costly, set `review_on_fuzzy=True` on fuzzy rules. Non-identical normalized text then requires review even with high similarity; hard conflicts still reject. This deliberately trades automatic recall for precision. Even exact agreement across selected fields is not a guarantee of identity. Use independent identifiers or additional contextual fields where available.

## Qualification and alternatives

See [BENCHMARKS.md](BENCHMARKS.md) for reproducible results, failure cases, comparisons and limitations. Use RapidFuzz for high-throughput string comparisons, Python Record Linkage Toolkit for flexible linking pipelines and Splink for large probabilistic linkage jobs. RecordMatch Core is for compact, policy-driven validation and ranking without runtime dependencies. It does not claim to be a faster or more accurate general replacement.

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [CHANGELOG.md](CHANGELOG.md).

## Privacy

No actual user data, private source URLs, credentials, application-specific collectors, screenshots, logs, trained models, local catalogues, or prior repository history are provided. No external service is contacted at runtime. There is no global cache of input text. A caller still owns input memory and must manage process isolation and retention when handling sensitive records. Do not share input records or fingerprints publicly without authority.

## License

Licensed under the [MIT License](LICENSE).
