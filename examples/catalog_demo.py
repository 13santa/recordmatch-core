from recordmatch_core import Rule, compare, rank, deduplicate

rules = [Rule("category", hard=True), Rule("title", mode="fuzzy", weight=2),
         Rule("quantity", kind="number", mode="tolerance", absolute=2, hard=True)]
query = {"category": "stationery", "title": "Blue notebook", "quantity": 50}
records = [
    {"category": "stationery", "title": "Blue notebooks", "quantity": 49},
    {"category": "furniture", "title": "Blue notebook", "quantity": 50},
    {"category": "stationery", "title": "Blue notebook"},
    {"category": "stationery", "title": "Blue notebook", "quantity": 51},
]
for i, item in enumerate(records):
    print(i, compare(query, item, rules))
print("Candidates:", rank(query, records, rules, include_review=True))
print("Duplicate groups:", deduplicate([query, *records], rules))
