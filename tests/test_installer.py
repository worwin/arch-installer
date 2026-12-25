import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import installer


def sample_disk(**changes):
    disk = {
        "path": "/dev/sda", "size": 32 * installer.GIB, "model": "Virtual Disk",
        "serial": "test-fixture", "log-sec": 512, "type": "disk",
        "ro": False, "rm": False, "mountpoints": [None], "children": [],
    }
    disk.update(changes)
    return disk


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.defaults = installer.load_defaults()

    def test_defaults_have_no_disk_or_credentials(self):
        self.assertNotIn("disk_config", self.defaults)
        self.assertNotIn("users", self.defaults)
        self.assertNotIn("encryption_password", self.defaults)

    def test_layout_and_encryption_reference(self):
        config = installer.build_config(self.defaults, sample_disk(), "workstation")
        disk = config["disk_config"]
        self.assertTrue(disk["device_modifications"][0]["wipe"])
        boot, root = disk["device_modifications"][0]["partitions"]
        self.assertEqual(boot["mountpoint"], "/boot")
        self.assertEqual(boot["size"]["value"], installer.GIB)
        self.assertEqual(root["fs_type"], "btrfs")
        self.assertEqual([s["name"] for s in root["btrfs"]], ["@", "@home", "@swap"])
        self.assertEqual(disk["disk_encryption"]["partitions"], [root["obj_id"]])
        self.assertEqual(root["start"]["value"], boot["start"]["value"] + boot["size"]["value"])
        self.assertLessEqual(root["start"]["value"] + root["size"]["value"], 32 * installer.GIB - installer.MIB)
        self.assertNotIn("disk_config", self.defaults)

    def test_nvme_and_4k_sectors_need_no_partition_name_guessing(self):
        disk = sample_disk(path="/dev/nvme0n1", **{"log-sec": 4096})
        config = installer.build_config(self.defaults, disk, "arch")
        modification = config["disk_config"]["device_modifications"][0]
        self.assertEqual(modification["device"], "/dev/nvme0n1")
        for partition in modification["partitions"]:
            self.assertIsNone(partition["dev_path"])
            self.assertEqual(partition["size"]["sector_size"]["value"], 4096)
            self.assertEqual(partition["size"]["value"] % installer.MIB, 0)

    def test_small_disk_rejected(self):
        with self.assertRaises(ValueError):
            installer.build_config(self.defaults, sample_disk(size=8 * installer.GIB), "arch")

    def test_odd_disk_size_stays_aligned(self):
        config = installer.build_config(self.defaults, sample_disk(size=32 * installer.GIB + 123), "arch")
        root = config["disk_config"]["device_modifications"][0]["partitions"][1]
        self.assertEqual(root["size"]["value"] % installer.MIB, 0)

    def test_package_names_and_uniqueness(self):
        packages = self.defaults["packages"]
        self.assertEqual(len(packages), len(set(packages)))
        for package in packages:
            self.assertRegex(package, r"^[a-z0-9][a-z0-9+_.-]*$")
        self.assertNotIn("intel-ucode", packages)
        self.assertNotIn("auto-cpufreq", packages)

    def test_preview_never_calls_preflight_or_install(self):
        with patch("installer.preflight", side_effect=AssertionError), patch("builtins.print"):
            self.assertEqual(installer.main(["--preview"]), 0)

    def test_no_arbitrary_archinstall_flags(self):
        with self.assertRaises(SystemExit):
            installer.main(["--silent"])


class SafetyTests(unittest.TestCase):
    def test_explicit_available_disk(self):
        self.assertTrue(installer.disk_is_available(sample_disk()))

    def test_live_media_and_readonly_or_removable_disks_rejected(self):
        for change in ({"type": "rom"}, {"type": "loop"}, {"ro": True}, {"rm": True}):
            self.assertFalse(installer.disk_is_available(sample_disk(**change)))

    def test_mounted_partition_rejected(self):
        for mount in ("/", "/run/archiso/bootmnt", "[SWAP]", "/mnt"):
            child = {"type": "part", "mountpoints": [mount]}
            self.assertFalse(installer.disk_is_available(sample_disk(children=[child])))

    def test_open_encryption_or_lvm_holder_rejected(self):
        for kind in ("crypt", "lvm", "raid1"):
            child = {"type": kind, "mountpoints": [None]}
            self.assertFalse(installer.disk_is_available(sample_disk(children=[child])))

    def test_identity_change_detected(self):
        self.assertNotEqual(installer.disk_identity(sample_disk()), installer.disk_identity(sample_disk(serial="other")))

    def test_hostname_and_username_validation(self):
        self.assertTrue(installer.valid_hostname("arch-vm"))
        self.assertFalse(installer.valid_hostname("-arch"))
        self.assertFalse(installer.valid_hostname("arch; reboot"))
        self.assertTrue(installer.valid_username("alice"))
        self.assertFalse(installer.valid_username("root"))
        self.assertFalse(installer.valid_username("--help"))

    def test_private_json_does_not_overwrite_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            installer.write_private_json(path, {"hostname": "arch"})
            with self.assertRaises(FileExistsError):
                installer.write_private_json(path, {})
            self.assertEqual(json.loads(path.read_text()), {"hostname": "arch"})
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_launch_is_interactive_and_cleans_up_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            real_temporary_directory = tempfile.TemporaryDirectory

            def temp_in_test(**kwargs):
                return real_temporary_directory(prefix=kwargs["prefix"], dir=directory)

            def fake_run(command, **kwargs):
                self.assertNotIn("--silent", command)
                credentials = Path(command[command.index("--creds") + 1])
                self.assertTrue(credentials.exists())
                self.assertEqual(json.loads(credentials.read_text()), {"fixture": "not-a-real-secret"})
                raise OSError("simulated child launch failure")

            with patch("installer.tempfile.TemporaryDirectory", side_effect=temp_in_test), patch("installer.subprocess.run", side_effect=fake_run):
                with self.assertRaises(OSError):
                    installer.launch({}, {"fixture": "not-a-real-secret"}, False)
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
