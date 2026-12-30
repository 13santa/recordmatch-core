import unittest
import random
from recordmatch_core import (
    Rule, normalize_text, normalize_number, text_similarity, validate,
    compare, rank, deduplicate, fingerprint, verify_evidence
)


class NormalizationTests(unittest.TestCase):
    def test_unicode_full_width_and_case(self):
        self.assertEqual(normalize_text(" ＢＬＵＥ – Notebook  "), "blue notebook")
    def test_unicode_marks_preserved(self):
        self.assertNotEqual(normalize_text("कला"), normalize_text("कल"))
    def test_unicode_composition(self):
        self.assertEqual(normalize_text("Cafe\u0301"), normalize_text("Café"))
    def test_non_text_not_coerced(self):
        self.assertEqual(normalize_text(42), "")
    def test_number_zero(self):
        self.assertEqual(normalize_number("0"), 0)
        self.assertEqual(normalize_number(-0.0), 0)
    def test_invalid_numbers(self):
        for value in (True, False, [], None, "", "NaN", "inf", float("nan"), "2,000", 10**1000):
            with self.subTest(value=str(value)[:10]):
                self.assertIsNone(normalize_number(value))
    def test_similarity_symmetric(self):
        self.assertEqual(text_similarity("notebook blue", "blue notebooks"),
                         text_similarity("blue notebooks", "notebook blue"))
    def test_similarity_empty(self):
        self.assertEqual(text_similarity("", ""), 0)
    def test_exact(self):
        self.assertEqual(text_similarity("A B C", "a-b-c"), 1)


class RulesTests(unittest.TestCase):
    def setUp(self):
        self.rules = [
            Rule("type", hard=True),
            Rule("name", mode="fuzzy", weight=2),
            Rule("count", kind="number", mode="tolerance", absolute=2, hard=True),
        ]
        self.query = {"type": "tool", "name": "Blue notebook", "count": 50}
    def test_rule_config(self):
        for kwargs in ({"field": ""}, {"field": "x", "kind": "anything"},
                       {"field": "x", "mode": "bad"}, {"field": "x", "weight": 0},
                       {"field": "x", "weight": float("inf")},
                       {"field": "x", "threshold": 0},
                       {"field": "x", "absolute": -1},
                       {"field": "x", "kind": "number", "mode": "fuzzy"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Rule(**kwargs)
    def test_duplicate_rule_rejected(self):
        with self.assertRaises(ValueError):
            compare({}, {}, [Rule("a"), Rule("a")])
    def test_empty_rules(self):
        with self.assertRaises(ValueError):
            validate({}, [])
    def test_full_match(self):
        self.assertEqual(compare(self.query, self.query, self.rules).status, "match")
    def test_hard_conflict_never_ranks(self):
        candidate = dict(self.query, type="other")
        d = compare(self.query, candidate, self.rules, minimum_score=0)
        self.assertEqual(d.status, "reject")
        self.assertEqual(rank(self.query, [candidate], self.rules, minimum_score=0), ())
    def test_review_if_required_missing(self):
        candidate = dict(self.query)
        del candidate["count"]
        d = compare(self.query, candidate, self.rules)
        self.assertEqual(d.status, "review")
        self.assertEqual(d.coverage, .75)
        self.assertEqual(d.score, .75)
    def test_invalid_required(self):
        d = compare(self.query, dict(self.query, count="NaN"), self.rules)
        self.assertEqual(d.status, "review")
        self.assertIn("right_invalid", [i.code for i in d.reasons])
    def test_reject_supersedes_review(self):
        d = compare(self.query, {"type": "other"}, self.rules)
        self.assertEqual(d.status, "reject")
    def test_optional_partial(self):
        rules = [Rule("a"), Rule("b", required=False)]
        d = compare({"a": "x"}, {"a": "x"}, rules, minimum_score=.5, minimum_coverage=.5)
        self.assertEqual((d.status, d.score, d.coverage), ("match", .5, .5))
    def test_absent_all_cannot_match(self):
        d = compare({}, {}, [Rule("a", required=False)], minimum_score=0, minimum_coverage=0)
        self.assertEqual(d.status, "review")
    def test_optional_invalid_reviews(self):
        d = compare({"a":"x"}, {"a":"x","b":"NaN"}, [Rule("a"),Rule("b",kind="number",required=False)],minimum_score=.5,minimum_coverage=.5)
        self.assertEqual(d.status,"review")
    def test_number_tolerance_boundary(self):
        self.assertEqual(compare(self.query, dict(self.query,count=52),self.rules).status,"match")
        self.assertEqual(compare(self.query, dict(self.query,count=52.001),self.rules).status,"reject")
    def test_numeric_overflow_no_false_match(self):
        r = [Rule("n",kind="number",mode="tolerance",ratio=1.1,hard=True)]
        self.assertEqual(compare({"n":1.7e308},{"n":-1.7e308},r).status,"reject")
    def test_boolean_false_is_value(self):
        self.assertEqual(compare({"yes":False},{"yes":False},[Rule("yes",kind="boolean")]).status,"match")
    def test_value_not_echoed(self):
        d = compare({"type":"secret-x"}, {"type":"secret-y"}, [Rule("type",hard=True)])
        self.assertNotIn("secret", repr(d))
    def test_no_mutation(self):
        q = self.query.copy()
        compare(q,self.query,self.rules)
        self.assertEqual(q,self.query)
    def test_rank_stable(self):
        rows=[dict(self.query) for _ in range(50)]
        self.assertEqual([i for i,_ in rank(self.query,iter(rows),self.rules,limit=4)],[0,1,2,3])
    def test_rank_zero_limit(self):
        self.assertEqual(rank(self.query,[],self.rules,limit=0),())
    def test_rank_review_opt_in(self):
        rows=[{"type":"tool"},self.query]
        self.assertEqual([i for i,_ in rank(self.query,rows,self.rules)],[1])
        self.assertEqual([i for i,_ in rank(self.query,rows,self.rules,include_review=True)],[1,0])
    def test_rank_equivalent_full_sort(self):
        rng=random.Random(42)
        rows=[dict(self.query,count=rng.randrange(45,56)) for _ in range(500)]
        ref=[(i,compare(self.query,row,self.rules)) for i,row in enumerate(rows)]
        ref=sorted((x for x in ref if x[1].status=="match"),key=lambda x:(-x[1].score,x[0]))[:23]
        self.assertEqual(list(rank(self.query,iter(rows),self.rules,limit=23)),ref)
    def test_group_bridge_prevention(self):
        r=[Rule("count",kind="number",mode="tolerance",absolute=1,hard=True)]
        records=[{"count":1},{"count":2},{"count":3}]
        self.assertEqual([g.indices for g in deduplicate(records,r)],[(0,1),(2,)])
    def test_group_missing_not_merge(self):
        self.assertEqual([g.indices for g in deduplicate([{},{}],[Rule("x")])],[(0,),(1,)])
    def test_fingerprint_stable(self):
        r=[Rule("a"),Rule("b",kind="number")]
        self.assertEqual(fingerprint({"a":"HELLO","b":-0.0},r),
                         fingerprint({"b":"0","a":"hello"},list(reversed(r))))
    def test_fingerprint_missing(self):
        self.assertIsNone(fingerprint({},self.rules))
    def test_span_equality(self):
        self.assertTrue(verify_evidence("Color: BLUE",7,11,"blue",Rule("color")))
        self.assertFalse(verify_evidence("Color: BLUE",7,11,"red",Rule("color")))
    def test_span_bounds(self):
        self.assertFalse(verify_evidence("abc",-1,2,"a",Rule("x")))
        self.assertFalse(verify_evidence("abc",1,20,"bc",Rule("x")))
    def test_span_number(self):
        self.assertTrue(verify_evidence("Count: 12",7,9,12,Rule("count",kind="number")))
    def test_bounds(self):
        with self.assertRaises(ValueError):
            compare(self.query,self.query,self.rules,minimum_score=1.1)
        with self.assertRaises(ValueError):
            rank(self.query,[],self.rules,limit=-1)


if __name__=="__main__":
    unittest.main()
