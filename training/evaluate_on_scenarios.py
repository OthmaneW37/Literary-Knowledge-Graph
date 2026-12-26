"""Compare rerankers inside the engine's own retrieval path, on the benchmark.

Each system answers the annotated scenarios that have a reference passage
(facts, characters, comparisons...): the passages the engine would hand to the
model (top 4) are checked for the reference quote. The training books are
disjoint from the benchmark corpus, so the trained model has never seen these
questions or passages.

    python training/evaluate_on_scenarios.py --systems diversify,cross_encoder,trained
    python training/evaluate_on_scenarios.py --backend local --expansion   # + search probes by the model

The backend only writes the search probes of --expansion. It is the local
Ollama model unless LLM_API_KEY is set (or --backend says otherwise). Search
embeddings are always computed locally.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

LABELS = {"diversify": "Diversification (défaut)", "cross_encoder": "Cross-encoder de base",
          "trained": "Cross-encoder fine-tuné"}


class FallbackRecorder(logging.Handler):
    """The engine falls back quietly when an embedding or a reranker fails; a measurement must not."""

    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        # The query expander reports its failures at INFO level.
        if record.levelno >= logging.WARNING or "unavailable" in message:
            self.messages.append(message)


def resolve_backend(requested: str | None) -> str:
    """The explicit choice, else the API when a key is configured, else the local model."""
    has_key = bool(os.getenv("LLM_API_KEY", "").strip())
    if requested == "api" and not has_key:
        raise SystemExit("LLM_API_KEY manquant (fichier .env) : utilise --backend local.")
    return requested or ("api" if has_key else "local")


def check_embeddings(assistant) -> str | None:
    """Embed once before measuring. Returns the model, or None when vector search is switched off."""
    semantic = getattr(assistant.hybrid_retriever, "semantic", None)
    if semantic is None:
        return None
    try:
        semantic.retrieve("test", top_k=1)
    except Exception as exc:
        raise SystemExit(f"Les embeddings locaux ne répondent pas ({exc}). Lance Ollama et installe le modèle : "
                         f"ollama pull {semantic.model}. Pour mesurer BM25 seul : --lexical-only.") from exc
    return semantic.model


def evaluate(system: str, scenarios, top_k: int, expansion: bool, reranker_path: str, lexical_only: bool = False) -> dict:
    os.environ["RERANKER_PROVIDER"] = system
    os.environ["RERANKER_PATH"] = reranker_path
    os.environ["RAG_LLM_RERANK"] = "false"
    os.environ["RAG_QUERY_EXPANSION"] = "true" if expansion else "false"
    from evaluation.scenarios import normalize
    from rag.engine import LiteraryAssistant

    assistant = LiteraryAssistant()
    if lexical_only:
        assistant.hybrid_retriever.semantic = None
    embeddings = check_embeddings(assistant)
    recorder = FallbackRecorder()
    logger = logging.getLogger("retrieval")
    level = logger.level
    logger.addHandler(recorder)
    logger.setLevel(logging.INFO)
    try:
        # Loads the reranker, so that ms_per_question measures questions only.
        assistant.retrieve(scenarios[0].question, work_ids=scenarios[0].work_ids or None, top_k=top_k)
        rows, started = [], time.perf_counter()
        for scenario in scenarios:
            passages = assistant.retrieve(scenario.question, work_ids=scenario.work_ids or None,
                                          top_k=top_k, max_chapter=scenario.max_chapter)
            quotes = [(g.work_id, normalize(g.contains)) for g in scenario.gold]
            rank = next((i for i, p in enumerate(passages, 1)
                         if any(p.work_id == w and q in normalize(p.text) for w, q in quotes)), None)
            rows.append({"scenario_id": scenario.id, "category": scenario.category, "rank": rank})
        elapsed = time.perf_counter() - started
    finally:
        logger.removeHandler(recorder)
        logger.setLevel(level)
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
        "embedding_model": embeddings,
        "fallbacks": recorder.messages,
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--systems", default="diversify,cross_encoder,trained")
    parser.add_argument("--reranker-path", default=str(ROOT / "models/reranker"))
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--expansion", action="store_true")
    parser.add_argument("--lexical-only", action="store_true", help="BM25 sans embeddings (sans Ollama)")
    parser.add_argument("--backend", choices=["local", "api"], default=None,
                        help="Modèle de --expansion ; par défaut : api si LLM_API_KEY est défini, sinon local")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data/library/evaluation")
    args = parser.parse_args()

    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    backend = resolve_backend(args.backend)
    systems = [system.strip() for system in args.systems.split(",") if system.strip()]
    if unknown := [system for system in systems if system not in LABELS]:
        raise SystemExit(f"Système inconnu : {', '.join(unknown)}. Choix : {', '.join(LABELS)}.")
    if "trained" in systems and not (Path(args.reranker_path) / "config.json").is_file():
        raise SystemExit(f"Aucun modèle entraîné dans {args.reranker_path} : lance d’abord training/train_reranker.py.")
    if backend == "api":
        from llm.api_provider import current_backend
        current_backend.set("api")
    from evaluation.scenarios import load_scenarios
    scenarios = [s for s in load_scenarios(ROOT / "data/annotations/scenarios.json")
                 if s.gold and s.expect == "answer" and not s.image]

    results = [evaluate(system, scenarios, args.top_k, args.expansion, args.reranker_path, args.lexical_only)
               for system in systems]
    k = args.top_k
    print(f"\n{len(scenarios)} scénarios avec passage de référence, top {k}"
          f"{f', reformulation par le modèle ({backend})' if args.expansion else ', recherche locale seule'}"
          f", embeddings : {results[0]['embedding_model'] or 'aucun (BM25 seul)'}")
    print(f"{'Système':<28} {'Trouvé@' + str(k):>9} {'Rang 1':>7} {'MRR':>6} {'ms/q':>6}  par catégorie")
    for r in results:
        print(f"{r['label']:<28} {r[f'hit_at_{k}']:>9.2f} {r['hit_at_1']:>7.2f} {r[f'mrr_at_{k}']:>6.2f} "
              f"{r['ms_per_question']:>6}  {r['by_category']}")
        if r["fallbacks"]:
            print(f"  ATTENTION : {len(r['fallbacks'])} replis pendant la mesure, résultat non représentatif. "
                  f"Premier : {r['fallbacks'][0]}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = args.output_dir / f"reranker-scenarios-{stamp}.json"
    path.write_text(json.dumps({"top_k": k, "expansion": args.expansion, "backend": backend, "results": results},
                               ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Résultats : {path}")


if __name__ == "__main__":
    main()
