import unittest
from decimal import Decimal, localcontext
from recordmatch_core import Rule, compare, normalize_number, fingerprint, verify_evidence, validate, text_similarity, rank, deduplicate

class ReleaseTests(unittest.TestCase):
    def test_large_adjacent_integers_not_equal(self):
        r = [Rule("n", kind="number", hard=True)]
        self.assertEqual(compare({"n":9007199254740992},{"n":9007199254740993},r).status,"reject")
    def test_long_decimal_not_rounded(self):
        r = [Rule("n", kind="number", hard=True)]
        self.assertEqual(compare({"n":"1.00000000000000001"},{"n":"1.00000000000000002"},r).status,"reject")
    def test_decimal_canonical(self):
        self.assertEqual(normalize_number("12.00"),Decimal("12"))
    def test_no_underflow(self):
        self.assertEqual(normalize_number("1e-324"),Decimal("1e-324"))
        self.assertIsNone(normalize_number("1e-999999"))
    def test_excessive_exponents(self):
        self.assertIsNone(normalize_number("1e999999"))
        self.assertIsNone(normalize_number("0."+"1"*100))
    def test_text_limit(self):
        self.assertEqual(validate({"x":"a"*1025},[Rule("x")])[0].code,"invalid")
    def test_fuzzy_token_limit(self):
        self.assertEqual(validate({"x":"a "*65},[Rule("x",mode="fuzzy")])[0].code,"invalid")
        self.assertEqual(text_similarity("a "*65,"a "*65),0)
    def test_literal_identifiers(self):
        r=[Rule("sku",mode="literal",hard=True)]
        self.assertEqual(compare({"sku":"A-10"},{"sku":"a 10"},r).status,"reject")
        self.assertEqual(compare({"sku":"A-10"},{"sku":"A-10"},r).status,"match")
    def test_literal_span(self):
        self.assertFalse(verify_evidence("ID: X-1",4,7,"x 1",Rule("id",mode="literal")))
    def test_decimal_absolute_boundary(self):
        r=[Rule("n",kind="number",mode="tolerance",absolute=.1,hard=True)]
        self.assertEqual(compare({"n":"0.1"},{"n":"0.2"},r).status,"match")
        self.assertEqual(compare({"n":"0.1"},{"n":"0.20000000000000000001"},r).status,"reject")
    def test_decimal_relative_boundary(self):
        r=[Rule("n",kind="number",mode="tolerance",ratio=.1,hard=True)]
        self.assertEqual(compare({"n":"100"},{"n":"110"},r).status,"match")
        self.assertEqual(compare({"n":"100"},{"n":"110.0001"},r).status,"reject")
    def test_context_isolation(self):
        with localcontext() as ctx:
            ctx.prec=2
            r=[Rule("n",kind="number",mode="tolerance",absolute=.01,hard=True)]
            self.assertEqual(compare({"n":"123.001"},{"n":"123.012"},r).status,"reject")
    def test_fingerprint_decimal_no_rounding(self):
        r=[Rule("n",kind="number")]
        self.assertEqual(fingerprint({"n":"100.00"},r),fingerprint({"n":"1e2"},r))
        self.assertNotEqual(fingerprint({"n":"9007199254740992"},r),fingerprint({"n":"9007199254740993"},r))
    def test_fingerprint_literal(self):
        self.assertNotEqual(fingerprint({"x":"X-1"},[Rule("x",mode="literal")]),fingerprint({"x":"x 1"},[Rule("x",mode="literal")]))
    def test_boolean_rule_settings(self):
        for k in ("hard","required"):
            with self.assertRaises(ValueError): Rule("x", **{k:"false"})
    def test_huge_weight(self):
        with self.assertRaises(ValueError): Rule("x",weight=10**1000)
    def test_invalid_rule_object(self):
        with self.assertRaises(ValueError): rank({},[],[object()])
    def test_hard_literal_refuses_bridge(self):
        records=[{"x":"X-1"},{"x":"x 1"},{"x":"X-1"}]
        self.assertEqual([g.indices for g in deduplicate(records,[Rule("x",mode="literal",hard=True)])],[(0,2),(1,)])
    def test_reason_no_raw_input(self):
        result=compare({"item":"invented private value"},{"item":"another value"},[Rule("item",hard=True)])
        self.assertFalse("invented" in repr(result) or "another" in repr(result))
    def test_rule_config_types(self):
        with self.assertRaises(ValueError): Rule("x",kind="number",mode="literal")

    def test_conservative_fuzzy_review(self):
        rules=[Rule("title",mode="fuzzy",review_on_fuzzy=True)]
        d=compare({"title":"steel clamp"},{"title":"steel lamp"},rules,minimum_score=0)
        self.assertEqual(d.status,"review")
        self.assertEqual(d.reasons[0].code,"fuzzy_requires_review")
    def test_conservative_exact_normalized_match(self):
        rules=[Rule("title",mode="fuzzy",review_on_fuzzy=True)]
        self.assertEqual(compare({"title":"Steel Clamp"},{"title":"steel clamp"},rules).status,"match")
    def test_conservative_hard_rejection(self):
        rules=[Rule("title",mode="fuzzy",hard=True,review_on_fuzzy=True)]
        self.assertEqual(compare({"title":"steel clamp"},{"title":"unrelated object"},rules).status,"reject")
    def test_conservative_not_available_for_numeric(self):
        with self.assertRaises(ValueError): Rule("n",kind="number",review_on_fuzzy=True)

    def test_soft_fuzzy_disagreement_still_reviews(self):
        rules=[Rule("id",weight=100),Rule("title",mode="fuzzy",review_on_fuzzy=True)]
        d=compare({"id":"invented","title":"steel clamp"},{"id":"invented","title":"unrelated"},rules)
        self.assertEqual(d.status,"review")
    def test_evidence_size_guard(self):
        self.assertFalse(verify_evidence("a"*1025,0,1025,"a"*1025,Rule("x")))
