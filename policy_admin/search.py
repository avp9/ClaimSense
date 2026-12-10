"""Keyword clause search. Replace `search` with pgvector retrieval later (D-009).

The caller passes only the clauses of one policy, so results cannot come from another.
"""
import math
import re

STOPWORDS = frozenset(
    "a an and any are as at be by do does for from if in is it its not of on or our that the "
    "this to was we what when which will with you your".split())


def _terms(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    # crude singular form, so "drivers" matches "driver"
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in words if w not in STOPWORDS]


def search(query: str, clauses: list, top_k: int) -> list[tuple[object, float]]:
    """Rank by matched query words; rarer words count more and heading matches count double."""
    wanted = set(_terms(query))
    documents = [(c, set(_terms(c.heading)), set(_terms(c.text))) for c in clauses]
    weight = {term: math.log(1 + len(documents) /
                             (1 + sum(term in head | body for _, head, body in documents)))
              for term in wanted}
    scored = []
    for clause, head, body in documents:
        score = sum(weight[t] * (2 if t in head else 1) for t in wanted if t in head | body)
        if score > 0:
            scored.append((clause, round(score, 4)))
    scored.sort(key=lambda item: (-item[1], item[0].clause_id))
    return scored[:top_k]
