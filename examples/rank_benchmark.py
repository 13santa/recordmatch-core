"""Synthetic bounded-ranking verification, with no real data."""
from time import perf_counter
from random import Random
from recordmatch_core import Rule, compare, rank

rng = Random(2026)
q = {"category":"component", "name":"Blue fastener", "quantity":200}
rules = [Rule("category",hard=True),Rule("name",mode="fuzzy",weight=3),
         Rule("quantity",kind="number",mode="tolerance",absolute=5,hard=True)]
rows=[{"category":rng.choice(["component","material"]),
       "name":rng.choice(["Blue fastener","Blue fasteners","Yellow bearing"]),
       "quantity":rng.randint(180,220)} for _ in range(10000)]
start = perf_counter()
bounded = rank(q,iter(rows),rules,limit=20)
elapsed = perf_counter()-start
decisions = [(i,compare(q,row,rules)) for i,row in enumerate(rows)]
expected = tuple(sorted((x for x in decisions if x[1].status=="match"),
                        key=lambda x:(-x[1].score,x[0]))[:20])
assert bounded==expected
print(f"10,000 synthetic rows: exactly identical top 20 to full sort; {elapsed:.3f}s (environment-specific).")
