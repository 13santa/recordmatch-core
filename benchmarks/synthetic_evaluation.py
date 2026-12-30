"""Generated labelled pair evaluation, not an estimate of production accuracy.

Optional comparator: pip install rapidfuzz==4.0.1. No input files or network access.
Labels arise from the constructed cases rather than any matcher's score.
"""
from collections import Counter
from dataclasses import replace
from json import dumps
from random import Random
from statistics import median
from time import perf_counter
from recordmatch_core import Rule, compare, normalize_text, normalize_number

RULES = [Rule("family", hard=True), Rule("title", mode="fuzzy", hard=True, weight=4, threshold=.8),
         Rule("units", kind="number", mode="tolerance", absolute=2, hard=True)]
THRESHOLD = .85
STRICT_RULES = [replace(rule, review_on_fuzzy=True) if rule.mode == "fuzzy" else rule for rule in RULES]

def cases():
    rng = Random(25103)
    names = [
        ("ceramic mug", "ceramic jug"), ("steel clamp", "steel lamp"),
        ("paper notebook", "paper scrapbook"), ("glass bottle", "glass bowl"),
        ("wooden chair", "wooden chain"), ("cotton towel", "cotton twill"),
        ("rubber gasket", "rubber basket"), ("brass fitting", "brass filter"),
        ("plastic tray", "plastic crate"), ("copper cable", "copper table"),
    ]
    for i in range(100):
        name, similar = names[i % len(names)]
        color = rng.choice(["blue","green","red","yellow","white"])
        q = {"family":f"class-{i % 13}", "title":f"{color} {name}", "units":rng.randint(10,90)}
        title=q["title"]
        typo=title[:4]+title[5:]
        def with_changes(**kw): return dict(q,**kw)
        yield q, q.copy(), "match", "exact"
        yield q, with_changes(title=" ".join(reversed(title.split()))), "match", "reordered"
        yield q, with_changes(title=typo), "match", "typo"
        yield q, with_changes(title=title.upper(),units=q["units"]+2), "match", "format_and_tolerance"
        yield q, with_changes(family="other-category"), "reject", "hard_family_conflict"
        yield q, with_changes(units=q["units"]+3), "reject", "hard_quantity_conflict"
        yield q, with_changes(title=f"{color} {similar}"), "reject", "near_name_collision"
        yield q, with_changes(title="unrelated replacement item"), "reject", "unrelated_title"
        yield q, with_changes(units=None), "review", "missing_units"
        yield q, with_changes(title=None), "review", "missing_title"
        yield q, with_changes(units="invalid"), "review", "invalid_units"
        yield q, with_changes(family="other-category",units=None), "reject", "conflict_and_missing"

def exact(q,r):
    if any(r.get(k) is None for k in q):
        return "review"
    return "match" if all(q[k]==r[k] for k in q) else "reject"

def rapidfuzz_structured(q,r):
    from rapidfuzz.fuzz import ratio, token_sort_ratio
    a,b=normalize_text(q["family"]),normalize_text(r["family"])
    if a and b and a!=b: return "reject"
    x,y=normalize_number(q["units"]),normalize_number(r["units"])
    if x is not None and y is not None and abs(x-y)>2: return "reject"
    t,u=normalize_text(q["title"]),normalize_text(r["title"])
    s=max(ratio(t,u),token_sort_ratio(t,u))/100 if t and u else None
    if s is not None and s<.8: return "reject"
    if not a or not b or x is None or y is None or s is None: return "review"
    return "match" if (2+4*s)/6>=THRESHOLD else "reject"

def current(q,r):
    return compare(q,r,RULES,minimum_score=THRESHOLD).status

def conservative(q,r):
    return compare(q,r,STRICT_RULES,minimum_score=THRESHOLD).status

def evaluate(fn, rows):
    timings=[]
    for _ in range(5):
        start=perf_counter()
        predictions=[fn(q,r) for q,r,_,_ in rows]
        timings.append(perf_counter()-start)
    conf=Counter((expected,pred) for (_,_,expected,_),pred in zip(rows,predictions))
    by_case=Counter((case, expected==pred) for (_,_,expected,case),pred in zip(rows,predictions))
    tp=conf["match","match"]
    fp=sum(conf[k,"match"] for k in ("reject","review"))
    fn_count=sum(conf["match",k] for k in ("reject","review"))
    return {"num_pairs":len(rows),"correct":sum(conf[k,k] for k in ("match","reject","review")),
        "match_precision":round(tp/(tp+fp),5) if tp+fp else None,
        "match_recall":round(tp/(tp+fn_count),5) if tp+fn_count else None,
        "review_recall":round(conf["review","review"]/sum(conf["review",k] for k in ("match","reject","review")),5),
        "false_matches":fp,"missed_matches":fn_count,
        "per_case_correct":{k:by_case[k,True] for k in sorted({x[3] for x in rows})},
        "confusion":{a:{b:conf[a,b] for b in ("match","reject","review")} for a in ("match","reject","review")},
        "median_seconds":round(median(timings),6)}

if __name__=="__main__":
    rows=list(cases())
    results={"exact_raw":evaluate(exact,rows),"recordmatch":evaluate(current,rows),"recordmatch_conservative":evaluate(conservative,rows)}
    try:
        import rapidfuzz
    except ImportError:
        results["rapidfuzz_structured"]="not installed"
    else:
        results["rapidfuzz_version"]=rapidfuzz.__version__
        results["rapidfuzz_structured"]=evaluate(rapidfuzz_structured,rows)
    print(dumps(results,indent=2))
