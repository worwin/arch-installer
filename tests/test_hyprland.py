import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("prepare_hyprland", REPO / "scripts/prepare-hyprland.py")
prepare_hyprland = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare_hyprland)


class HyprlandProfileTests(unittest.TestCase):
    def test_preview_makes_no_changes(self):
        with patch.object(prepare_hyprland, "prepare", side_effect=AssertionError), patch("builtins.print"):
            self.assertEqual(prepare_hyprland.main([]), 0)

    def test_profile_is_optional_and_has_no_machine_specific_paths(self):
        lua = (REPO / "assets/hypr/hyprland.lua").read_text()
        self.assertIn('hl.bind("ALT + Return"', lua)
        self.assertIn('hl.bind("F12"', lua)
        self.assertNotIn("/home/joshua", lua)
        self.assertNotIn("sudo", lua)
        defaults = json.loads((REPO / "config/defaults.json").read_text())
        self.assertEqual(defaults["profile_config"]["profile"]["details"], ["Qtile"])

    def test_waybar_uses_its_own_config_and_preserves_clock_style(self):
        config = json.loads((REPO / "assets/waybar/config.json").read_text())
        self.assertEqual(config["position"], "bottom")
        self.assertIn("clock", config["modules-right"])
        self.assertIn("tray", config["modules-right"])
        self.assertIn("%I:%M %p", config["clock"]["format"])

    def test_wallpaper_uses_tested_swaybg_backend(self):
        lua = (REPO / "assets/hypr/hyprland.lua").read_text()
        packages = (REPO / "packages/hyprland.txt").read_text().splitlines()
        self.assertIn("swaybg", packages)
        self.assertIn("swaybg -i /usr/share/backgrounds/arch-installer/", lua)
        self.assertIn(" -m fill", lua)
        self.assertNotIn("hyprpaper", lua)
        self.assertIn("hyprpolkitagent", packages)
        self.assertIn("/usr/lib/hyprpolkitagent/hyprpolkitagent", lua)

    def test_prepare_backs_up_user_files_and_does_not_change_qtile(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            old = home / ".config/hypr/hyprland.lua"
            old.parent.mkdir(parents=True)
            old.write_text("-- previous settings\n")
            qtile = home / ".config/qtile/config.py"
            qtile.parent.mkdir()
            qtile.write_text("# leave Qtile alone\n")
            backup = prepare_hyprland.prepare(home)
            self.assertEqual((backup / ".config/hypr/hyprland.lua").read_text(), "-- previous settings\n")
            self.assertEqual(old.read_bytes(), (REPO / "assets/hypr/hyprland.lua").read_bytes())
            self.assertEqual(qtile.read_text(), "# leave Qtile alone\n")
            self.assertTrue((backup / "receipt.json").is_file())

    def test_power_management_is_optional_and_backs_up_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            prepare_hyprland.prepare(home)
            idle = home / ".config/hypr/arch-installer-hypridle.conf"
            self.assertFalse(idle.exists())
            idle.write_text("# previous timer settings\n")
            backup = prepare_hyprland.prepare(home, power_management=True)
            self.assertEqual((backup / ".config/hypr/arch-installer-hypridle.conf").read_text(),
                             "# previous timer settings\n")
            self.assertIn("timeout = 900", idle.read_text())
            self.assertIn("timeout = 3600", idle.read_text())
            self.assertIn("inhibit_sleep = 3", idle.read_text())
            self.assertNotIn("hibernate", idle.read_text())
            receipt = json.loads((backup / "receipt.json").read_text())
            self.assertEqual(len(receipt["files"]), len(prepare_hyprland.FILES + prepare_hyprland.POWER_FILES))

    def test_screen_blank_does_not_lock_and_idle_inhibitors_are_respected(self):
        idle = (REPO / "assets/hypr/arch-installer-hypridle.conf").read_text()
        first_listener = idle.split("listener {", 2)[1]
        self.assertNotIn("lock-session", first_listener)
        self.assertIn("on-resume = hyprctl", first_listener)
        self.assertIn('action = "enable"', first_listener)
        self.assertIn("ignore_wayland_inhibit = false", idle)
        self.assertIn("ignore_dbus_inhibit = false", idle)
        self.assertIn("ignore_systemd_inhibit = false", idle)

    def test_receipt_survives_unavailable_git_metadata(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(prepare_hyprland.subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=128)):
            backup = prepare_hyprland.prepare(Path(directory))
            receipt = json.loads((backup / "receipt.json").read_text())
            self.assertEqual(receipt["repository_commit"], "unavailable")
            self.assertEqual(len(receipt["files"]), len(prepare_hyprland.FILES))

    @unittest.skipIf(sys.platform == "win32", "Windows may restrict symlink creation")
    def test_prepare_refuses_symlinked_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            elsewhere = home / "elsewhere"
            elsewhere.mkdir()
            (home / ".config").symlink_to(elsewhere, target_is_directory=True)
            with self.assertRaises(ValueError):
                prepare_hyprland.prepare(home)
            self.assertEqual(list(elsewhere.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
