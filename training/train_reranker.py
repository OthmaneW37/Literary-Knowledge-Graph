from __future__ import annotations

import argparse
import json
import os
import random
import time
from pathlib import Path
try:
    from .splits import grouped_split
    from .build_dataset import validate_records
except ImportError:
    from splits import grouped_split
    from build_dataset import validate_records


def ranking_metrics(model, rows):
    """Rank each question's positive among its hard negatives (held-out books).

    Each row has few candidates (1 positive + 3 negatives): only the first
    place and the reciprocal rank are informative.
    """
    hits1, reciprocal = 0, 0.0
    for row in rows:
        candidates = [row["positive"], *row["hard_negatives"]]
        scores = model.predict([(row["question"], text) for text in candidates], show_progress_bar=False)
        rank = 1 + sum(1 for score in scores[1:] if float(score) > float(scores[0]))
        hits1 += rank == 1
        reciprocal += 1 / rank
    count = max(len(rows), 1)
    return {"examples": len(rows), "hit_at_1": hits1 / count, "mrr": reciprocal / count}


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
                           "learning_rate": args.learning_rate, "examples": report["examples"], "seed": 37})
        for name in ("base", "trained"):
            for key, value in report["held_out_test"][name].items():
                if key != "examples":
                    mlflow.log_metric(f"test_{name}_{key}", value)
        mlflow.log_metric("validation_accuracy", report["validation_accuracy"])
        mlflow.log_artifact(str(args.output / "training_report.json"))


def main():
    parser = argparse.ArgumentParser(description="Fine-tune a small cross-encoder on literary relevance labels.")
    parser.add_argument("dataset", type=Path, nargs="+", help="JSONL from build_dataset.py or generate_synthetic.py")
    parser.add_argument("--base-model", default="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
    parser.add_argument("--output", type=Path, default=Path("models/reranker"))
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--max-length", type=int, default=384)
    args = parser.parse_args()
    try:
        import torch
        from torch.utils.data import DataLoader
        from sentence_transformers import CrossEncoder, InputExample
    except ImportError as exc:
        raise SystemExit("Installez les outils ML avec : python -m pip install -e '.[training]'") from exc

    records = [json.loads(line) for path in args.dataset
               for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(records) < 2:
        raise SystemExit("Fournissez au moins deux exemples réels pour entraîner et valider le modèle.")
    partitions, assignments = grouped_split(validate_records(records))

    def pairs(rows):
        result = []
        for row in rows:
            result.append(InputExample(texts=[row['question'], row['positive']], label=1.0))
            result.extend(InputExample(texts=[row['question'], text], label=0.0) for text in row['hard_negatives'])
        return result
    train_examples, validation_examples = pairs(partitions['train']), pairs(partitions['validation'])
    random.seed(37)
    torch.manual_seed(37)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    base = CrossEncoder(args.base_model, num_labels=1, max_length=args.max_length, device=device)
    base_test = ranking_metrics(base, partitions['test'])
    del base

    model = CrossEncoder(args.base_model, num_labels=1, max_length=args.max_length, device=device)
    loader = DataLoader(train_examples, shuffle=True, batch_size=args.batch_size)
    args.output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    fit = getattr(model, "old_fit", None) or model.fit  # sentence-transformers >= 4 keeps the v3 API as old_fit
    fit(train_dataloader=loader, epochs=args.epochs, optimizer_params={"lr": args.learning_rate},
        loss_fct=torch.nn.BCEWithLogitsLoss(), show_progress_bar=True, warmup_steps=len(loader) // 10)
    training_seconds = time.perf_counter() - started
    model.save(str(args.output))

    scores = model.predict([(item.texts[0], item.texts[1]) for item in validation_examples], show_progress_bar=False)
    labels = [item.label for item in validation_examples]
    accuracy = sum((float(score) >= 0.5) == (label >= 0.5) for score, label in zip(scores, labels)) / len(labels)
    trained_test = ranking_metrics(model, partitions['test'])
    report = {"base_model": args.base_model, "trained_model": str(args.output), "examples": len(records),
              "training_pairs": len(train_examples), "validation_pairs": len(validation_examples),
              "validation_accuracy": accuracy, "seed": 37, "epochs": args.epochs, "device": device,
              "training_seconds": round(training_seconds), "split_groups": assignments,
              "held_out_test_examples": len(partitions['test']), "test_used_for_training": False,
              "held_out_test": {"base": base_test, "trained": trained_test},
              "synthetic_examples": sum(1 for r in records if r.get("generated_by")),
              "reviewed_examples": sum(1 for r in records if r.get("reviewed_by"))}
    (args.output / 'held_out_test.jsonl').write_text(''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in partitions['test']), encoding='utf-8')
    (args.output / "training_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "split_groups"}, indent=2, ensure_ascii=False))
    log_mlflow(report, args)


if __name__ == "__main__":
    main()
