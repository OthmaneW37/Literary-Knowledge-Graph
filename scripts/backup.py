"""Back up or restore NarrativeLens data (accounts, access rules, manuscripts,
indexes, conversations, annotations, evaluation history).

    python scripts/backup.py create                 # -> backups/narrativelens-<date>.zip
    python scripts/backup.py create --keep 14       # and keep the 14 most recent
    python scripts/backup.py verify backups/narrativelens-20261207T180000Z.zip
    python scripts/backup.py restore backups/narrativelens-20261207T180000Z.zip

Stop the application before a restore. A restore first moves the current
data/ folder aside (data.before-restore-<date>), so it can be undone.
The archive holds confidential manuscripts: store it with the same care as
the server (encrypted disk, restricted access).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCLUDED = ("data/library", "data/processed", "data/raw", "data/annotations")
SKIPPED_PARTS = {"__pycache__", "catalog"}  # the Gutenberg catalogue is re-downloaded


def _files(root: Path):
    for folder in INCLUDED:
        base = root / folder
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and not SKIPPED_PARTS & set(path.relative_to(root).parts):
                yield path


def create(root: Path, destination: Path, keep: int | None) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = destination / f"narrativelens-{stamp}.zip"
    manifest = {"created_at": stamp, "files": {}}
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in _files(root):
            name = path.relative_to(root).as_posix()
            data = path.read_bytes()
            manifest["files"][name] = hashlib.sha256(data).hexdigest()
            zf.writestr(name, data)
        zf.writestr("backup-manifest.json", json.dumps(manifest, indent=2))
    if keep:
        old = sorted(destination.glob("narrativelens-*.zip"))[:-keep]
        for path in old:
            path.unlink()
    print(f"Sauvegarde : {archive} ({len(manifest['files'])} fichiers)")
    return archive


def verify(archive: Path) -> bool:
    with zipfile.ZipFile(archive) as zf:
        manifest = json.loads(zf.read("backup-manifest.json"))
        bad = [name for name, digest in manifest["files"].items()
               if hashlib.sha256(zf.read(name)).hexdigest() != digest]
    for name in bad:
        print(f"✗ altéré : {name}")
    print(f"{len(manifest['files'])} fichiers, {len(bad)} problème(s).")
    return not bad


def restore(root: Path, archive: Path) -> None:
    if not verify(archive):
        sys.exit("Archive altérée : restauration annulée.")
    data = root / "data"
    if data.exists():
        aside = root / f"data.before-restore-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        shutil.move(str(data), str(aside))
        print(f"Données actuelles déplacées dans {aside}")
    with zipfile.ZipFile(archive) as zf:
        for name in zf.namelist():
            if name == "backup-manifest.json":
                continue
            target = (root / name).resolve()
            if root.resolve() not in target.parents:  # no path escaping the project
                sys.exit(f"Chemin refusé dans l’archive : {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(name))
    print("Restauration terminée. Redémarrez l’application.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["create", "verify", "restore"])
    parser.add_argument("archive", nargs="?", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--destination", type=Path, default=ROOT / "backups")
    parser.add_argument("--keep", type=int)
    args = parser.parse_args()
    if args.command == "create":
        create(args.root, args.destination, args.keep)
    elif args.archive is None:
        parser.error("indiquez l’archive")
    elif args.command == "verify":
        sys.exit(0 if verify(args.archive) else 1)
    else:
        restore(args.root, args.archive)


if __name__ == "__main__":
    main()
