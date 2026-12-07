import importlib.util
import json
import zipfile
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("backup", Path(__file__).resolve().parent.parent / "scripts/backup.py")
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


def _project(root: Path) -> None:
    (root / "data/library/users").mkdir(parents=True)
    (root / "data/library/users.json").write_text(json.dumps({"editrice": {"role": "admin"}}))
    (root / "data/library/catalog").mkdir()
    (root / "data/library/catalog/pg_catalog.csv.gz").write_bytes(b"x" * 10)
    (root / "data/processed").mkdir(parents=True)
    (root / "data/processed/manuscrit.chunks.json").write_text("[]")


def test_backup_round_trip_keeps_data_and_moves_current_aside(tmp_path):
    _project(tmp_path)
    archive = backup.create(tmp_path, tmp_path / "backups", keep=None)
    names = zipfile.ZipFile(archive).namelist()
    assert "data/library/users.json" in names and "data/processed/manuscrit.chunks.json" in names
    assert not any("catalog" in n for n in names)  # re-downloadable, not backed up
    assert backup.verify(archive)

    (tmp_path / "data/library/users.json").write_text("{}")
    backup.restore(tmp_path, archive)
    assert json.loads((tmp_path / "data/library/users.json").read_text())["editrice"]["role"] == "admin"
    assert list(tmp_path.glob("data.before-restore-*"))


def test_tampered_archive_is_refused(tmp_path):
    _project(tmp_path)
    archive = backup.create(tmp_path, tmp_path / "backups", keep=None)
    tampered = tmp_path / "tampered.zip"
    with zipfile.ZipFile(archive) as src, zipfile.ZipFile(tampered, "w") as dst:
        for name in src.namelist():
            data = src.read(name)
            dst.writestr(name, b"{}" if name.endswith("users.json") else data)
    assert not backup.verify(tampered)
    with pytest.raises(SystemExit):
        backup.restore(tmp_path, tampered)


def test_rotation_keeps_the_most_recent(tmp_path):
    _project(tmp_path)
    folder = tmp_path / "backups"
    folder.mkdir()
    for stamp in ("20260101T000000Z", "20260102T000000Z", "20260103T000000Z"):
        (folder / f"narrativelens-{stamp}.zip").write_bytes(b"")
    backup.create(tmp_path, folder, keep=2)
    assert len(list(folder.glob("narrativelens-*.zip"))) == 2
