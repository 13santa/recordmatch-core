"""Dependency-free record matching. No I/O, services, or telemetry."""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from decimal import Decimal, InvalidOperation, localcontext
from hashlib import sha256
from heapq import heappush, heapreplace
from math import isfinite
from numbers import Real
from typing import Iterable, Mapping, Sequence
import json
import unicodedata


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(c if c.isalnum() or unicodedata.category(c).startswith("M") else " " for c in text).split())


def normalize_text(value: object) -> str:
    """Unicode-aware text normalization; non-text values are not coerced."""
    if not isinstance(value, str) or len(value) > 1024:
        return ""
    normalized = _norm(value)
    return normalized if len(normalized) <= 1024 else ""


def normalize_number(value: object) -> Decimal | None:
    """Finite decimal with bounded size and exponent; no binary rounding of integers."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        return None
    try:
        if isinstance(value, int) and value.bit_length() > 1024:
            return None
        raw = str(value)
        if len(raw) > 256:
            return None
        number = Decimal(raw)
        if not number.is_finite():
            return None
        if number.is_zero():
            return Decimal(0)
        if len(number.as_tuple().digits) > 64 or not -324 <= number.adjusted() <= 308:
            return None
        return number
    except (ValueError, TypeError, OverflowError, InvalidOperation):
        return None


def _similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    aa, bb = set(a.split()), set(b.split())
    shared = aa & bb
    token_score = len(shared) / len(aa | bb)
    sequence_score = SequenceMatcher(None, a, b, autojunk=False).ratio()
    if len(aa) > 1 or len(bb) > 1:
        coverage = len(shared) / min(len(aa), len(bb))
        if not shared:
            approximate = max(
                (SequenceMatcher(None, x, y, autojunk=False).ratio()
                 for x in aa for y in bb), default=0.0)
            if approximate < 0.82:
                sequence_score = min(sequence_score, 0.55)
        elif coverage < 0.5 and sequence_score < 0.82:
            sequence_score = min(sequence_score, 0.55)
    return max(token_score, sequence_score)


def text_similarity(left: object, right: object) -> float:
    """Heuristic similarity, not a calibrated probability."""
    a, b = sorted((normalize_text(left), normalize_text(right)))
    if max(len(a), len(b)) > 1024 or max(len(a.split()), len(b.split())) > 64:
        return 0.0
    return _similarity(a, b)


@dataclass(frozen=True)
class Rule:
    field: str
    kind: str = "text"        # text, number, boolean
    mode: str = "exact"       # exact, literal, fuzzy, tolerance
    required: bool = True
    hard: bool = False
    weight: float = 1.0
    threshold: float = 0.85
    absolute: float = 0.0
    ratio: float = 0.0
    review_on_fuzzy: bool = False

    def __post_init__(self):
        if not isinstance(self.field, str) or not self.field.strip():
            raise ValueError("field must be a nonempty string")
        if self.kind not in {"text", "number", "boolean"}:
            raise ValueError("unknown kind")
        if self.mode not in {"exact", "literal", "fuzzy", "tolerance"}:
            raise ValueError("unknown mode")
        if self.mode in {"fuzzy", "literal"} and self.kind != "text":
            raise ValueError("fuzzy and literal modes require text")
        if self.mode == "tolerance" and self.kind != "number":
            raise ValueError("tolerance mode requires number")
        if any(type(flag) is not bool for flag in (self.required, self.hard, self.review_on_fuzzy)):
            raise ValueError("rule flags must be booleans")
        if self.review_on_fuzzy and self.mode != "fuzzy":
            raise ValueError("review_on_fuzzy requires fuzzy mode")
        for field in ("weight", "threshold", "absolute", "ratio"):
            n = getattr(self, field)
            try:
                if isinstance(n, bool) or not isinstance(n, Real) or not isfinite(n):
                    raise ValueError("numeric rule settings must be finite")
                object.__setattr__(self, field, float(n))
            except OverflowError as exc:
                raise ValueError("numeric rule settings must be finite") from exc
        if self.weight <= 0 or not 0 < self.threshold <= 1:
            raise ValueError("invalid weight or threshold")
        if self.absolute < 0 or self.ratio < 0:
            raise ValueError("negative tolerance")


@dataclass(frozen=True)
class Issue:
    field: str
    code: str


@dataclass(frozen=True)
class Decision:
    status: str              # match, review, reject
    score: float
    coverage: float
    reasons: tuple[Issue, ...]


@dataclass(frozen=True)
class DuplicateGroup:
    indices: tuple[int, ...]


def _check_rules(rules: Sequence[Rule]) -> tuple[Rule, ...]:
    result = tuple(rules)
    if not result or not all(isinstance(r, Rule) for r in result) or len({r.field for r in result}) != len(result):
        raise ValueError("rules must contain unique fields")
    if not isfinite(sum(r.weight for r in result)):
        raise ValueError("total rule weight must be finite")
    return result


def _value(record: Mapping, rule: Rule):
    raw = record.get(rule.field)
    if raw is None or isinstance(raw, str) and not raw.strip():
        return None, "missing"
    if rule.kind == "text":
        if not isinstance(raw, str) or len(raw) > 1024:
            return None, "invalid"
        if rule.mode == "literal":
            return raw, None
        n = normalize_text(raw)
        if len(n) > 1024 or (rule.mode == "fuzzy" and len(n.split()) > 64):
            return None, "invalid"
        return (n, None) if n else (None, "invalid")
    if rule.kind == "number":
        n = normalize_number(raw)
        return (n, None) if n is not None else (None, "invalid")
    return (raw, None) if type(raw) is bool else (None, "invalid")


def validate(record: Mapping, rules: Sequence[Rule]) -> tuple[Issue, ...]:
    """List missing required values or invalid supplied values without echoing data."""
    issues = []
    for r in _check_rules(rules):
        _, error = _value(record, r)
        if error == "invalid" or error == "missing" and (r.required or r.hard):
            issues.append(Issue(r.field, error))
    return tuple(issues)


def _field_score(a, b, rule: Rule) -> float:
    if rule.mode == "fuzzy":
        return _similarity(*sorted((a, b)))
    if rule.mode == "tolerance":
        # Use a fixed local context, independent of caller decimal settings.
        with localcontext() as ctx:
            ctx.prec = 800
            ctx.Emax, ctx.Emin = 999999, -999999
            difference = abs(a - b)
            bound = max(Decimal(str(rule.absolute)),
                        min(abs(a), abs(b)) * Decimal(str(rule.ratio)))
            return float(difference <= bound)
    return float(a == b)


def compare(left: Mapping, right: Mapping, rules: Sequence[Rule], *,
            minimum_score: float = .85, minimum_coverage: float = 1.0) -> Decision:
    """Hard conflicts reject. Missing required evidence requests review.

    Score is weighted agreement over the total rule weight, not over just
    fields that happened to be present. A missing field cannot inflate it.
    """
    rules = _check_rules(rules)
    if not 0 <= minimum_score <= 1 or not 0 <= minimum_coverage <= 1:
        raise ValueError("score and coverage must be within [0,1]")
    return _compare(left, right, rules, minimum_score, minimum_coverage)


def _compare(left, right, rules, minimum_score, minimum_coverage):
    total = sum(r.weight for r in rules)
    matched = observed = 0.0
    reasons = []
    reject = uncertain = False
    for r in rules:
        a, ae = _value(left, r)
        b, be = _value(right, r)
        if ae or be:
            for side, error in (("left", ae), ("right", be)):
                if error:
                    reasons.append(Issue(r.field, side + "_" + error))
            if r.required or r.hard or ae == "invalid" or be == "invalid":
                uncertain = True
            continue
        observed += r.weight
        s = _field_score(a, b, r)
        matched += r.weight * s
        if s < r.threshold:
            reasons.append(Issue(r.field, "hard_conflict" if r.hard else "disagreement"))
            reject |= r.hard
        if r.review_on_fuzzy and a != b:
            reasons.append(Issue(r.field, "fuzzy_requires_review"))
            uncertain = True
    score, coverage = min(1.0, matched / total), min(1.0, observed / total)
    if coverage < minimum_coverage:
        reasons.append(Issue("*", "insufficient_coverage"))
        uncertain = True
    if not observed:
        uncertain = True
        reasons.append(Issue("*", "no_comparable_values"))
    status = "reject" if reject else "review" if uncertain else (
        "match" if score >= minimum_score else "reject")
    return Decision(status, score, coverage, tuple(reasons))


def rank(query: Mapping, records: Iterable[Mapping], rules: Sequence[Rule], *,
         limit: int = 10, include_review: bool = False,
         minimum_score: float = .85, minimum_coverage: float = 1.0
         ) -> tuple[tuple[int, Decision], ...]:
    """Stable bounded top-K; rejected rows never appear. Inputs are not retained."""
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    rules = _check_rules(rules)
    if not 0 <= minimum_score <= 1 or not 0 <= minimum_coverage <= 1:
        raise ValueError("score and coverage must be within [0,1]")
    if not limit:
        return ()
    heap = []
    for i, record in enumerate(records):
        d = _compare(query, record, rules, minimum_score, minimum_coverage)
        if d.status == "reject" or d.status == "review" and not include_review:
            continue
        k = (d.status == "match", d.score, -i)
        entry = (k, i, d)
        if len(heap) < limit:
            heappush(heap, entry)
        elif k > heap[0][0]:
            heapreplace(heap, entry)
    return tuple((i, d) for _, i, d in sorted(heap, reverse=True))


def deduplicate(records: Sequence[Mapping], rules: Sequence[Rule], *,
                minimum_score: float = .95,
                minimum_coverage: float = 1.0) -> tuple[DuplicateGroup, ...]:
    """Deterministic complete-link grouping; no transitive bridge merges.

    Each candidate must match *every* member of its group. The function never
    deletes records. Worst-case work is quadratic; use caller-controlled
    blocking for large collections.
    """
    rules = _check_rules(rules)
    if not 0 <= minimum_score <= 1 or not 0 <= minimum_coverage <= 1:
        raise ValueError("score and coverage must be within [0,1]")
    groups: list[list[int]] = []
    for i, record in enumerate(records):
        for group in groups:
            if all(_compare(record, records[j], rules, minimum_score, minimum_coverage).status == "match"
                   for j in group):
                group.append(i)
                break
        else:
            groups.append([i])
    return tuple(DuplicateGroup(tuple(g)) for g in groups)


def fingerprint(record: Mapping, rules: Sequence[Rule]) -> str | None:
    """Hash the explicitly selected normalized fields; not anonymization."""
    values = []
    for r in _check_rules(rules):
        value, error = _value(record, r)
        if error:
            return None
        if isinstance(value, Decimal):
            # Decimal canonicalization without depending on caller context.
            if value.is_zero():
                value = "0"
            else:
                sign, digits, exp = value.as_tuple()
                digits = list(digits)
                while digits[-1] == 0:
                    digits.pop()
                    exp += 1
                value = ("-" if sign else "") + "".join(map(str, digits)) + "e" + str(exp)
        values.append((r.field, r.kind, value))
    encoded = json.dumps(sorted(values), ensure_ascii=False, separators=(",", ":"),
                         allow_nan=False).encode("utf-8")
    return sha256(encoded).hexdigest()


def verify_evidence(text: str, start: int, end: int, value: object, rule: Rule) -> bool:
    """Check a caller-provided text span in memory; do not store or disclose it.

    Literal normalized equality only, not semantic extraction or meaning.
    """
    if type(start) is not int or type(end) is not int or not isinstance(text, str):
        return False
    if not 0 <= start < end <= len(text) or end - start > 1024:
        return False
    if rule.kind == "boolean":
        return False
    a, ae = _value({rule.field: text[start:end]}, rule)
    b, be = _value({rule.field: value}, rule)
    return not ae and not be and a == b
