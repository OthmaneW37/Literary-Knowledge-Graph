"""Fine-tune a small multilingual cross-encoder on literary relevance labels.

    python training/train_reranker.py data/training/synthetic.jsonl data/training/curated_literary_qa.jsonl \
        --output models/reranker --epochs 3

Books are split before pairs are built (training/splits.py) and the books of
the benchmark (data/annotations/work_manifest.json) are refused outright.

The training loop is plain PyTorch. In sentence-transformers >= 4,
`CrossEncoder.fit` runs the Hugging Face Trainer and needs `datasets` and
`accelerate`; `old_fit` avoids them but is deprecated. Thirty lines of loop do
the same work with only torch and transformers.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import statistics
import time
from pathlib import Path
try:
    from .splits import grouped_split
    from .build_dataset import validate_records
except ImportError:
    from splits import grouped_split
    from build_dataset import validate_records

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_MANIFEST = ROOT / "data/annotations/work_manifest.json"
SEED = 37
LATENCY_CANDIDATES = 20  # RERANKER_CANDIDATES, the pool the engine scores for each question


# Benchmark isolation -----------------------------------------------------------
def benchmark_work_ids(manifest: Path = BENCHMARK_MANIFEST) -> set[str]:
    """Every identifier a benchmark book can have, including `gutenberg_<number>`.

    The benchmark calls its books "metamorphosis" and "the_trial"; the training
    downloader would call the same texts "gutenberg_5200" and "gutenberg_7849".
    A missing manifest raises: a guard that cannot read its list must not pass.
    """
    identifiers = set()
    for row in json.loads(Path(manifest).read_text(encoding="utf-8")):
        identifiers.add(row["work_id"])
        if number := re.search(r"gutenberg\.org/(?:ebooks|files|cache/epub)/(\d+)", row.get("source_url", "")):
            identifiers.add(f"gutenberg_{number[1]}")
    return identifiers


def refuse_benchmark_works(work_ids, where: str, manifest: Path = BENCHMARK_MANIFEST) -> None:
    leaked = sorted(set(work_ids) & benchmark_work_ids(manifest))
    if leaked:
        raise SystemExit(f"Fuite du banc d’essai : {', '.join(leaked)} ({where}). Ces livres servent à l’évaluation "
                         "(data/annotations/work_manifest.json) et ne doivent jamais servir à l’entraînement.")


def refuse_benchmark_records(records, manifest: Path = BENCHMARK_MANIFEST) -> None:
    """Fail if any training record names a benchmark book, by work, group or source passage."""
    named = set()
    for row in records:
        named.update(str(row[key]) for key in ("work_id", "group_id", "document_id") if row.get(key))
        # chunk ids look like "<work_id>_ch01_p003"
        named.update(re.sub(r"_ch\d+_p\d+$", "", str(source)) for source in row.get("source_ids") or [])
    refuse_benchmark_works(named, "jeu d’entraînement", manifest)


# Evaluation ----------------------------------------------------------------------
def raw_scores(model, pairs):
    """Logits: a saturated sigmoid would turn different scores into ties."""
    from torch.nn import Identity
    return [float(score) for score in model.predict(pairs, activation_fn=Identity(), show_progress_bar=False)]


def ranking_metrics(model, rows):
    """Rank each question's positive among its hard negatives (held-out books).

    Each row has few candidates (1 positive + 3 negatives): only the first
    place and the reciprocal rank are informative.
    """
    hits1, reciprocal = 0, 0.0
    for row in rows:
        candidates = [row["positive"], *row["hard_negatives"]]
        scores = raw_scores(model, [(row["question"], text) for text in candidates])
        rank = 1 + sum(1 for score in scores[1:] if score > scores[0])
        hits1 += rank == 1
        reciprocal += 1 / rank
    count = max(len(rows), 1)
    return {"examples": len(rows), "hit_at_1": hits1 / count, "mrr": reciprocal / count}


def cpu_latency_ms(model, rows, queries: int = 15) -> float | None:
    """Median CPU time to score one question against LATENCY_CANDIDATES passages."""
    passages = list(dict.fromkeys(text for row in rows for text in [row["positive"], *row["hard_negatives"]]))
    if not passages:
        return None
    pool = [passages[i % len(passages)] for i in range(LATENCY_CANDIDATES)]
    model.to("cpu")
    timings = []
    for index in range(queries + 1):
        pairs = [(rows[index % len(rows)]["question"], text) for text in pool]
        started = time.perf_counter()
        raw_scores(model, pairs)
        timings.append(1000 * (time.perf_counter() - started))
    return round(statistics.median(timings[1:]), 1)  # the first call warms the model up


# Training ------------------------------------------------------------------------
def labelled_pairs(rows) -> list[tuple[str, str, float]]:
    pairs = []
    for row in rows:
        pairs.append((row["question"], row["positive"], 1.0))
        pairs.extend((row["question"], text, 0.0) for text in row["hard_negatives"])
    return pairs


def train_cross_encoder(model, pairs, *, epochs: int, batch_size: int, learning_rate: float,
                        weight_decay: float = 0.01, warmup_share: float = 0.1, seed: int = SEED) -> list[float]:
    """AdamW, linear warmup then decay, binary cross-entropy on the logits. Returns the mean loss per epoch."""
    import torch
    from torch.utils.data import DataLoader
    from transformers import get_linear_schedule_with_warmup

    loader = DataLoader(pairs, batch_size=batch_size, shuffle=True, collate_fn=list,
                        generator=torch.Generator().manual_seed(seed))
    undecayed = ("bias", "LayerNorm.weight", "layer_norm.weight")
    named = [(name, p) for name, p in model.named_parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW([
        {"params": [p for n, p in named if not n.endswith(undecayed)], "weight_decay": weight_decay},
        {"params": [p for n, p in named if n.endswith(undecayed)], "weight_decay": 0.0}], lr=learning_rate)
    steps = len(loader) * epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(steps * warmup_share), steps)
    loss_function = torch.nn.BCEWithLogitsLoss()
    device, history, started = model.device, [], time.perf_counter()
    for epoch in range(1, epochs + 1):
        model.train()  # predict() leaves the model in evaluation mode
        total = 0.0
        for step, batch in enumerate(loader, 1):
            features = {key: value.to(device) if hasattr(value, "to") else value
                        for key, value in model.preprocess([(q, text) for q, text, _ in batch]).items()}
            labels = torch.tensor([label for *_, label in batch], dtype=torch.float32, device=device)
            loss = loss_function(model(features)["scores"].view(-1).float(), labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            total += loss.item()
            if step % 25 == 0 or step == len(loader):
                print(f"  époque {epoch}/{epochs}, lot {step}/{len(loader)}, perte {total / step:.4f}, "
                      f"{time.perf_counter() - started:.0f} s", flush=True)
        history.append(round(total / len(loader), 5))
    model.eval()
    return history


def log_mlflow(report: dict, args) -> None:
    """Optional: MLFLOW_ENABLED=true and MLFLOW_TRACKING_URI (needs `pip install mlflow`)."""
    if os.getenv("MLFLOW_ENABLED", "false").casefold() not in {"1", "true", "yes"}:
        return
    try:
        import mlflow
    except ImportError:
        print("MLflow non installé : run non journalisé.")
        return
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "file:./mlruns"))
    mlflow.set_experiment("narrativelens-reranker")
    with mlflow.start_run():
        mlflow.log_params({"base_model": args.base_model, "epochs": args.epochs, "batch_size": args.batch_size,
                           "learning_rate": args.learning_rate, "examples": report["examples"], "seed": SEED})
        for name in ("base", "trained"):
            for key, value in report["held_out_test"][name].items():
                if key != "examples":
                    mlflow.log_metric(f"test_{name}_{key}", value)
        mlflow.log_metric("validation_accuracy", report["validation_accuracy"])
        if report["ms_per_query"] is not None:
            mlflow.log_metric("ms_per_query", report["ms_per_query"])
        mlflow.log_artifact(str(args.output / "training_report.json"))


def main():
    parser = argparse.ArgumentParser(description="Fine-tune a small cross-encoder on literary relevance labels.")
    parser.add_argument("dataset", type=Path, nargs="+",
                        help="JSONL from build_dataset.py, generate_synthetic.py or curated_examples.py")
    parser.add_argument("--base-model", default="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
    parser.add_argument("--output", type=Path, default=Path("models/reranker"))
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--max-length", type=int, default=384)
    args = parser.parse_args()

    records = [json.loads(line) for path in args.dataset
               for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    refuse_benchmark_records(records)
    if len(records) < 2:
        raise SystemExit("Fournissez au moins deux exemples réels pour entraîner et valider le modèle.")
    partitions, assignments = grouped_split(validate_records(records))
    try:
        import torch
        from sentence_transformers import CrossEncoder
    except ImportError as exc:
        raise SystemExit("Installez les outils ML avec : python -m pip install -e '.[training]'") from exc

    train_pairs, validation_pairs = labelled_pairs(partitions["train"]), labelled_pairs(partitions["validation"])
    random.seed(SEED)
    torch.manual_seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    model = CrossEncoder(args.base_model, num_labels=1, max_length=args.max_length, device=device,
                         model_kwargs={"dtype": torch.float32})  # transformers 5 keeps the dtype of the file otherwise
    print(f"Mesure du modèle de base sur {len(partitions['test'])} questions de test…", flush=True)
    base_test = ranking_metrics(model, partitions["test"])
    started = time.perf_counter()
    losses = train_cross_encoder(model, train_pairs, epochs=args.epochs, batch_size=args.batch_size,
                                 learning_rate=args.learning_rate)
    training_seconds = time.perf_counter() - started
    args.output.mkdir(parents=True, exist_ok=True)
    model.save(str(args.output), create_model_card=False)

    # Everything measured below comes from the saved files, as the application will load them.
    trained = CrossEncoder(str(args.output), max_length=args.max_length, device=device)
    scores = raw_scores(trained, [(question, text) for question, text, _ in validation_pairs])
    # A logit of 0 is a probability of 0.5.
    accuracy = sum((score >= 0) == (label >= 0.5) for score, (*_, label) in zip(scores, validation_pairs)) / len(scores)
    trained_test = ranking_metrics(trained, partitions["test"])
    latency = cpu_latency_ms(trained, partitions["test"])

    reviewers: dict[str, int] = {}
    for row in records:
        if row.get("reviewed_by"):
            reviewers[row["reviewed_by"]] = reviewers.get(row["reviewed_by"], 0) + 1
    report = {"base_model": args.base_model, "trained_model": args.output.as_posix(), "examples": len(records),
              "synthetic_examples": sum(1 for r in records if r.get("generated_by")),
              "reviewed_examples": sum(reviewers.values()), "reviewed_by": reviewers,
              "dataset_books": sorted({str(r.get("work_id") or r.get("group_id") or r.get("document_id")) for r in records}),
              "datasets": [path.name for path in args.dataset],
              "training_pairs": len(train_pairs), "validation_pairs": len(validation_pairs),
              "validation_accuracy": accuracy, "seed": SEED, "epochs": args.epochs, "batch_size": args.batch_size,
              "learning_rate": args.learning_rate, "max_length": args.max_length, "epoch_losses": losses,
              "device": device, "training_seconds": round(training_seconds), "split_groups": assignments,
              "held_out_test_examples": len(partitions["test"]), "test_used_for_training": False,
              "held_out_test": {"base": base_test, "trained": trained_test},
              "ms_per_query": latency,
              "ms_per_query_definition": f"Temps CPU médian pour noter {LATENCY_CANDIDATES} passages candidats pour une "
                                         f"question ({torch.get_num_threads()} threads, après un appel de chauffe).",
              "benchmark_books_excluded": sorted(benchmark_work_ids())}
    (args.output / "held_out_test.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in partitions["test"]), encoding="utf-8")
    (args.output / "training_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "split_groups"}, indent=2, ensure_ascii=False))
    log_mlflow(report, args)


if __name__ == "__main__":
    main()
