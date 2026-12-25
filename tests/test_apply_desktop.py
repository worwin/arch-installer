import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("apply_desktop", REPO / "scripts/apply-desktop.py")
apply_desktop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apply_desktop)


class ApplyDesktopTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.home = Path(self.directory.name)
        self.config = self.home / ".config/qtile/config.py"
        self.wallpaper_installer = Mock()

    def tearDown(self):
        self.directory.cleanup()

    def test_existing_settings_are_backed_up_before_replacement(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text("# my previous settings\n")
        backup = apply_desktop.apply_profile(self.home, self.wallpaper_installer)
        self.assertEqual((backup / "config.py.before").read_text(), "# my previous settings\n")
        self.assertEqual(self.config.read_bytes(), apply_desktop.CONFIG.read_bytes())
        self.wallpaper_installer.assert_called_once_with(apply_desktop.WALLPAPER, apply_desktop.INSTALLED_WALLPAPER)
        receipt = json.loads((backup / "receipt.json").read_text())
        self.assertTrue(receipt["previous_config_existed"])
        self.assertEqual(receipt["wallpaper_sha256"], "4dad40f48b9369eacd333cdd2e7de8e3c3f2fd3c02c103f88f99fce60229b0bb")

    def test_first_apply_and_subsequent_apply_each_have_their_own_receipt(self):
        first = apply_desktop.apply_profile(self.home, self.wallpaper_installer)
        second = apply_desktop.apply_profile(self.home, self.wallpaper_installer)
        self.assertNotEqual(first, second)
        self.assertFalse(json.loads((first / "receipt.json").read_text())["previous_config_existed"])
        self.assertEqual((second / "config.py.before").read_bytes(), self.config.read_bytes())

    def test_privilege_failure_does_not_replace_user_config(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text("# keep me\n")
        self.wallpaper_installer.side_effect = OSError("test sudo failure")
        with self.assertRaises(OSError):
            apply_desktop.apply_profile(self.home, self.wallpaper_installer)
        self.assertEqual(self.config.read_text(), "# keep me\n")

    @unittest.skipIf(sys.platform == "win32", "Windows may require permission to create symlinks")
    def test_symlinked_config_is_never_overwritten(self):
        elsewhere = self.home / "elsewhere"
        elsewhere.mkdir()
        (self.home / ".config").symlink_to(elsewhere, target_is_directory=True)
        with self.assertRaises(ValueError):
            apply_desktop.apply_profile(self.home, self.wallpaper_installer)
        self.wallpaper_installer.assert_not_called()
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_default_invocation_makes_no_changes(self):
        with patch.object(apply_desktop, "apply_profile", side_effect=AssertionError), patch("builtins.print"):
            self.assertEqual(apply_desktop.main([]), 0)

    def check_reload(self, response):
        socket = Mock()
        socket.is_socket.return_value = True
        with patch.object(Path, "glob", return_value=[socket]), \
             patch.object(apply_desktop.time, "sleep"), \
             patch.object(apply_desktop.subprocess, "run", return_value=SimpleNamespace(stdout=response)):
            apply_desktop.reload_qtile(self.home)

    def test_reload_checks_live_widgets(self):
        self.check_reload(json.dumps("[]"))

    def test_reload_reports_a_crashed_widget(self):
        with self.assertRaisesRegex(ValueError, "widget errors"):
            self.check_reload(json.dumps("[('systray', 'ConfigErrorWidget')]"))

    def test_reload_rejects_an_unknown_health_response(self):
        with self.assertRaisesRegex(ValueError, "not understood"):
            self.check_reload(json.dumps({"unexpected": True}))


if __name__ == "__main__":
    unittest.main()
