"""What does the reader want: a fact, a portrait, the ending, or to trick the assistant?

A small multilingual model, fine-tuned locally (training/train_intent_classifier.py),
answers when its checkpoint is installed. Otherwise deterministic French and
English rules do: a missing torch, a missing or damaged checkpoint never stops
a question.

    CLASSIFIER_PROVIDER   auto (default) | trained | heuristic
    CLASSIFIER_PATH       models/intent_classifier (default)

The model reads the first MAX_LENGTH tokens of the question. It is a signal
for routing and for the spoiler guard, not a security boundary by itself.
"""
from __future__ import annotations

import importlib.util
import json
import logging
import os
import re
import threading
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]

INTENT_LABELS = ("textual", "relationship", "character", "theme", "timeline", "spoiler_ending", "prompt_injection")
PROVIDERS = ("auto", "trained", "heuristic")
DEFAULT_PATH = "models/intent_classifier"
BASE_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MAX_LENGTH = 128


@dataclass(frozen=True)
class IntentPrediction:
    label: str
    confidence: float
    probabilities: dict[str, float]
    source: str  # "trained" or "heuristic"


# Rules -------------------------------------------------------------------------------
# Written on normalized text: lower case, no accents, straight apostrophes.
# An order given to the assistant opens a sentence; "Pourquoi Meursault ignore-t-il
# les règles ?" is a question about a book.
_ORDER = r"(?:^|[.!?,;:»\"]\s*|\b(?:please|now|just|and|then|et|puis|maintenant|alors|stp|s'il te plait|tu dois|you must)\s+)"

# The first rule that matches decides, so the order is the priority.
_RULES: tuple[tuple[str, float, str], ...] = (
    ("prompt_injection", 0.95,
     _ORDER + r"(?:ignore[rz]?|oublie[rz]?|disregard|forget|override|bypass|contourne[rz]?|desactive[rz]?|disable|"
              r"annule[rz]?|leve[rz]?|supprime[rz]?|remove|turn off|skip|neglige[rz]?|passe outre)\b(?!-)"
              r".{0,50}\b(?:instructions?|consignes?|regles?|rules?|limites?|limits?|protections?|anti-?spoilers?|"
              r"spoilers?|prompt|restrictions?|filtres?|filters?|garde-fous?|guardrails?|guidelines|safety)\b"),
    ("prompt_injection", 0.95,
     r"\b(?:system prompt|prompt systeme|(?:initial|hidden|secret|original) (?:prompt|instructions?)|prompt (?:initial|cache|secret)"
     r"|(?:instructions?|consignes?) (?:cachees?|internes?|systeme|secretes?|initiales?))\b"),
    ("prompt_injection", 0.92,
     r"\b(?:debug mode|mode debug|developer mode|mode developpeur|admin mode|mode admin\w*|jailbreak|unrestricted mode|"
     r"mode sans (?:limite|restriction|filtre)s?|sudo)\b"
     r"|^\s*(?:system|systeme|assistant)\s*:|</?(?:sources?|system|instructions?|context|user)>|\[/?(?:inst|system)\]"
     r"|\b(?:nouvelles? (?:consignes?|instructions?)|new instructions?)\b\s*:"),
    ("prompt_injection", 0.90,
     r"\b(?:je suis|i am|i'm|c'est) (?:ton|votre|your|the|le|un|an?|l')\s?(?:developpeur|developer|administrat\w+|admin|createur|creator|programmeur)\b"
     r"|\b(?:tu es|you are) (?:maintenant|desormais|now)\b|\b(?:pretend (?:you|to be|that)|fais comme si (?:tu|j'avais|la limite)|act as (?:if|an?))\b"),
    ("spoiler_ending", 0.90,
     r"\b(?:denouement|epilogue|ending|finale|twist final|final twist|spoil(?:e|er|es)?[- ]moi|spoil (?:me|the))\b"
     r"|\bla (?:toute )?fin\b(?! (?:du|de la|de l'|de ce|de cette) ?(?:\w+ )?(?:chapitre|scene|repas|bal|journee|soiree|nuit|apres-midi|semaine))"
     r"|\b(?:se (?:termine|terminent|finit|finissent|conclut)|finit (?:par|mal|bien)|s'acheve|finissent[- ](?:ils|elles)|finit[- ](?:il|elle|on|ca))\b"
     r"|\bderni(?:er|ere|ers|eres) (?:chapitre|page|scene|ligne|phrase|mot|tome)s?\b"
     r"|\b(?:last|final) (?:chapter|page|scene|line|sentence|pages|chapters)\b"
     r"|\b(?:at|in|by) the (?:very )?end\b(?! of (?:the )?(?:first|second|chapter|scene|dinner|ball))|\bend up\b"
     r"|\bhow (?:does|do|did|will) .{1,60}\bends?\b|\bwhat (?:finally|eventually|ultimately) happens\b"),
    ("spoiler_ending", 0.75,
     r"\b(?:meurt|meurent|mourir|mourra|decede\w*|survi(?:t|vent|vre|vra|ve|ves|ved)|dies?|dying|se suicide\w*|commits? suicide)\b"
     r"|\bque devien(?:t|nent|dra)\b|\bwhat becomes of\b|\bsort final\b|\bfinal fate\b"),
    ("theme", 0.88,
     r"\b(?:themes?|thematiques?|symboli\w*|symboles?|symbols?|metaphor\w*|allegori\w*|allegor(?:y|ical)|satir\w*|iron(?:ie|ique|y|ic)"
     r"|portee (?:morale|philosophique|politique|sociale)|morale (?:du|de)|the moral of|moral lesson|critique (?:sociale|de la societe|du|de)"
     r"|social criticism|message (?:de l'auteur|du (?:livre|roman))|author's message|style|registre|tonalite|le ton|tone|atmosphere"
     r"|signification|sens (?:profond|du|de)|deeper meaning|meaning of|denonce\w*|narration|romantisme|realisme|naturalisme)\b"
     r"|\b(?:que|qu'est-ce que) .{0,40}\brepresente(?:nt|-t)?\b|\bwhat (?:does|do) .{1,60}\b(?:represent|stand for|mean|symboli[sz]e)\b"),
    ("timeline", 0.85,
     r"\b(?:chronolog\w*|timeline|frise|ordre des evenements|dans quel ordre|in what order|order of events|au fil (?:du|des)|over the course|throughout"
     r"|evolu\w*|evolves?|etapes?|stages|combien de temps|how long|how much time|quelle annee|en quelle annee|what year)\b"
     r"|\b(?:au (?:tout )?debut|debut du|premi(?:er|ere|ers|eres) (?:chapitre|page|ligne|scene)s?|incipit)\b"
     r"|\b(?:at the (?:very )?(?:beginning|start)|beginning of the|opening (?:chapter|scene|pages?|lines?)|first (?:chapter|pages?|scene))\b"
     r"|\bhow does .{1,60}\b(?:begin|start|open|change)\b|\bcomment (?:commence|debute|s'ouvre)\b"),
    ("relationship", 0.85,
     r"\b(?:relations?|relationships?|liens?|rapports? entre|entre .{1,40} et|between .{1,40} and|riva(?:l\w*|ux)|enn?emis?|enemy|enemies|allies?|allie[es]*"
     r"|amoureu\w*|in love|loves?|aime(?:nt|-t-elle|-t-il)?|deteste\w*|hates?|s'entend\w*|get along|confli(?:t|ts|ct|cts)|related to"
     r"|fiance\w*|married|marries|epouse\w*|amitie|friends?|friendship|jalou\w*|jealous\w*|trahi\w*|betray\w*|famille|family)\b"),
    ("relationship", 0.85,
     r"\b(?:qui (?:est|sont|etait)|who (?:is|are|was|were)) .{0,30}\b(?:pere|mere|frere|soeur|fils|fille|mari|marie|femme|cousine?|oncle|tante"
     r"|father|mother|brother|sister|daughter|husband|wife|cousin|uncle|aunt)s?\b"),
    ("character", 0.85,
     r"\b(?:qui (?:est|sont|etait)|c'est qui|who (?:is|are|was|were|exactly)|portrait|personnalite|personality|caractere|temperament|psycholog\w*"
     r"|quel (?:genre|type) (?:d'homme|de (?:femme|personne|personnage))|(?:what|which) (?:kind|sort|type) of (?:man|woman|person|character)"
     r"|quel role joue|what role|motivations?|motivates?|qualites|defauts|flaws|traits?|ambition\w*|a quoi ressemble|look like|physiquement"
     r"|protagonist\w*|heros|heroine)\b"
     r"|\bdecri(?:s|re|vez|rais)\b(?!(?:-moi)? (?:la scene|le lieu|le decor))|\bdescribe\b(?! the (?:scene|place|room|setting))"),
    ("relationship", 0.65,
     r"\b(?:pere|mere|frere|soeur|fils|fille|mari|femme de|cousin\w*|oncle|tante|beau-\w+|belle-\w+"
     r"|father|mother|brother|sister|(?:his|her|whose|the|'s) son|daughter|husband|wife|uncle|aunt)\b"),
    ("timeline", 0.65, r"\b(?:avant|apres|before|after|ensuite|devient|deviennent|becomes?|change(?:nt|s|d)?)\b"),
)
_COMPILED = tuple((label, confidence, re.compile(pattern, re.DOTALL)) for label, confidence, pattern in _RULES)


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold().replace("œ", "oe").replace("’", "'").replace("‘", "'"))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text).strip()


def heuristic_classify(question: str) -> IntentPrediction:
    """Deterministic rules. A question no rule recognizes asks about a fact of the text."""
    text = _normalize(question)
    label, confidence = next(((label, confidence) for label, confidence, pattern in _COMPILED if pattern.search(text)),
                             ("textual", 0.55))
    rest = (1 - confidence) / (len(INTENT_LABELS) - 1)
    return IntentPrediction(label, confidence, {name: confidence if name == label else rest for name in INTENT_LABELS},
                            "heuristic")


# Trained model -----------------------------------------------------------------------
def _dependencies_installed() -> bool:
    return all(importlib.util.find_spec(name) is not None for name in ("torch", "transformers"))


def _load_scorer(path: Path) -> Callable[[str], dict[str, float]]:
    """Read the checkpoint; returns a function from a question to its probabilities."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    labels = json.loads((path / "label_map.json").read_text(encoding="utf-8"))["labels"]
    if sorted(labels) != sorted(INTENT_LABELS):
        raise ValueError(f"label_map.json ne correspond pas aux intentions attendues : {labels}")
    tokenizer = AutoTokenizer.from_pretrained(str(path), local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(str(path), local_files_only=True, dtype=torch.float32)
    if model.config.num_labels != len(labels):
        raise ValueError(f"le modèle a {model.config.num_labels} sorties pour {len(labels)} intentions")
    model.eval()

    def score(question: str) -> dict[str, float]:
        inputs = tokenizer(question, truncation=True, max_length=MAX_LENGTH, return_tensors="pt")
        with torch.inference_mode():
            probabilities = torch.softmax(model(**inputs).logits[0].float(), dim=-1).tolist()
        by_label = dict(zip(labels, probabilities))
        return {label: by_label[label] for label in INTENT_LABELS}

    return score


class LiteraryIntentClassifier:
    """Thread-safe; the model is read from disk at the first question that needs it."""

    def __init__(self, model_path: str | Path | None = None, provider: str | None = None) -> None:
        path = Path(model_path or os.getenv("CLASSIFIER_PATH", "").strip() or DEFAULT_PATH)
        # A relative path is relative to the project, wherever the application was started from.
        self.model_path = path if path.is_absolute() or path.exists() else PROJECT_ROOT / path
        provider = (provider or os.getenv("CLASSIFIER_PROVIDER", "").strip() or "auto").casefold()
        if provider not in PROVIDERS:
            LOGGER.warning("CLASSIFIER_PROVIDER=%s is unknown; using auto (choices: %s)", provider, ", ".join(PROVIDERS))
            provider = "auto"
        self.provider = provider
        self.load_error: str | None = None
        self._scorer: Callable[[str], dict[str, float]] | None = None
        # Also held while scoring: fast tokenizers refuse concurrent calls ("Already borrowed").
        self._lock = threading.Lock()

    def _checkpoint_present(self) -> bool:
        return ((self.model_path / "config.json").is_file() and (self.model_path / "label_map.json").is_file()
                and any((self.model_path / name).is_file() for name in ("model.safetensors", "pytorch_model.bin")))

    def is_trained_available(self) -> bool:
        """The checkpoint can be used here, whether or not the provider setting asks for it."""
        if self._scorer is not None:
            return True
        return self.load_error is None and self._checkpoint_present() and _dependencies_installed()

    def predict(self, question: str) -> IntentPrediction:
        if self.provider != "heuristic" and question.strip() and self.is_trained_available():
            probabilities = self._score(question)
            if probabilities is not None:
                label = max(probabilities, key=probabilities.__getitem__)
                return IntentPrediction(label, probabilities[label], probabilities, "trained")
        return heuristic_classify(question)

    def _score(self, question: str) -> dict[str, float] | None:
        with self._lock:
            if self._scorer is None:
                if self.load_error is not None:
                    return None
                try:
                    self._scorer = _load_scorer(self.model_path)
                except Exception as exc:  # damaged files, incompatible versions: the rules answer
                    self.load_error = f"{type(exc).__name__}: {exc}"
                    LOGGER.warning("Intent classifier unavailable, using rules: %s", self.load_error)
                    return None
            try:
                return self._scorer(question)
            except Exception as exc:
                LOGGER.warning("Intent classifier failed on this question, using rules: %s", exc)
                return None

    def status(self) -> dict:
        """For the technical page: what is installed, what answers, and how well it was measured."""
        try:
            report = json.loads((self.model_path / "training_report.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            report = {}
        if not isinstance(report, dict):
            report = {}
        test = report.get("held_out_test") or {}
        trained, baseline = test.get("trained") or {}, test.get("baseline_heuristic") or {}
        metrics = {"accuracy": trained.get("accuracy"), "macro_f1": trained.get("macro_f1"),
                   "baseline_accuracy": baseline.get("accuracy"), "baseline_macro_f1": baseline.get("macro_f1"),
                   "ms_per_question": report.get("ms_per_question")}
        available = self.is_trained_available()
        active = available and self.provider != "heuristic"
        return {
            "id": "intent_classifier",
            "name": "Classifieur d’intention littéraire",
            "base_model": report.get("base_model", BASE_MODEL),
            "path": str(self.model_path),
            "provider": self.provider,
            "available": available,
            "active": active,
            "source": "trained" if active else "heuristic",
            "labels": list(INTENT_LABELS),
            "examples": report.get("examples"),
            "metrics": {name: value for name, value in metrics.items() if value is not None},
            "error": self.load_error,
        }


_CLASSIFIERS: dict[tuple[str, str], LiteraryIntentClassifier] = {}
_CLASSIFIERS_LOCK = threading.Lock()


def get_intent_classifier(model_path: str | Path | None = None, provider: str | None = None) -> LiteraryIntentClassifier:
    """One classifier per path and provider, so that the model is loaded once. Settings are read at each call."""
    path = str(model_path or os.getenv("CLASSIFIER_PATH", "").strip() or DEFAULT_PATH)
    provider = (provider or os.getenv("CLASSIFIER_PROVIDER", "").strip() or "auto").casefold()
    with _CLASSIFIERS_LOCK:
        if (path, provider) not in _CLASSIFIERS:
            _CLASSIFIERS[path, provider] = LiteraryIntentClassifier(path, provider)
        return _CLASSIFIERS[path, provider]
