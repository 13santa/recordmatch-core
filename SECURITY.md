# Security

This is alpha software, not an identity verification, authorization or fraud-detection system. Use it as one component of a larger validated workflow.

- Validate schema and impose request, record-count and time limits at the application boundary. Fuzzy operations may be expensive; duplicate grouping has quadratic worst-case behavior.
- Never expose input records, fingerprints or internal traces to unauthorized users. Fingerprints are not anonymization.
- Match decisions are not proof of identity. Require appropriate review before high-impact actions.
- Do not include private inputs when reporting issues. Once repository private vulnerability reporting is enabled, use that channel for security problems. Until then, contact the maintainer privately; do not post sensitive exploit details.
