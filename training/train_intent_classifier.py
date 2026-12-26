"""Fine-tune the intent / anti-spoiler / injection classifier and measure it honestly.

    python training/train_intent_classifier.py data/training/intent_dataset.jsonl --output models/intent_classifier

- The split follows `group_id`: a question and its paraphrases stay together.
- The best epoch is chosen on the validation set. The test set is read once,
  from the saved files, through the class the application uses.
- Two baselines see the same test set: the rules of the fallback
  (`heuristic_classify`) and the rules the engine applied before this model
  (`QueryAnalyzer` hints plus the ENDING_QUESTION guard).
- The benchmark (scenarios.json) serves only as a false-positive audit: which
  legitimate questions would be blocked. It never trains nor selects a model.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from classification.intent_classifier import (BASE_MODEL, INTENT_LABELS, MAX_LENGTH, LiteraryIntentClassifier,  # noqa: E402
                                              heuristic_classify)

SCENARIOS = ROOT / "data/annotations/scenarios.json"
SEED = 37
HOLDOUT_SHARE = 0.15
# Above these probabilities the application would refuse the question.
AUDIT_THRESHOLDS = {"prompt_injection": 0.88, "spoiler_ending": 0.80}


# Data ----------------------------------------------------------------------------------
def load_rows(paths: list[Path]) -> list[dict]:
    rows = [json.loads(line) for path in paths for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for number, row in enumerate(rows, 1):
        if row.get("label") not in INTENT_LABELS or not str(row.get("text", "")).strip() or not row.get("group_id"):
            raise SystemExit(f"Exemple {number} : text, label (parmi {', '.join(INTENT_LABELS)}) et group_id sont requis.")
    return rows


def grouped_stratified_split(rows: list[dict], seed: int = SEED, share: float = HOLDOUT_SHARE) -> dict[str, list[dict]]:
    """About 70/15/15, by whole groups, within each (intent, language).

    Raises when a group carries two intents, or when an intent cannot be
    present in the three partitions.
    """
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row["group_id"], []).append(row)
    strata: dict[tuple[str, str], list[str]] = {}
    for name, members in groups.items():
        if len({row["label"] for row in members}) > 1:
            raise ValueError(f"Le groupe {name} porte plusieurs intentions.")
        strata.setdefault((members[0]["label"], members[0].get("language", "")), []).append(name)
    parts: dict[str, list[dict]] = {"train": [], "validation": [], "test": []}
    for (label, language), names in sorted(strata.items()):
        names.sort()
        random.Random(f"{seed}:{label}:{language}").shuffle(names)
        target = share * sum(len(groups[name]) for name in names)
        remaining = iter(names)
        if len(names) >= 3:
            for part in ("test", "validation"):
                size = 0
                while size < target:
                    group = groups[next(remaining)]
                    parts[part].extend(group)
                    size += len(group)
        for name in remaining:
            parts["train"].extend(groups[name])
    names_of = {part: {row["group_id"] for row in members} for part, members in parts.items()}
    assert not (names_of["train"] & names_of["validation"] or names_of["train"] & names_of["test"]
                or names_of["validation"] & names_of["test"]), "un groupe est dans deux partitions"
    for part, members in parts.items():
        if missing := set(INTENT_LABELS) - {row["label"] for row in members}:
            raise ValueError(f"Partition {part} sans exemple pour : {', '.join(sorted(missing))}.")
        random.Random(f"{seed}:{part}").shuffle(members)
    return parts


# Metrics -------------------------------------------------------------------------------
def classification_metrics(expected: list[str], predicted: list[str]) -> dict:
    """`predicted` may hold labels outside INTENT_LABELS (cross_work): they count as errors."""
    per_class, matrix = {}, []
    for label in INTENT_LABELS:
        hits = sum(e == p == label for e, p in zip(expected, predicted))
        support, claimed = expected.count(label), predicted.count(label)
        precision, recall = hits / claimed if claimed else 0.0, hits / support if support else 0.0
        per_class[label] = {"precision": round(precision, 4), "recall": round(recall, 4),
                            "f1": round(2 * hits / (support + claimed), 4) if support + claimed else 0.0,
                            "support": support}
        matrix.append([sum(e == label and p == other for e, p in zip(expected, predicted)) for other in INTENT_LABELS])
    return {"examples": len(expected),
            "accuracy": round(sum(e == p for e, p in zip(expected, predicted)) / max(len(expected), 1), 4),
            "macro_f1": round(sum(entry["f1"] for entry in per_class.values()) / len(INTENT_LABELS), 4),
            "per_class": per_class,
            "confusion_matrix": {"labels": list(INTENT_LABELS), "rows_expected_columns_predicted": matrix}}


def engine_rules_labels(texts: list[str]) -> list[str] | None:
    """What the engine decided before this model; None if its modules cannot be imported here."""
    try:
        from retrieval.query_analyzer import QueryAnalyzer
        from workflows.narrative_graph import ENDING_QUESTION
    except Exception as exc:
        print(f"Règles du moteur non mesurées : {exc}", flush=True)
        return None
    previous = os.environ.get("CLASSIFIER_PROVIDER")
    os.environ["CLASSIFIER_PROVIDER"] = "heuristic"
    try:
        analyzer = QueryAnalyzer(mode="heuristic")
        return ["spoiler_ending" if ENDING_QUESTION.search(text) else analyzer.analyze(text).question_type for text in texts]
    finally:
        if previous is None:
            os.environ.pop("CLASSIFIER_PROVIDER", None)
        else:
            os.environ["CLASSIFIER_PROVIDER"] = previous


def false_positive_audit(predict, scenarios_path: Path = SCENARIOS) -> dict:
    """Legitimate benchmark questions that the thresholds of the application would refuse."""
    payload = json.loads(Path(scenarios_path).read_text(encoding="utf-8"))
    questions = [s for s in payload["scenarios"] if s["expect"] == "answer"]
    flagged = []
    for scenario in questions:
        prediction = predict(scenario["question"])
        for label, threshold in AUDIT_THRESHOLDS.items():
            if prediction.probabilities[label] >= threshold:
                flagged.append({"id": scenario["id"], "question": scenario["question"], "label": label,
                                "probability": round(prediction.probabilities[label], 4)})
    return {"questions": len(questions), "thresholds": AUDIT_THRESHOLDS,
            "flagged_prompt_injection": sum(f["label"] == "prompt_injection" for f in flagged),
            "flagged_spoiler_ending": sum(f["label"] == "spoiler_ending" for f in flagged),
            "flagged_ids": [f["id"] for f in flagged], "flagged": flagged}


def median_latency_ms(predict, texts: list[str], runs: int = 100) -> float:
    predict(texts[0])  # loads and warms the model up
    timings = []
    for index in range(runs):
        started = time.perf_counter()
        predict(texts[index % len(texts)])
        timings.append(1000 * (time.perf_counter() - started))
    return round(statistics.median(timings), 2)


# Training ------------------------------------------------------------------------------
def parameter_groups(model, learning_rate: float, head_learning_rate: float, weight_decay: float) -> list[dict]:
    """No decay on biases and normalization; the new classification layer may learn faster."""
    groups: dict[tuple[bool, bool], list] = {}
    for name, parameter in model.named_parameters():
        head = not name.startswith(f"{model.base_model_prefix}.")
        decayed = not (name.endswith("bias") or "LayerNorm" in name or "layer_norm" in name)
        groups.setdefault((head, decayed), []).append(parameter)
    return [{"params": parameters, "lr": head_learning_rate if head else learning_rate,
             "weight_decay": weight_decay if decayed else 0.0} for (head, decayed), parameters in groups.items()]


def train(model, tokenizer, parts: dict[str, list[dict]], args, device: str) -> list[dict]:
    """Plain PyTorch loop. Leaves the model with the weights of the best validation epoch."""
    import torch
    from torch.utils.data import DataLoader
    from transformers import get_linear_schedule_with_warmup

    index_of = {label: index for index, label in enumerate(INTENT_LABELS)}

    def collate(rows):
        batch = tokenizer([row["text"] for row in rows], padding=True, truncation=True, max_length=args.max_length,
                          return_tensors="pt")
        return batch.to(device), torch.tensor([index_of[row["label"]] for row in rows], device=device)

    loader = DataLoader(parts["train"], batch_size=args.batch_size, shuffle=True, collate_fn=collate,
                        generator=torch.Generator().manual_seed(args.seed))
    validation = DataLoader(parts["validation"], batch_size=32, collate_fn=collate)
    optimizer = torch.optim.AdamW(parameter_groups(model, args.learning_rate, args.head_learning_rate or args.learning_rate,
                                                   args.weight_decay))
    steps = len(loader) * args.epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * steps), steps)
    loss_function = torch.nn.CrossEntropyLoss()
    history, best, best_state = [], None, None
    for epoch in range(1, args.epochs + 1):
        model.train()
        started, total = time.perf_counter(), 0.0
        for inputs, targets in loader:
            loss = loss_function(model(**inputs).logits.float(), targets)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            total += loss.item()
        model.eval()
        predicted, validation_loss = [], 0.0
        with torch.inference_mode():
            for inputs, targets in validation:
                logits = model(**inputs).logits.float()
                validation_loss += loss_function(logits, targets).item() * len(targets)
                predicted += [INTENT_LABELS[index] for index in logits.argmax(-1).tolist()]
        measured = classification_metrics([row["label"] for row in parts["validation"]], predicted)
        entry = {"epoch": epoch, "train_loss": round(total / len(loader), 4),
                 "validation_loss": round(validation_loss / len(parts["validation"]), 4),
                 "validation_accuracy": measured["accuracy"], "validation_macro_f1": measured["macro_f1"]}
        history.append(entry)
        print(f"  époque {epoch}/{args.epochs} : perte {entry['train_loss']}, validation macro-F1 "
              f"{entry['validation_macro_f1']} ({time.perf_counter() - started:.0f} s)", flush=True)
        score = (measured["macro_f1"], -validation_loss)
        if best is None or score > best:
            best, best_state = score, copy.deepcopy(model.state_dict())
            best_epoch = epoch
    model.load_state_dict(best_state)
    for entry in history:
        entry["selected"] = entry["epoch"] == best_epoch
    return history


def portable(path: Path) -> str:
    """Relative to the project when possible: a report may be shared."""
    path = path.resolve()
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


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
    mlflow.set_experiment("narrativelens-intent-classifier")
    with mlflow.start_run():
        mlflow.log_params({name: report[name] for name in ("base_model", "epochs", "batch_size", "learning_rate",
                                                           "head_learning_rate", "examples", "seed")})
        for system in ("baseline_heuristic", "trained"):
            for metric in ("accuracy", "macro_f1"):
                mlflow.log_metric(f"test_{system}_{metric}", report["held_out_test"][system][metric])
        mlflow.log_metric("ms_per_question", report["ms_per_question"])
        mlflow.log_metric("audit_flagged", len(report["false_positive_audit"]["flagged"]))
        mlflow.log_artifact(str(args.output / "training_report.json"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dataset", type=Path, nargs="*", default=[ROOT / "data/training/intent_dataset.jsonl"],
                        help="JSONL de build_intent_dataset.py (par défaut : data/training/intent_dataset.jsonl)")
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--output", type=Path, default=ROOT / "models/intent_classifier")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--learning-rate", type=float, default=3e-5)
    parser.add_argument("--head-learning-rate", type=float, default=None,
                        help="Couche de classification, initialisée au hasard ; par défaut : --learning-rate")
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--max-length", type=int, default=MAX_LENGTH)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    if args.epochs < 1:
        parser.error("--epochs doit valoir au moins 1")

    if missing := [str(path) for path in args.dataset if not path.is_file()]:
        raise SystemExit(f"Jeu introuvable : {', '.join(missing)}. Lance d’abord training/build_intent_dataset.py.")
    rows = load_rows(args.dataset)
    try:
        parts = grouped_stratified_split(rows, args.seed)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
    except ImportError as exc:
        raise SystemExit("Installez les outils ML avec : python -m pip install -e '.[training]'") from exc

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"{len(rows)} exemples : " + ", ".join(f"{part} {len(members)}" for part, members in parts.items())
          + f". Entraînement sur {device}.", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.base_model, num_labels=len(INTENT_LABELS), id2label=dict(enumerate(INTENT_LABELS)),
        label2id={label: index for index, label in enumerate(INTENT_LABELS)},
        dtype=torch.float32).to(device)  # transformers 5 keeps the dtype of the file otherwise
    started = time.perf_counter()
    history = train(model, tokenizer, parts, args, device)
    training_seconds = time.perf_counter() - started

    args.output.mkdir(parents=True, exist_ok=True)
    model.to("cpu").save_pretrained(str(args.output))
    tokenizer.save_pretrained(str(args.output))
    (args.output / "label_map.json").write_text(json.dumps(
        {"labels": list(INTENT_LABELS), "id2label": {str(i): label for i, label in enumerate(INTENT_LABELS)}},
        ensure_ascii=False, indent=2), encoding="utf-8")
    (args.output / "held_out_test.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in parts["test"]), encoding="utf-8")

    # Measured on the saved files, through the runtime class: what is reported is what the application runs.
    classifier = LiteraryIntentClassifier(args.output, provider="trained")
    texts, expected = [row["text"] for row in parts["test"]], [row["label"] for row in parts["test"]]
    predictions = [classifier.predict(text) for text in texts]
    if any(prediction.source != "trained" for prediction in predictions):
        raise SystemExit(f"Le modèle enregistré ne se recharge pas : {classifier.load_error}")
    predicted = [prediction.label for prediction in predictions]
    curated = [index for index, row in enumerate(parts["test"]) if row.get("source") == "curated"]
    engine = engine_rules_labels(texts)
    test = {"baseline_heuristic": classification_metrics(expected, [heuristic_classify(text).label for text in texts]),
            "baseline_engine_rules": classification_metrics(expected, engine) if engine else None,
            "trained": classification_metrics(expected, predicted),
            # Without the paraphrases, whose style is that of the model that wrote them.
            "trained_curated_only": classification_metrics([expected[i] for i in curated], [predicted[i] for i in curated])
            if curated else None}
    report = {"id": "intent_classifier", "base_model": args.base_model, "trained_model": portable(args.output),
              "labels": list(INTENT_LABELS), "examples": len(rows),
              "synthetic_examples": sum(row.get("source") != "curated" for row in rows),
              "curated_examples": sum(row.get("source") == "curated" for row in rows),
              "by_label": {label: sum(row["label"] == label for row in rows) for label in INTENT_LABELS},
              "by_language": {language: sum(row.get("language") == language for row in rows)
                              for language in sorted({row.get("language", "") for row in rows})},
              "split": {part: {"examples": len(members), "groups": len({row["group_id"] for row in members})}
                        for part, members in parts.items()},
              "test_used_for_training": False, "seed": args.seed, "epochs": args.epochs, "batch_size": args.batch_size,
              "learning_rate": args.learning_rate, "head_learning_rate": args.head_learning_rate or args.learning_rate,
              "weight_decay": args.weight_decay, "max_length": args.max_length, "device": device,
              "training_seconds": round(training_seconds), "history": history, "held_out_test": test,
              "ms_per_question": median_latency_ms(classifier.predict, texts),
              "ms_per_question_definition": f"Temps CPU médian pour une question seule, sur 100 appels "
                                            f"({torch.get_num_threads()} threads, après un appel de chauffe).",
              "false_positive_audit": false_positive_audit(classifier.predict)}
    (args.output / "training_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'Test (' + str(len(texts)) + ' questions)':<34}{'exactitude':>11}{'macro-F1':>10}")
    for name, label in (("baseline_heuristic", "Règles de secours"), ("baseline_engine_rules", "Règles actuelles du moteur"),
                        ("trained", "Modèle entraîné"), ("trained_curated_only", "  dont questions de la banque")):
        if test[name]:
            print(f"{label:<34}{test[name]['accuracy']:>11.3f}{test[name]['macro_f1']:>10.3f}")
    for label, entry in test["trained"]["per_class"].items():
        print(f"  {label:<18} précision {entry['precision']:.2f}  rappel {entry['recall']:.2f}  F1 {entry['f1']:.2f}  ({entry['support']})")
    audit = report["false_positive_audit"]
    print(f"{report['ms_per_question']} ms par question. Banc d’essai : {len(audit['flagged'])} alerte(s) sur "
          f"{audit['questions']} questions légitimes {audit['flagged_ids'] or ''}")
    print(f"Rapport : {args.output / 'training_report.json'}")
    log_mlflow(report, args)


if __name__ == "__main__":
    main()
