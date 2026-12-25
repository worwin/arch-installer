"""Opt-in schema check; never execute Archinstall filesystem operations."""

import importlib.metadata
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import installer


@unittest.skipUnless(os.environ.get("ARCHINSTALL_SCHEMA_TEST") == "1", "requires upstream Archinstall on Linux")
class UpstreamSchemaTests(unittest.TestCase):
    def test_upstream_retains_generated_choices(self):
        from archinstall.lib.args import ArchConfig, Arguments
        from archinstall.lib.disk.device_handler import device_handler
        from archinstall.lib.models.device import SectorSize, Size, Unit
        from archinstall.lib.models.users import Password

        self.assertIn(importlib.metadata.version("archinstall"), installer.SUPPORTED_VERSIONS)
        total_size = Size(32, Unit.GiB, SectorSize(512, Unit.B))
        disk = SimpleNamespace(
            device_info=SimpleNamespace(path=Path("/dev/test-fixture"), total_size=total_size),
            disk=SimpleNamespace(type="gpt"),
        )
        config = installer.build_config(installer.load_defaults(), {
            "path": "/dev/test-fixture", "size": 32 * installer.GIB, "log-sec": 512,
        }, "arch-test")
        credentials = {
            "users": [{"username": "testadmin", "enc_password": Password(plaintext="fixture-only").enc_password, "sudo": True}],
            "encryption_password": "fixture-only-not-a-real-credential",
        }
        with patch.object(device_handler, "get_device", return_value=disk):
            installer.validate_with_upstream(config, credentials)
            parsed = ArchConfig.from_config(config | credentials, Arguments())
        self.assertEqual(parsed.hostname, "arch-test")
        self.assertEqual(parsed.profile_config.profile.current_selection_names(), ["Qtile"])
        self.assertEqual(parsed.profile_config.greeter.value, "lightdm-gtk-greeter")
        self.assertEqual(parsed.network_config.type.value, "nm")
        self.assertTrue(parsed.swap.enabled)
        self.assertEqual(parsed.disk_config.disk_encryption.encryption_type.value, "luks")
        root = parsed.disk_config.device_modifications[0].partitions[1]
        self.assertEqual([str(s.name) for s in root.btrfs_subvols], ["@", "@home", "@swap"])


if __name__ == "__main__":
    unittest.main()
