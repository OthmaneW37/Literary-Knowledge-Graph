"""Reading report on a press proof or manuscript, for a bookshop or editorial team.

Each written section is an ordinary engine answer: its quotes are verified
word for word and its claims audited, exactly like a chat answer. Figures
(length, reading time, most present characters) are counted from the text
itself, never estimated by the model.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from storage.local import locked_path, read_json, write_json

from .overview import _mentions, main_characters

# Order is the order of the report. Questions are in French so that the
# report is written in French whatever the language of the manuscript.
SECTIONS: dict[str, dict[str, str]] = {
    "summary": {"title": "Résumé", "mode": "Summarize",
                "question": "Résume le livre : situation de départ, enjeux et principaux événements."},
    "characters": {"title": "Personnages et relations", "mode": "Ask",
                   "question": "Montre-moi les liens entre les personnages."},
    "themes": {"title": "Thèmes", "mode": "Themes",
               "question": "Quels sont les thèmes principaux de ce livre ?"},
    "style": {"title": "Voix et style", "mode": "Style",
              "question": "Comment décrire la voix narrative, le ton et le style d’écriture de ce livre ?"},
}
WORDS_PER_MINUTE = 250
_WORD = re.compile(r"[^\W_]+")
_SENTENCE_END = re.compile(r"[.!?…]+[\"'»”’)]*\s+")
# Speech between quotation marks (which may wrap over several lines but never
# cross a paragraph break), or a line opened by a dialogue dash.
_DIALOGUE = re.compile(
    r"“(?:[^”\n]|\n(?![ \t]*\n))*”|«(?:[^»\n]|\n(?![ \t]*\n))*»"
    r"|\"(?:[^\"\n]|\n(?![ \t]*\n))*\"|^[ \t]*[—–][^\n]*",
    re.MULTILINE,
)


def style_indicators(text: str) -> dict:
    """Two measurable traits of the writing: sentence length and share of dialogue."""
    words = len(_WORD.findall(text))
    sentences = [s for s in _SENTENCE_END.split(text) if _WORD.search(s)]
    spoken = sum(len(_WORD.findall(match.group(0))) for match in _DIALOGUE.finditer(text))
    return {
        "sentence_words": round(words / len(sentences), 1) if sentences else 0,
        "dialogue_share": round(100 * spoken / words) if words else 0,
    }


def manuscript_stats(passages: list, full_text: str | None = None, language: str = "") -> dict:
    """Length and cast of one work, counted from its text.

    Passages overlap at their edges, so the word count uses the cleaned full
    text when it is available.
    """
    words = len(_WORD.findall(full_text)) if full_text else sum(len(_WORD.findall(p.text)) for p in passages)
    chapters = sorted({int(p.chapter) for p in passages if str(p.chapter).isdigit()})
    cast = [{"name": name, "passages": sum(1 for p in passages if _mentions(name, p.text))}
            for name in main_characters(passages, limit=8)]
    return {
        **style_indicators(full_text or "\n".join(p.text for p in passages)),
        "words": words,
        "reading_minutes": max(1, round(words / WORDS_PER_MINUTE)) if words else 0,
        "chapters": len(chapters),
        "passages": len(passages),
        "language": language,
        "characters": sorted(cast, key=lambda item: -item["passages"]),
    }


class ReportStore:
    """One JSON report per work, regenerated section by section."""

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)

    def _path(self, work_id: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", work_id):
            raise ValueError("Identifiant de livre invalide.")
        return self.directory / f"{work_id}.json"

    def load(self, work_id: str) -> dict:
        record = read_json(self._path(work_id), {})
        sections = record.get("sections") if isinstance(record, dict) else None
        return {"sections": sections if isinstance(sections, dict) else {}}

    def save_section(self, work_id: str, key: str, section: dict) -> dict:
        if key not in SECTIONS:
            raise ValueError("Section inconnue.")
        path = self._path(work_id)
        with locked_path(path):
            record = self.load(work_id)
            record["sections"][key] = {**section, "generated_at": datetime.now(timezone.utc).isoformat()}
            write_json(path, {"work_id": work_id, **record})
            return record
