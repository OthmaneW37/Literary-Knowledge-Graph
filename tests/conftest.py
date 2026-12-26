"""The reader's own library is off limits: tests work in a temporary folder."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for directory in (ROOT, ROOT / "src"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

_PROTECTED = tuple(os.path.normcase(ROOT / "data" / name) for name in ("library", "raw", "processed"))
_CHANGES = {"os.rename": 2, "os.remove": 1, "os.mkdir": 1, "os.rmdir": 1, "os.truncate": 1, "shutil.rmtree": 1}


def _refuse_real_data(event, args):
    if event == "open":
        paths = args[:1] if args[2] and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT) else ()
    else:
        paths = args[:_CHANGES.get(event, 0)]
    for path in paths:
        if isinstance(path, (str, bytes, os.PathLike)):
            full = os.path.normcase(os.path.abspath(os.fsdecode(path)))
            if any(full == folder or full.startswith(folder + os.sep) for folder in _PROTECTED):
                raise PermissionError(f"A test tried to change the real library: {full}")


# Last line of defence, whatever the code path or the thread.
sys.addaudithook(_refuse_real_data)


@pytest.fixture(autouse=True)
def isolated_library(tmp_path_factory, monkeypatch):
    """Point every store of the application at an empty temporary project."""
    from app import api
    from catalog import LibraryImporter
    from mcp_server.annotations import AnnotationService
    from rag.report import ReportStore
    from storage.local import ConversationStore

    root = tmp_path_factory.mktemp("project")
    library = LibraryImporter(root / "data")
    monkeypatch.setenv("CLASSIFIER_PROVIDER", "heuristic")
    monkeypatch.setenv("RERANKER_PROVIDER", "diversify")
    monkeypatch.setattr(api, "PROJECT_ROOT", root)
    monkeypatch.setattr(api, "library", library)
    monkeypatch.setattr(api.opener, "library", library)
    monkeypatch.setattr(api, "conversations", ConversationStore(root / "data/library/conversations"))
    monkeypatch.setattr(api, "progress_path", root / "data/library/reading_progress.json")
    monkeypatch.setattr(api, "reports", ReportStore(root / "data/library/reports"))
    monkeypatch.setattr(api, "annotation_service", AnnotationService(root / "data", "test-secret"))
    monkeypatch.setattr(api.evaluation, "runs_dir", root / "data/library/evaluation")
    api._catalog_warmed.set()  # No 80 000-entry catalogue, no download.
    api._load_assistant.cache_clear()
    yield root
    api._load_assistant.cache_clear()
