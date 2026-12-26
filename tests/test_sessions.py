import configparser
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[1]


class SessionMenuTests(unittest.TestCase):
    def test_exactly_two_named_sessions_with_explicit_types(self):
        directory = REPO / "assets/sessions"
        self.assertEqual(sorted(p.name for p in directory.iterdir()), ["hyprland.desktop", "qtile.desktop"])
        for name, kind in (("qtile", "x"), ("hyprland", "wayland")):
            config = configparser.ConfigParser()
            config.read(directory / f"{name}.desktop")
            entry = config["Desktop Entry"]
            self.assertEqual(entry["Name"], "Qtile" if name == "qtile" else "Hyprland")
            self.assertEqual(entry["X-LightDM-Session-Type"], kind)
            self.assertEqual(entry["X-LightDM-DesktopName"], entry["Name"])
            self.assertTrue(entry["TryExec"].startswith("/usr/bin/"))

    def test_filter_does_not_remove_packaged_sessions_or_restart_login(self):
        config = configparser.ConfigParser()
        config.read(REPO / "assets/lightdm/60-desktop-sessions.conf")
        self.assertEqual(config["LightDM"]["sessions-directory"], "/usr/local/share/arch-installer/sessions")
        self.assertEqual(config["Seat:*"]["user-session"], "qtile")
        source = (REPO / "scripts/configure-sessions.sh").read_text()
        self.assertNotIn("systemctl restart", source)
        self.assertNotIn("rm /usr/share", source)


if __name__ == "__main__":
    unittest.main()
