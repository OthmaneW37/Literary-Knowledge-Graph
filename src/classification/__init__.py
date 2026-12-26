"""Intent of a reader's question: local fine-tuned model, with a rule-based fallback."""
from .intent_classifier import (INTENT_LABELS, IntentPrediction, LiteraryIntentClassifier, get_intent_classifier,
                                heuristic_classify)

__all__ = ["INTENT_LABELS", "IntentPrediction", "LiteraryIntentClassifier", "get_intent_classifier",
           "heuristic_classify"]
