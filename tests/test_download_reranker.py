import hashlib
import importlib.util
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("download_reranker", ROOT / "scripts" / "download_reranker.py")
download_reranker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(download_reranker)


def archive_with(tmp_path, entries):
    path = tmp_path / "model.zip"
    with zipfile.ZipFile(path, "w") as bundle:
        for name, data in entries.items():
            bundle.writestr(name, data)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def test_install_replaces_the_model_after_checking_its_digest(tmp_path):
    archive, digest = archive_with(tmp_path, {"reranker/config.json": "{}"})
    models = tmp_path / "models"
    (models / "reranker").mkdir(parents=True)
    (models / "reranker" / "old.bin").write_text("old")
    target = download_reranker.install(archive, models, expected=digest)
    assert (target / "config.json").read_text() == "{}"
    assert not (target / "old.bin").exists()


def test_install_refuses_a_wrong_digest_without_touching_the_model(tmp_path):
    archive, _ = archive_with(tmp_path, {"reranker/config.json": "{}"})
    models = tmp_path / "models"
    (models / "reranker").mkdir(parents=True)
    (models / "reranker" / "old.bin").write_text("old")
    with pytest.raises(SystemExit):
        download_reranker.install(archive, models, expected="0" * 64)
    assert (models / "reranker" / "old.bin").exists()


def test_install_refuses_paths_outside_the_model_folder(tmp_path):
    archive, digest = archive_with(tmp_path, {"reranker/../evil.txt": "x"})
    (tmp_path / "models").mkdir()
    with pytest.raises(SystemExit):
        download_reranker.install(archive, tmp_path / "models", expected=digest)
    assert not (tmp_path / "evil.txt").exists()
