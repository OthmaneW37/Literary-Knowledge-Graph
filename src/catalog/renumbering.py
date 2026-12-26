"""Keep reading limits, notes and saved cards right after a book is re-cut.

Everything saved about a book points to a chapter number or a passage id. When
reindexing changes them, each old passage is found again by its own words.
Generated analyses (graph, report) are set aside as ".bak" and rebuilt on demand.
"""
from __future__ import annotations

import re
from pathlib import Path

from storage.local import locked_path, read_json, write_json

_GRAM = 8


def _words(text: str) -> list[str]:
    # The heading line carries the chapter number, which is what changed.
    return re.findall(r"[^\W_]+", re.sub(r"(?m)^Chapitre \d+ — .*$", "", text).casefold())


class Renumbering:
    def __init__(self, work_id: str, before: list[dict], after: list[dict]) -> None:
        self.work_id = work_id
        self.before = {chunk["chunk_id"]: chunk for chunk in before}
        self.changed = [(c["chunk_id"], c["text"]) for c in before] != [(c["chunk_id"], c["text"]) for c in after]
        self._places: dict[int, dict] = {}
        if self.changed:
            for chunk in after:
                words = _words(chunk["text"])
                for i in range(max(1, len(words) - _GRAM + 1)):
                    # The first occurrence wins: a repeated text never raises a reading limit.
                    self._places.setdefault(hash(tuple(words[i:i + _GRAM])), chunk)

    def locate(self, text: str) -> dict | None:
        words = _words(text)
        middle = max(0, (len(words) - _GRAM) // 2)
        for start in (middle, 0, max(0, len(words) - _GRAM)):
            if words and (found := self._places.get(hash(tuple(words[start:start + _GRAM])))):
                return found
        return None

    def chapter(self, old: int) -> int:
        """New number of an old chapter; 1, the safest limit, when it cannot be found."""
        first = next((c for c in self.before.values() if str(c["chapter"]) == str(old)), None)
        found = self.locate(first["text"]) if first else None
        return max(1, int(found["chapter"])) if found else 1

    def apply(self, library_dir: Path) -> None:
        if not self.changed:
            return
        for path in [library_dir / "reading_progress.json", *library_dir.glob("users/*/reading_progress.json")]:
            self._rewrite(path, self._progress)
        for path in library_dir.glob("users/*/annotations.json"):
            self._rewrite(path, self._annotations)
        self._rewrite(library_dir / "bookseller.json", self._bookseller)
        for path in [*library_dir.glob(f"graphs/{self.work_id}.*json"), library_dir / "reports" / f"{self.work_id}.json"]:
            if path.is_file():
                path.replace(path.with_name(path.name + ".bak"))

    @staticmethod
    def _rewrite(path: Path, change) -> None:
        if not path.is_file():
            return
        with locked_path(path):
            value = read_json(path, None)
            if change(value):
                write_json(path, value)

    def _progress(self, progress) -> bool:
        if not isinstance(progress, dict) or self.work_id not in progress:
            return False
        progress[self.work_id] = self.chapter(progress[self.work_id])
        return True

    def _annotations(self, records) -> bool:
        touched = False
        for record in records if isinstance(records, list) else []:
            if record.get("work_id") != self.work_id:
                continue
            record["chapter"] = self.chapter(record.get("chapter", 1))
            moved = [self.locate(self.before[item]["text"]) if item in self.before else None
                     for item in record.get("evidence_ids", [])]
            record["evidence_ids"] = list(dict.fromkeys(chunk["chunk_id"] for chunk in moved if chunk))
            touched = True
        return touched

    def _bookseller(self, records) -> bool:
        record = records.get(self.work_id) if isinstance(records, dict) else None
        if not isinstance(record, dict):
            return False
        if quote := record.get("selected_quote"):
            found = self.locate(str(quote.get("text", "")))
            record["selected_quote"] = {**quote, "chunk_id": found["chunk_id"], "chapter": found["chapter"]} if found else None
        record["interview"] = None
        return True
