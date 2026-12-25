#!/usr/bin/env python3
"""Apply the installer desktop assets to the current user without reinstalling."""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

REPO = Path(__file__).resolve().parents[1]
CONFIG = REPO / "assets/qtile/config.py"
WALLPAPER = REPO / "assets/wallpapers/arch_black_and_white_simple.png"
INSTALLED_WALLPAPER = Path("/usr/share/backgrounds/arch-installer/arch_black_and_white_simple.png")


def atomic_write(path, data):
    descriptor, temporary = tempfile.mkstemp(prefix=".arch-installer-", dir=path.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        temporary.chmod(0o644)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def install_wallpaper(source, destination):
    subprocess.run(["sudo", "install", "-D", "-m", "0644", str(source), str(destination)], check=True)


def apply_profile(home, wallpaper_installer=install_wallpaper):
    config_directory = home / ".config/qtile"
    destination = config_directory / "config.py"
    for path in (home / ".config", config_directory, destination):
        if path.is_symlink():
            raise ValueError(f"Refusing to overwrite a symlink: {path}")
    if destination.exists() and not destination.is_file():
        raise ValueError(f"The config destination is not a regular file: {destination}")

    source = CONFIG.read_bytes()
    ast.parse(source)
    state_directory = home / ".local/state/arch-installer/backups"
    state_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup = Path(tempfile.mkdtemp(prefix="qtile-", dir=state_directory))
    previous_config = destination.read_bytes() if destination.exists() else None
    if previous_config is not None:
        shutil.copy2(destination, backup / "config.py.before")
    if INSTALLED_WALLPAPER.is_file():
        shutil.copy2(INSTALLED_WALLPAPER, backup / "wallpaper.before.png")

    # Only the public system wallpaper requires privilege. User settings do not.
    wallpaper_installer(WALLPAPER, INSTALLED_WALLPAPER)
    config_directory.mkdir(parents=True, exist_ok=True)
    atomic_write(destination, source)
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=False).stdout.strip()
    receipt = {
        "repository_commit": commit,
        "config_path": str(destination),
        "previous_config_existed": previous_config is not None,
        "config_sha256": hashlib.sha256(source).hexdigest(),
        "wallpaper_path": str(INSTALLED_WALLPAPER),
        "wallpaper_sha256": hashlib.sha256(WALLPAPER.read_bytes()).hexdigest(),
    }
    (backup / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return backup


def reload_qtile(home):
    sockets = [path for path in (home / ".cache/qtile").glob("qtilesocket.*") if path.is_socket()]
    if len(sockets) != 1:
        raise ValueError("Could not identify one Qtile session. Reload manually with Alt+Ctrl+R.")
    command = ["qtile", "cmd-obj", "--socket", str(sockets[0]), "--object", "root", "--function"]
    subprocess.run([*command, "reload_config"], check=True)
    # A successful IPC request alone does not mean every widget configured.
    time.sleep(0.5)
    expression = (
        "[(w.name, type(w).__name__) for s in self.screens "
        "for b in (s.top, s.bottom, s.left, s.right) if b "
        "for w in b.widgets if type(w).__name__ in ('ConfigErrorWidget', 'ImportErrorWidget')]"
    )
    response = subprocess.run([*command, "eval", "--args", expression],
                              check=True, capture_output=True, text=True)
    errors = json.loads(response.stdout)
    if isinstance(errors, str):
        errors = ast.literal_eval(errors)
    if not isinstance(errors, list):
        raise ValueError("Qtile reloaded, but its widget health response was not understood.")
    if errors:
        raise ValueError(f"Qtile reloaded with widget errors: {errors}. Settings are backed up; inspect the Qtile log.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Apply Qtile settings and wallpaper without reinstalling")
    parser.add_argument("--apply", action="store_true", help="Back up and replace this user's Qtile config")
    parser.add_argument("--reload", action="store_true", help="Reload the current Qtile session after applying")
    args = parser.parse_args(argv)
    if not args.apply:
        print("No changes made. Use --apply to back up and apply the repository's Qtile profile.")
        print("Add --reload to update a running Qtile session without logging out.")
        return 0
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("Run as your normal desktop user on Linux, not with sudo.")
    if not shutil.which("qtile"):
        raise ValueError("Qtile must already be installed.")
    # Validate with the actual Qtile version before changing any installed files.
    subprocess.run([sys.executable, "-c",
                    "import sys; from libqtile.confreader import Config; Config(sys.argv[1]).load()",
                    str(CONFIG)], check=True)
    backup = apply_profile(Path.home())
    print(f"Applied the Qtile profile. Backup and change receipt: {backup}", flush=True)
    if args.reload:
        reload_qtile(Path.home())
        print("Qtile reload requested. Existing applications remain open.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        sys.exit(1)
