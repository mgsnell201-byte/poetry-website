import datetime
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D1_BACKUP = ROOT / "d1-backup.sql"
KEEP_BACKUPS = 14
SKIP_DIRS = {".wrangler", "unsloth-tmp", "youtube-maker", "backups", "__pycache__", "node_modules"}


def find_google_drive_backup_dir() -> Path:
    for letter in "GHIJKLMNOPQRSTUVWXYZDEF":
        candidate = Path(f"{letter}:\\My Drive")
        if candidate.is_dir():
            return candidate / "Poetry-Website-Backups"
    fallback = Path.home() / "Desktop" / "Poetry-Website-Backups"
    return fallback


def export_d1() -> None:
    npx = shutil.which("npx.cmd") or shutil.which("npx") or "npx.cmd"
    cmd = [
        npx,
        "wrangler",
        "d1",
        "export",
        "osmoticpoet-votes",
        "--remote",
        f"--output={D1_BACKUP}",
    ]
    print("Exporting Cloudflare D1 database (votes + Reader Notes)...")
    res = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if res.returncode != 0:
        print(f"Warning: D1 export returned {res.returncode}: {res.stderr.strip()}", file=sys.stderr)
    else:
        print(f"Exported: {D1_BACKUP}")


def build_zip(dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.date.today().isoformat()
    final_zip = dest_dir / f"osmoticpoet-{stamp}.zip"
    tmp_zip = dest_dir / f"osmoticpoet-{stamp}.zip.tmp"

    if tmp_zip.exists():
        tmp_zip.unlink()

    print(f"Creating backup archive: {final_zip} ...")
    file_count = 0
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dirpath, dirnames, filenames in os.walk(ROOT):
            rel_dir = Path(dirpath).relative_to(ROOT)
            dirnames[:] = [
                d for d in dirnames
                if d not in SKIP_DIRS and not (rel_dir == Path("music") and d == "youtube-maker")
            ]
            for name in filenames:
                if name.endswith(".tmp"):
                    continue
                full_path = Path(dirpath) / name
                arcname = full_path.relative_to(ROOT)
                zf.write(full_path, arcname)
                file_count += 1

    if final_zip.exists():
        final_zip.unlink()
    tmp_zip.rename(final_zip)
    size_mb = final_zip.stat().st_size / (1024 * 1024)
    print(f"Saved {file_count} files ({size_mb:.1f} MB) -> {final_zip}")
    return final_zip


def prune_old_backups(dest_dir: Path) -> None:
    zips = sorted(dest_dir.glob("osmoticpoet-*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in zips[KEEP_BACKUPS:]:
        try:
            old.unlink()
            print(f"Pruned old backup: {old.name}")
        except OSError as exc:
            print(f"Could not prune {old.name}: {exc}", file=sys.stderr)


def main() -> None:
    export_d1()
    dest_dir = find_google_drive_backup_dir()
    build_zip(dest_dir)
    prune_old_backups(dest_dir)


if __name__ == "__main__":
    main()
