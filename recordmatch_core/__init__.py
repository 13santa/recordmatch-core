"""Conservative, explainable record validation and matching."""
from .core import (
    Rule, Issue, Decision, DuplicateGroup, normalize_text, normalize_number,
    text_similarity, validate, compare, rank, deduplicate, fingerprint,
    verify_evidence,
)
__version__ = "0.2.0"
__all__ = [
    "Rule", "Issue", "Decision", "DuplicateGroup", "normalize_text",
    "normalize_number", "text_similarity", "validate", "compare", "rank",
    "deduplicate", "fingerprint", "verify_evidence",
]
