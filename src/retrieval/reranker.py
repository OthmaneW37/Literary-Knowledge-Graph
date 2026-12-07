from __future__ import annotations

from rag.local_index import tokenize
from rag.models import Passage


def diversify(passages: list[Passage], top_k: int) -> list[Passage]:
    """Greedy diversity reranking: avoid spending context on overlapping chunks.

    This is a deterministic post-fusion step, not a neural cross-encoder.
    Rank relevance remains dominant; near duplicates receive a penalty.
    """
    remaining = list(enumerate(passages))
    selected = []
    selected_terms = []
    while remaining and len(selected) < top_k:
        def score(item):
            rank, passage = item
            terms = set(tokenize(passage.text))
            similarity = max((len(terms & other) / max(len(terms | other), 1) for other in selected_terms), default=0)
            return 1 / (rank + 1) - (0.75 if similarity > 0.8 else 0)
        best = max(remaining, key=score)
        remaining.remove(best)
        selected.append(best[1])
        selected_terms.append(set(tokenize(best[1].text)))
    return selected


def balance_works(passages: list[Passage], top_k: int, work_ids: list[str] | None) -> list[Passage]:
    """Keep the ranking, but give each selected book its best passage first.

    A comparison between books needs evidence from each of them; a single
    reranker score would otherwise fill the context with the wordier book.
    """
    present = list(dict.fromkeys(p.work_id for p in passages))
    wanted = [w for w in (work_ids or []) if w in present]
    if len(wanted) < 2:
        return passages[:top_k]
    firsts = [next(p for p in passages if p.work_id == work) for work in wanted][:top_k]
    chosen = {id(p) for p in firsts}
    rest = [p for p in passages if id(p) not in chosen]
    selected = firsts + rest[:top_k - len(firsts)]
    order = {id(p): i for i, p in enumerate(passages)}
    return sorted(selected, key=lambda p: order[id(p)])
