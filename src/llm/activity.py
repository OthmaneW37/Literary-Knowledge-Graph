"""Lets background indexing give the graphics card back while someone asks a question."""
from __future__ import annotations

import threading
from contextlib import contextmanager
from time import monotonic

_lock = threading.Lock()
_active = 0
_last_end = float("-inf")


@contextmanager
def answering():
    global _active, _last_end
    with _lock:
        _active += 1
    try:
        yield
    finally:
        with _lock:
            _active -= 1
            _last_end = monotonic()


def recently_answering(quiet_seconds: float) -> bool:
    with _lock:
        return _active > 0 or monotonic() - _last_end < quiet_seconds
