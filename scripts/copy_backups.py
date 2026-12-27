# /// script
# requires-python = ">=3.12"
# dependencies = ["python-dotenv>=1", "pyyaml>=6", "websockets>=13"]
# ///
"""Copy Home Assistant's automatic backups to a Windows folder, such as one Google Drive syncs.

Runs in WSL. The folder is HA_BACKUP_DIR in .env. Keeps the newest 3 copies and deletes older ones,
but only files this script made. The backups stay encrypted.
"""

import asyncio
import hashlib
import os
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

from apply_scenes import ROOT, websocket
from dotenv import load_dotenv

KEEP = 3
AGENT = "hassio.local"
PREFIX = "home-assistant-"


def quote(text):
    return "'" + str(text).replace("'", "''") + "'"


def powershell(script):
    # WSL cannot see Google Drive's virtual drive, but Windows can.
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        errors="replace",
        cwd="/mnt/c",
        timeout=600,
    )
    if result.returncode:
        sys.exit(f"Windows could not finish: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout.split("\n")


def download(backup_id, path):
    request = urllib.request.Request(
        f"{os.environ['HA_URL'].rstrip('/')}/api/backup/download/{backup_id}?agent_id={AGENT}",
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}"},
    )
    digest = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=120) as response, path.open("wb") as file:
        while chunk := response.read(1 << 20):
            file.write(chunk)
            digest.update(chunk)
    with tarfile.open(path) as archive:  # fails if the download is cut short
        if not any(name.removeprefix("./") == "backup.json" for name in archive.getnames()):
            sys.exit(f"{path.name} is not a Home Assistant backup.")
    return digest.hexdigest().upper()


def main():
    load_dotenv(ROOT / ".env")
    folder = os.environ.get("HA_BACKUP_DIR")
    if not folder:
        sys.exit("Set HA_BACKUP_DIR in .env first.")
    print(f"{datetime.now():%Y-%m-%d %H:%M} copying to {folder}")

    info = asyncio.run(websocket({"type": "backup/info"}))[0]
    backups = {}
    for backup in info["backups"]:
        # Only full automatic backups, so small ones made by updates do not push them out.
        if backup.get("with_automatic_settings") and AGENT in backup["agents"]:
            made = datetime.fromisoformat(backup["date"])
            backups[f"{PREFIX}{made:%Y-%m-%d-%H%M}-{backup['backup_id']}.tar"] = backup["backup_id"]
    if not backups:
        sys.exit("Home Assistant has no automatic backups.")

    stop = "$ErrorActionPreference = 'Stop'; "
    # The parent must exist, so a missing Google Drive is an error rather than a new folder.
    listing = powershell(
        f"{stop}$d = {quote(folder)}; "
        "if (-not (Test-Path -LiteralPath (Split-Path $d))) { throw 'Parent folder not found' }; "
        "[void](New-Item -ItemType Directory -Force -Path $d); "
        f"Get-ChildItem -LiteralPath $d -File -Filter '{PREFIX}*.tar' | ForEach-Object Name"
    )
    present = {name.strip() for name in listing if name.strip()}

    for name in sorted(backups, reverse=True)[:KEEP]:
        if name in present:
            print(f"Already there: {name}")
            continue
        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp) / name
            digest = download(backups[name], local)
            source = subprocess.check_output(["wslpath", "-w", local], text=True).strip()
            target = f"{folder}\\{name}"
            powershell(
                f"{stop}$t = {quote(target)}; $p = $t + '.partial'; "
                f"Copy-Item -LiteralPath {quote(source)} -Destination $p -Force; "
                "$h = (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash; "
                f"if ($h -ne '{digest}') {{ Remove-Item -LiteralPath $p; throw 'Copy differs' }}; "
                "Move-Item -LiteralPath $p -Destination $t"
            )
            print(f"Copied and checked: {name} ({local.stat().st_size / 1e6:.1f} MB)")
        present.add(name)

    for name in sorted(present, reverse=True)[KEEP:]:
        powershell(f"{stop}Remove-Item -LiteralPath {quote(f'{folder}\\{name}')}")
        print(f"Deleted old copy: {name}")


if __name__ == "__main__":
    main()
