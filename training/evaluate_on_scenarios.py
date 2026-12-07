"""Compare rerankers inside the engine's own retrieval path, on the benchmark.

Each system answers the annotated scenarios that have a reference passage
(facts, characters, comparisons...): the passages the engine would hand to the
model (top 4) are checked for the reference quote. The training books are
disjoint from the benchmark corpus, so the trained model has never seen these
questions or passages.

    python training/evaluate_on_scenarios.py --systems diversify,cross_encoder,trained
    python training/evaluate_on_scenarios.py --expansion   # + search probes by the model (API or local)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

LABELS = {"diversify": "Diversification (défaut)", "cross_encoder": "Cross-encoder de base",
          "trained": "Cross-encoder fine-tuné"}


def evaluate(system: str, scenarios, top_k: int, expansion: bool, reranker_path: str) -> dict:
    os.environ["RERANKER_PROVIDER"] = system
    os.environ["RERANKER_PATH"] = reranker_path
    os.environ["RAG_LLM_RERANK"] = "false"
    os.environ["RAG_QUERY_EXPANSION"] = "true" if expansion else "false"
    from evaluation.scenarios import normalize
    from rag.engine import LiteraryAssistant

    assistant = LiteraryAssistant()
    rows, started = [], time.perf_counter()
    for scenario in scenarios:
        passages = assistant.retrieve(scenario.question, work_ids=scenario.work_ids or None,
                                      top_k=top_k, max_chapter=scenario.max_chapter)
        quotes = [(g.work_id, normalize(g.contains)) for g in scenario.gold]
        rank = next((i for i, p in enumerate(passages, 1)
                     if any(p.work_id == w and q in normalize(p.text) for w, q in quotes)), None)
        rows.append({"scenario_id": scenario.id, "category": scenario.category, "rank": rank})
    elapsed = time.perf_counter() - started
    count = len(rows)
    by_category: dict[str, list[int]] = {}
    for row in rows:
        by_category.setdefault(row["category"], []).append(1 if row["rank"] else 0)
    return {
        "system": system, "label": LABELS.get(system, system), "scenarios": count,
        f"hit_at_{top_k}": sum(1 for r in rows if r["rank"]) / count,
        "hit_at_1": sum(1 for r in rows if r["rank"] == 1) / count,
        f"mrr_at_{top_k}": sum(1 / r["rank"] for r in rows if r["rank"]) / count,
        "by_category": {c: f"{sum(v)}/{len(v)}" for c, v in sorted(by_category.items())},
        "ms_per_question": round(1000 * elapsed / count),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--systems", default="diversify,cross_encoder,trained")
    parser.add_argument("--reranker-path", default=str(ROOT / "models/reranker"))
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--expansion", action="store_true")
    parser.add_argument("--backend", choices=["local", "api"], default="api")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data/library/evaluation")
    args = parser.parse_args()

    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    if args.backend == "api":
        from llm.api_provider import current_backend
        current_backend.set("api")
    from evaluation.scenarios import load_scenarios
    scenarios = [s for s in load_scenarios(ROOT / "data/annotations/scenarios.json")
                 if s.gold and s.expect == "answer" and not s.image]

    results = [evaluate(system, scenarios, args.top_k, args.expansion, args.reranker_path)
               for system in args.systems.split(",") if system]
    k = args.top_k
    print(f"\n{len(scenarios)} scénarios avec passage de référence, top {k}"
          f"{', reformulation par le modèle' if args.expansion else ', recherche locale seule'}")
    print(f"{'Système':<28} {'Trouvé@' + str(k):>9} {'Rang 1':>7} {'MRR':>6} {'ms/q':>6}  par catégorie")
    for r in results:
        print(f"{r['label']:<28} {r[f'hit_at_{k}']:>9.2f} {r['hit_at_1']:>7.2f} {r[f'mrr_at_{k}']:>6.2f} "
              f"{r['ms_per_question']:>6}  {r['by_category']}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = args.output_dir / f"reranker-scenarios-{stamp}.json"
    path.write_text(json.dumps({"top_k": k, "expansion": args.expansion, "results": results},
                               ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Résultats : {path}")


if __name__ == "__main__":
    main()
