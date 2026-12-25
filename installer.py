"""Small interactive front end; all disk writes are delegated to Archinstall."""

import argparse
import base64
import copy
import getpass
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
SUPPORTED_VERSIONS = {"4.5"}
MIB = 1024**2
GIB = 1024**3
MIN_DISK = 24 * GIB
DESKTOP_FILES = (
    ("assets/qtile/config.py", "/usr/share/arch-installer/qtile/config.py"),
    ("assets/wallpapers/arch_black_and_white_simple.png",
     "/usr/share/backgrounds/arch-installer/arch_black_and_white_simple.png"),
    ("scripts/install-desktop.sh", "/usr/share/arch-installer/install-desktop.sh"),
)


def build_target_script():
    commands = ["set -euo pipefail"]
    for source, destination in DESKTOP_FILES:
        encoded = base64.b64encode((HERE / source).read_bytes()).decode()
        commands.extend([
            f"install -d -m 0755 {shlex.quote(str(PurePosixPath(destination).parent))}",
            f"printf %s {encoded} | base64 --decode > {shlex.quote(destination)}",
            f"chmod 0644 {shlex.quote(destination)}",
        ])
    payload = base64.b64encode((HERE / "scripts/configure-target.sh").read_bytes()).decode()
    commands.append(f"printf %s {payload} | base64 --decode | bash -e")
    return "\n".join(commands)


def load_defaults():
    config = json.loads((HERE / "config/defaults.json").read_text())
    config["packages"] = [
        line.split("#", 1)[0].strip()
        for line in (HERE / "packages/pacman.txt").read_text().splitlines()
        if line.split("#", 1)[0].strip()
    ]
    script = build_target_script()
    config["custom_commands"] = [f"bash -c {shlex.quote(script)}"]
    return config


def build_config(defaults, disk, hostname):
    """Use byte sizes and leave space for both alignment and the backup GPT."""
    config = copy.deepcopy(defaults)
    root_id = str(uuid.uuid4())
    root_start = 1025 * MIB
    root_end = (int(disk["size"]) // MIB - 1) * MIB
    if int(disk["size"]) < MIN_DISK:
        raise ValueError("The target disk must be at least 24 GiB.")

    def partition(start, size, fs_type, mountpoint, flags, subvolumes):
        sector = {"unit": "B", "value": int(disk.get("log-sec") or 512)}
        return {
            "obj_id": str(uuid.uuid4()),
            "status": "create", "type": "primary", "dev_path": None,
            "start": {"unit": "B", "value": start, "sector_size": sector},
            "size": {"unit": "B", "value": size, "sector_size": sector},
            "fs_type": fs_type, "mountpoint": mountpoint,
            "mount_options": ["compress=zstd", "noatime"] if fs_type == "btrfs" else [],
            "flags": flags, "btrfs": subvolumes,
        }

    boot = partition(MIB, GIB, "fat32", "/boot", ["boot", "esp"], [])
    root = partition(root_start, root_end - root_start, "btrfs", None, [], [
        {"name": "@", "mountpoint": "/"},
        {"name": "@home", "mountpoint": "/home"},
        {"name": "@swap", "mountpoint": "/swap"},
    ])
    root["obj_id"] = root_id
    config.update({"version": "4.5", "hostname": hostname})
    config["disk_config"] = {
        "config_type": "manual_partitioning",
        "device_modifications": [{
            "device": disk["path"], "wipe": True, "partitions": [boot, root],
        }],
        "disk_encryption": {
            "encryption_type": "luks", "partitions": [root_id], "lvm_volumes": [],
        },
    }
    return config


def flatten(nodes):
    for node in nodes:
        yield node
        yield from flatten(node.get("children", []))


def disk_is_available(disk):
    descendants = list(flatten([disk]))
    return (
        disk.get("type") == "disk"
        and disk.get("ro") in (False, 0)
        and disk.get("rm") in (False, 0)
        and int(disk.get("size") or 0) >= MIN_DISK
        and all(
            not any(node.get("mountpoints") or [])
            and node.get("type") in ("disk", "part")
            for node in descendants
        )
    )


def list_disks():
    result = subprocess.run([
        "lsblk", "--json", "--bytes", "--paths", "--output",
        "NAME,PATH,SIZE,MODEL,SERIAL,TYPE,RO,RM,MOUNTPOINTS,LOG-SEC",
    ], check=True, capture_output=True, text=True)
    return json.loads(result.stdout)["blockdevices"]


def disk_identity(disk):
    return tuple(disk.get(key) for key in ("path", "size", "model", "serial", "log-sec"))


def valid_hostname(value):
    return bool(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", value))


def valid_username(value):
    return value != "root" and bool(re.fullmatch(r"[a-z_][a-z0-9_-]{0,30}", value))


def ask(label, default, validate):
    while True:
        value = input(f"{label}" + (f" [{default}]" if default else "") + ": ").strip()
        value = value or default
        if validate(value):
            return value
        print("That value is not valid. Please try again.")


def ask_secret(label):
    while True:
        value = getpass.getpass(f"{label}: ")
        if not value or "\n" in value or "\r" in value or "\x00" in value:
            print("Enter a non-empty password without control line breaks.")
            continue
        if value == getpass.getpass("Confirm: "):
            return value
        print("The passwords did not match. Please try again.")


def preflight():
    if sys.platform != "linux" or os.geteuid() != 0:
        raise ValueError("Run this as root from the official Arch Linux ISO.")
    if not Path("/run/archiso").is_dir() or not Path("/sys/firmware/efi").is_dir():
        raise ValueError("An official Arch live ISO booted in UEFI mode is required.")
    for command in ("archinstall", "lsblk", "systemd-detect-virt"):
        if not shutil.which(command):
            raise ValueError(f"Missing required command: {command}")
    virtualization = subprocess.run(
        ["systemd-detect-virt", "--vm"], capture_output=True, text=True, check=False,
    ).stdout.strip()
    if virtualization != "microsoft":
        raise ValueError("This experimental profile currently supports Hyper-V VMs only.")
    version = importlib.metadata.version("archinstall")
    if version not in SUPPORTED_VERSIONS:
        raise ValueError(f"Archinstall {version} is not supported; expected 4.5. Nothing changed.")
    # A connection check, not a package database update or live-system upgrade.
    with socket.create_connection(("archlinux.org", 443), timeout=10):
        pass
    if any((Path("/mnt") / name).exists() for name in ("etc", "boot", "home")):
        raise ValueError("/mnt appears to contain a previous installation. Stop and inspect it first.")


def validate_with_upstream(config, credentials):
    from archinstall.lib.args import ArchConfig, Arguments

    parsed = ArchConfig.from_config(config | credentials, Arguments())
    disk = parsed.disk_config
    if not disk or not disk.disk_encryption or not disk.disk_encryption.partitions:
        raise ValueError("Archinstall did not retain the requested LUKS configuration.")
    if not parsed.auth_config or len(parsed.auth_config.users) != 1:
        raise ValueError("Archinstall did not retain the administrator account.")
    if parsed.bootloader_config is None or parsed.bootloader_config.bootloader.value != "Grub":
        raise ValueError("Archinstall did not retain GRUB.")
    if not parsed.profile_config or not parsed.profile_config.profile:
        raise ValueError("Archinstall did not retain the desktop profile.")


def write_private_json(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2)


def launch(config, credentials, dry_run):
    # /run is RAM-backed on the official ISO. Never store credentials in the clone.
    with tempfile.TemporaryDirectory(prefix="arch-installer-", dir="/run") as directory:
        directory = Path(directory)
        config_path = directory / "config.json"
        creds_path = directory / "credentials.json"
        write_private_json(config_path, config)
        write_private_json(creds_path, credentials)
        command = ["archinstall", "--config", str(config_path), "--creds", str(creds_path)]
        if dry_run:
            command.append("--dry-run")
        return subprocess.run(command, check=False).returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description="Guided Hyper-V Arch workstation installer")
    parser.add_argument("--preview", action="store_true", help="Print non-secret defaults only; no install")
    parser.add_argument("--dry-run", action="store_true", help="Collect choices, then use Archinstall's no-write mode")
    args = parser.parse_args(argv)
    defaults = load_defaults()
    if args.preview:
        print(json.dumps(defaults, indent=2))
        return 0

    preflight()
    print("\nARCH WORKSTATION / HYPER-V / EXPERIMENTAL\n")
    print("Only use a disposable VM disk. All existing data on the selected disk will be lost.")
    print("1. Disk    2. Identity    3. Credentials    4. Review in Archinstall\n")
    disks = [disk for disk in list_disks() if disk_is_available(disk)]
    if not disks:
        raise ValueError("No unmounted, writable, non-removable disks of at least 24 GiB found.")
    for index, disk in enumerate(disks, 1):
        print(f"  {index}. {disk['path']}  {disk['size'] / GIB:.1f} GiB  "
              f"{disk.get('model') or ''}  serial={disk.get('serial') or 'not supplied'}")
    choice = ask("Select disk number (Ctrl+C cancels)", "", lambda s: s.isdigit() and 1 <= int(s) <= len(disks))
    disk = disks[int(choice) - 1]
    print("\nLayout: 1 GiB EFI at /boot; remaining space LUKS + Btrfs @, @home, @swap.")
    print("The EFI partition is unencrypted. ZRAM is enabled; no physical swapfile yet.")
    hostname = ask("Hostname", "arch", valid_hostname)
    username = ask("Administrator username", "", valid_username)

    if not args.dry_run:
        expected = f"ERASE {disk['path']}"
        if input(f"\nType {expected!r} to approve this disk for installation: ") != expected:
            print("Cancelled. No disk changes made.")
            return 0

    from archinstall.lib.models.users import Password

    account_password = ask_secret("Administrator password")
    account_hash = Password(plaintext=account_password).enc_password
    del account_password
    encryption_password = ask_secret("Disk encryption passphrase (needed at every boot)")
    credentials = {
        "users": [{"username": username, "enc_password": account_hash, "sudo": True, "groups": []}],
        "encryption_password": encryption_password,
    }
    config = build_config(defaults, disk, hostname)
    validate_with_upstream(config, credentials)

    current = next((item for item in list_disks() if item["path"] == disk["path"]), None)
    if current is None or not disk_is_available(current) or disk_identity(current) != disk_identity(disk):
        raise ValueError("The target disk changed or became busy. Cancelled before installation.")

    print("\nOpening Archinstall with your choices loaded. Review them before selecting Install.")
    print("Do not change disks without cancelling and restarting this launcher.")
    print("Root password login remains disabled; the administrator account uses sudo.")
    print("Do not save/share credential files or upload raw installer logs.")
    result = launch(config, credentials, args.dry_run)
    if result:
        print("Archinstall returned an error. Do not reboot until the failure has been reviewed.")
    else:
        print("Archinstall exited. An exit alone does not prove installation completed.")
        print("If it reported successful installation, reboot and test LightDM, Qtile and networking.")
    return result


if __name__ == "__main__":
    def cancel_on_signal(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, cancel_on_signal)
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled. If disk operations had already started, inspect the disk before retrying.")
        sys.exit(130)
    except (ValueError, OSError, subprocess.SubprocessError, importlib.metadata.PackageNotFoundError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        sys.exit(1)
