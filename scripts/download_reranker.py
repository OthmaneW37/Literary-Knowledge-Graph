"""Download the fine-tuned reranker published with a GitHub release.

The model (about 470 MB) is not stored in Git. This script downloads the
release archive, checks its SHA-256 before extracting anything, and installs
it in models/reranker (the default RERANKER_PATH).

    python scripts/download_reranker.py
    python scripts/download_reranker.py --archive narrativelens-reranker-v0.3.0.zip   # already downloaded
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "OthmaneW37/Literary-Knowledge-Graph"
RELEASE = "v0.3.0"
ARCHIVE = "narrativelens-reranker-v0.3.0.zip"
SHA256 = "6eaacaaad3b7a4940b039bfdf16d025ddc6c969617fbec56e332c6a7c5cbb384"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, target: Path) -> None:
    with urlopen(url, timeout=60) as response, target.open("wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        while block := response.read(1 << 20):
            out.write(block)
            done += len(block)
            if total:
                print(f"\r{done * 100 // total:3d} % de {total // (1 << 20)} Mo", end="", flush=True)
    print()


def install(archive: Path, models_dir: Path, expected: str = SHA256) -> Path:
    actual = sha256(archive)
    if actual != expected:
        raise SystemExit(f"Empreinte SHA-256 inattendue ({actual}) : archive corrompue ou d’une autre version.")
    target = models_dir / "reranker"
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        if not names or any(not name.startswith("reranker/") or ".." in Path(name).parts for name in names):
            raise SystemExit("Archive inattendue : elle doit contenir uniquement le dossier reranker/.")
        with tempfile.TemporaryDirectory(dir=models_dir) as staging:
            bundle.extractall(staging)
            if target.exists():
                shutil.rmtree(target)
            shutil.move(str(Path(staging) / "reranker"), target)
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", type=Path, help="Archive déjà téléchargée (sinon téléchargement depuis GitHub).")
    parser.add_argument("--models-dir", type=Path, default=ROOT / "models")
    args = parser.parse_args(argv)
    args.models_dir.mkdir(parents=True, exist_ok=True)
    if args.archive:
        target = install(args.archive, args.models_dir)
    else:
        url = f"https://github.com/{REPOSITORY}/releases/download/{RELEASE}/{ARCHIVE}"
        print(f"Téléchargement de {url}")
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / ARCHIVE
            download(url, archive)
            target = install(archive, args.models_dir)
    print(f"Reranker installé dans {target}. Activez-le avec RERANKER_PROVIDER=trained et RAG_LLM_RERANK=false.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
