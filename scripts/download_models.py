"""Download trained local models and the verified backup from the GitHub Release.

Uses only the Python standard library and verifies SHA-256 checksums before
extracting archives into models/ or placing the backup in backups/.
Also initializes .env from .env.example (without secrets) if .env is absent.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import sys
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RELEASE_TAG = "v1.0-soutenance"
RELEASE_BASE = (
    f"https://github.com/OthmaneW37/Literary-Knowledge-Graph/releases/download/{RELEASE_TAG}"
)

ASSETS = (
    {
        "name": "model-intent_classifier.zip",
        "sha256": "ee4391486fbac5a135b1a4d0839ac7366c9e9752586b6cd0934dba5a3069badc",
        "bytes": 487_788_399,
        "kind": "model",
        "check_path": Path("models/intent_classifier/model.safetensors"),
        "dest_dir": Path("models"),
    },
    {
        "name": "model-reranker.zip",
        "sha256": "36423f5de7bc2fab46df5ec2802887537ed779c7acc7f02c5ed24c25c7514bda",
        "bytes": 488_026_279,
        "kind": "model",
        "check_path": Path("models/reranker/model.safetensors"),
        "dest_dir": Path("models"),
    },
    {
        "name": "narrativelens-20261226T150612Z.zip",
        "sha256": "0e28b5e8da55f36b421e536a60bbde1490a07a79dab133f19e19407fab1882f0",
        "bytes": 32_957_964,
        "kind": "backup",
        "check_path": Path("backups/narrativelens-20261226T150612Z.zip"),
        "dest_dir": Path("backups"),
    },
)

ENV_DEFAULTS = {
    "CLASSIFIER_PROVIDER": "trained",
    "CLASSIFIER_PATH": "models/intent_classifier",
    "RERANKER_PROVIDER": "trained",
    "RERANKER_PATH": "models/reranker",
    "RAG_LLM_RERANK": "true",
    "NEO4J_ENABLED": "false",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_file(url: str, dest: Path, expected_bytes: int) -> None:
    part = dest.with_suffix(dest.suffix + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if part.exists():
        part.unlink()
    request = Request(url, headers={"User-Agent": "NarrativeLens-ModelFetcher/1.0"})
    downloaded = 0
    last_pct = -1
    try:
        with urlopen(request, timeout=60) as response, part.open("wb") as handle:
            total = int(response.headers.get("Content-Length") or expected_bytes or 0)
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                downloaded += len(chunk)
                if total > 0:
                    pct = int(downloaded * 100 / total)
                    if pct >= last_pct + 5 or downloaded == total:
                        last_pct = pct
                        mb_done = downloaded / (1024 * 1024)
                        mb_total = total / (1024 * 1024)
                        print(
                            f"\r  Téléchargement : {pct:3d}% ({mb_done:.1f} / {mb_total:.1f} Mo)",
                            end="",
                            flush=True,
                        )
        print()
        part.replace(dest)
    except Exception:
        if part.exists():
            part.unlink()
        raise


def safe_extract_zip(archive: Path, dest_dir: Path) -> None:
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "r") as zf:
        for member in zf.infolist():
            target = (dest_root / member.filename).resolve()
            if target != dest_root and dest_root not in target.parents:
                raise RuntimeError(f"Chemin interdit dans l’archive : {member.filename}")
        zf.extractall(dest_root)


def init_env_file(root: Path) -> bool:
    env_path = root / ".env"
    example_path = root / ".env.example"
    if env_path.exists() or not example_path.is_file():
        return False
    lines = example_path.read_text(encoding="utf-8").splitlines()
    seen: set[str] = set()
    updated: list[str] = []
    for line in lines:
        matched = False
        for key, value in ENV_DEFAULTS.items():
            if re.match(rf"^#?\s*{re.escape(key)}\s*=", line):
                updated.append(f"{key}={value}")
                seen.add(key)
                matched = True
                break
        if not matched:
            updated.append(line)
    for key, value in ENV_DEFAULTS.items():
        if key not in seen:
            updated.append(f"{key}={value}")
    env_path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    return True


def fetch_asset(asset: dict, force: bool) -> None:
    name = asset["name"]
    check_path = ROOT / asset["check_path"]
    dest_dir = ROOT / asset["dest_dir"]
    url = f"{RELEASE_BASE}/{name}"

    if check_path.exists() and not force:
        print(f"[OK] {name} déjà présent ({asset['check_path'].as_posix()}).")
        return

    print(f"[→] Récupération de {name} depuis {RELEASE_TAG}...")
    dest_dir.mkdir(parents=True, exist_ok=True)
    archive_path = dest_dir / name if asset["kind"] == "backup" else ROOT / "models" / f".{name}"
    try:
        download_file(url, archive_path, asset["bytes"])
        actual = sha256_file(archive_path)
        if actual != asset["sha256"]:
            raise RuntimeError(
                f"Empreinte SHA-256 invalide pour {name} : attendu {asset['sha256']}, reçu {actual}"
            )
        print(f"  SHA-256 vérifié ({actual[:12]}…).")
        if asset["kind"] == "model":
            print(f"  Extraction vers {asset['dest_dir'].as_posix()}/…")
            safe_extract_zip(archive_path, dest_dir)
            archive_path.unlink(missing_ok=True)
        print(f"[OK] {name} installé.")
    except Exception:
        if archive_path.exists() and (asset["kind"] == "model" or force):
            archive_path.unlink(missing_ok=True)
        raise


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Télécharge les deux modèles locaux réentraînés et la sauvegarde SHA-256 "
            f"depuis la GitHub Release {RELEASE_TAG}."
        )
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Retélécharge et réinstalle même si les fichiers existent déjà.",
    )
    parser.add_argument(
        "--skip-backup",
        action="store_true",
        help="Ignore le téléchargement de l’archive de sauvegarde SHA-256.",
    )
    parser.add_argument(
        "--no-env",
        action="store_true",
        help="Ne crée pas .env depuis .env.example s’il est absent.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    for asset in ASSETS:
        if args.skip_backup and asset["kind"] == "backup":
            print(f"[–] {asset['name']} ignoré (--skip-backup).")
            continue
        fetch_asset(asset, force=args.force)

    if not args.no_env:
        if init_env_file(ROOT):
            print("[OK] Fichier .env initialisé depuis .env.example (sans secret).")
        else:
            print("[OK] Fichier .env déjà présent (inchangé).")

    print("\nInstallation terminée. Prochaines étapes :")
    print("  1. ollama pull qwen3.5:9b")
    print("  2. ollama pull qwen3-embedding:0.6b")
    print("  3. ollama serve   (dans un premier terminal)")
    print("  4. python -m uvicorn app.api:app --host 127.0.0.1 --port 8000")
    print("     (ouvre http://127.0.0.1:8000 ; ou python scripts/dev.py si Node.js est installé)")
    if shutil.which("ollama") is None:
        print("\nNote : Ollama ne semble pas encore installé sur cette machine (https://ollama.com).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
