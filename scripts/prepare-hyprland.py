#!/usr/bin/env python3
"""Prepare an optional Hyprland profile without changing the login manager."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
FILES = (
    ("assets/hypr/hyprland.lua", ".config/hypr/hyprland.lua"),
    ("assets/hypr/arch-installer-hyprpaper.conf", ".config/hypr/arch-installer-hyprpaper.conf"),
    ("assets/waybar/config.json", ".config/waybar/arch-installer/config.json"),
    ("assets/waybar/style.css", ".config/waybar/arch-installer/style.css"),
)
WALLPAPER = Path("/usr/share/backgrounds/arch-installer/arch_black_and_white_simple.png")


def prepare(home):
    for source, relative in FILES:
        destination = home / relative
        for path in (destination, *destination.parents):
            if path == home:
                break
            if path.is_symlink():
                raise ValueError(f"Refusing a symlinked destination: {path}")
    backups = home / ".local/state/arch-installer/backups"
    backups.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup = Path(tempfile.mkdtemp(prefix="hyprland-", dir=backups))
    receipt = {"files": {}}
    for source, relative in FILES:
        destination = home / relative
        if destination.exists():
            saved = backup / relative
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(destination, saved)
        destination.parent.mkdir(parents=True, exist_ok=True)
        data = (REPO / source).read_bytes()
        descriptor, temporary = tempfile.mkstemp(prefix=".arch-installer-", dir=destination.parent)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
            Path(temporary).chmod(0o644)
            Path(temporary).replace(destination)
        finally:
            Path(temporary).unlink(missing_ok=True)
        receipt["files"][relative] = hashlib.sha256(data).hexdigest()
    receipt["repository_commit"] = subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "HEAD"], check=False,
        capture_output=True, text=True,
    ).stdout.strip() or "unavailable"
    (backup / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return backup


def main(argv=None):
    parser = argparse.ArgumentParser(description="Prepare optional Hyprland without replacing Qtile")
    parser.add_argument("--apply", action="store_true", help="Back up and install the optional user profile")
    args = parser.parse_args(argv)
    if not args.apply:
        print("No changes made. Install packages/hyprland.txt first, then use --apply.")
        return 0
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("Run as the normal desktop user on Linux, not with sudo.")
    for command in ("Hyprland", "hyprpaper", "waybar"):
        if not shutil.which(command):
            raise ValueError(f"Missing optional profile dependency: {command}")
    version = subprocess.run(["Hyprland", "--version"], check=True, capture_output=True, text=True).stdout
    if not re.search(r"Hyprland 0\.57\.", version):
        raise ValueError("This Lua profile targets Hyprland 0.57.x; review it before using another version.")
    if not WALLPAPER.is_file():
        raise ValueError("Apply the repository's Qtile desktop profile first to install the shared wallpaper.")
    subprocess.run(["Hyprland", "--verify-config", "--config", str(REPO / FILES[0][0])], check=True)
    backup = prepare(Path.home())
    print(f"Hyprland profile prepared. Backup and receipt: {backup}")
    print("Qtile and the login manager are unchanged. This does not prove graphics compatibility.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        sys.exit(1)
