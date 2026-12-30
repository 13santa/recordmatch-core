# Contributing

Start with a minimal, completely fictional reproduction of a bug or desired behavior. Never submit customer records, credentials or other confidential information. Explain the expected decisions and include a regression case.

1. Clone the repository (after publication) and use Python 3.10+.
2. Run `python -m unittest discover -s tests -v`.
3. Run `python -m examples.catalog_demo` and `python -m examples.rank_benchmark` if changing matching or ranking.
4. Keep the core dependency-free and avoid network I/O, raw input logging, or implicit personal-data collection.
5. For behavior changes, update the README and changelog. Include expected effects on false matches, missed matches and review workload.

Proposed changes should be reviewed against hard-conflict, ambiguity, numeric precision, Unicode and input-boundary tests. Do not merge changes solely on aggregate accuracy. A maintainer verifies the license and origin of contributed code before merging.
