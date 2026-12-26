from __future__ import annotations

from contextlib import contextmanager
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

_PATH_LOCKS_GUARD = threading.Lock()
_PATH_LOCKS: dict[str, threading.Lock] = {}


def _lock_key(path: str | Path) -> str:
    raw = os.path.abspath(os.fspath(path))
    if raw.startswith("\\\\?\\"):
        raw = raw[4:]
    return os.path.normcase(raw)


@contextmanager
def locked_path(path: str | Path):
    """Serialize read-modify-write operations on a local JSON file within the process."""
    key = _lock_key(path)
    with _PATH_LOCKS_GUARD:
        lock = _PATH_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _PATH_LOCKS[key] = lock
    with lock:
        yield


def read_json(path: Path, default):
    if not path.exists():
        return default
    last_exc: Exception | None = None
    for attempt in range(6):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except PermissionError as exc:
            last_exc = exc
            if attempt < 5:
                time.sleep(0.015 * (attempt + 1))
                continue
        except (OSError, ValueError) as exc:
            last_exc = exc
            break
    raise ValueError(f"Fichier local illisible : {path.name}. Restaurez-le depuis une sauvegarde.") from last_exc


def publish(temporary: Path, path: Path) -> None:
    """Atomic replace; Windows may briefly refuse it while another thread reads the file."""
    for attempt in range(6):
        try:
            temporary.replace(path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.015 * (attempt + 1))


def write_json(path: Path, value) -> None:
    """Publish a complete JSON document using an atomic same-directory replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        publish(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class ConversationStore:
    def __init__(self, directory: str | Path = "data/library/conversations") -> None:
        self.directory = Path(directory)

    def _path(self, conversation_id: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}", conversation_id):
            raise ValueError("Identifiant de discussion invalide.")
        return self.directory / f"{conversation_id}.json"

    def save(self, scope: str, messages: list[dict], conversation_id: str | None = None) -> str:
        conversation_id = conversation_id or uuid4().hex
        title = next((m["content"][:80] for m in messages if m.get("role") == "user"), "Nouvelle discussion")
        write_json(self._path(conversation_id), {
            "id": conversation_id, "scope": scope, "title": title,
            "updated_at": datetime.now(timezone.utc).isoformat(), "messages": messages,
        })
        return conversation_id

    def append(self, scope: str, new_messages: list[dict], conversation_id: str | None = None,
               history: list[dict] | None = None) -> str:
        """Add an exchange to a stored discussion without losing what came before.

        The client only sends the last few turns (role and text) as context for
        the model. The stored record is the source of truth: it keeps every
        earlier message with its citations. An unknown identifier, or one that
        belongs to another book or reading limit, starts a new discussion
        instead of overwriting the other one.
        """
        if conversation_id:
            try:
                path = self._path(conversation_id)
            except ValueError:
                conversation_id = None
            else:
                with locked_path(path):
                    previous: list[dict] = []
                    try:
                        previous = self.load(conversation_id, scope)
                    except ValueError:
                        conversation_id = None
                    return self.save(scope, (previous or list(history or [])) + new_messages, conversation_id)
        return self.save(scope, list(history or []) + new_messages, None)

    def list(self, scope: str) -> list[dict]:
        results = []
        for path in self.directory.glob("*.json"):
            try:
                record = read_json(path, {})
                if record.get("scope") == scope:
                    results.append(record)
            except ValueError:
                continue
        return sorted(results, key=lambda item: item.get("updated_at", ""), reverse=True)

    def load(self, conversation_id: str, scope: str) -> list[dict]:
        record = read_json(self._path(conversation_id), {})
        if record.get("scope") != scope:
            raise ValueError("Cette discussion appartient à un autre livre ou niveau de lecture.")
        return record.get("messages", [])

    def archive(self, conversation_id: str) -> None:
        source = self._path(conversation_id)
        destination = self.directory / "archive" / source.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.exists():
            source.replace(destination)
