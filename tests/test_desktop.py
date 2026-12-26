import ast
import base64
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import installer


class DesktopAssetTests(unittest.TestCase):
    def test_reference_config_is_valid_and_portable(self):
        source = (installer.HERE / "assets/qtile/config.py").read_text()
        tree = ast.parse(source)
        values = {
            node.targets[0].id: node.value.value
            for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
            and isinstance(node.value, ast.Constant)
        }
        self.assertEqual(values["mod"], "mod1")
        self.assertEqual(values["terminal"], "alacritty")
        self.assertIn('Key([], "F12", lazy.spawn("alacritty"))', source)
        self.assertIn('wallpaper="/usr/share/backgrounds/arch-installer/arch_black_and_white_simple.png"', source)
        self.assertNotIn("/home/joshua", source)
        self.assertIn("Permission is hereby granted", source)

    def test_bar_has_no_placeholder_labels(self):
        source = (installer.HERE / "assets/qtile/config.py").read_text()
        self.assertNotIn('widget.TextBox("default config"', source)
        self.assertNotIn("Press &lt;M-r&gt; to spawn", source)

    def test_clean_workspace_bar_and_logout(self):
        source = (installer.HERE / "assets/qtile/config.py").read_text()
        self.assertIn("WorkspaceBox(", source)
        self.assertIn('highlight_method="line"', source)
        self.assertIn('default_text="Log Out"', source)
        self.assertNotIn("widget.CurrentLayout()", source)
        self.assertIn("margin=4", source)
        self.assertIn('countdown_format="Cancel {}s"', source)
        self.assertIn("width=90", source)
        self.assertIn("--corner-radius 12", source)
        self.assertIn("--backend xrender --no-use-damage", source)
        self.assertIn("--active-opacity 0.94 --inactive-opacity 0.90", source)

    def test_workspace_bar_keeps_two_and_shows_other_used_or_viewed_groups(self):
        tree = ast.parse((installer.HERE / "assets/qtile/config.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "WorkspaceBox")
        groups = [SimpleNamespace(name=str(i), windows=[], screen=None) for i in range(1, 10)]
        class GroupBox:
            @property
            def groups(self):
                return groups
        namespace = {"widget": SimpleNamespace(GroupBox=GroupBox)}
        exec(compile(ast.Module(body=[cls], type_ignores=[]), "config.py", "exec"), namespace)
        box = namespace["WorkspaceBox"]()
        self.assertEqual([g.name for g in box.groups], ["1", "2"])
        groups[3].windows = [object()]
        groups[7].screen = object()
        self.assertEqual([g.name for g in box.groups], ["1", "2", "4", "8"])
        groups[3].windows = []
        groups[7].screen = None
        self.assertEqual([g.name for g in box.groups], ["1", "2"])

    def test_compositor_is_only_started_for_x11(self):
        tree = ast.parse((installer.HERE / "assets/qtile/config.py").read_text())
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                        and n.name == "start_x11_compositor")
        function.decorator_list = []
        for backend, available, calls in (("wayland", True, 0), ("x11", False, 0), ("x11", True, 1)):
            spawn = unittest.mock.Mock()
            namespace = {"qtile": SimpleNamespace(core=SimpleNamespace(name=backend), spawn=spawn),
                         "shutil": SimpleNamespace(which=lambda _: available)}
            exec(compile(ast.Module(body=[function], type_ignores=[]), "config.py", "exec"), namespace)
            namespace["start_x11_compositor"]()
            self.assertEqual(spawn.call_count, calls)

    def test_window_borders_do_not_highlight_focus_in_red(self):
        source = (installer.HERE / "assets/qtile/config.py").read_text()
        self.assertNotIn("#d75f5f", source)
        self.assertNotIn("#8f3d3d", source)
        self.assertEqual(source.count('border_focus="#eeeeee"'), 3)
        self.assertEqual(source.count('border_normal="#404040"'), 3)
        self.assertIn('border_focus_stack="#eeeeee"', source)
        self.assertIn('border_normal_stack="#404040"', source)

    def test_title_centres_on_screen_and_stays_inside_widget(self):
        tree = ast.parse((installer.HERE / "assets/qtile/config.py").read_text())
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                        and n.name == "centered_title_padding")
        namespace = {}
        exec(compile(ast.Module(body=[function], type_ignores=[]), "config.py", "exec"), namespace)
        padding = namespace["centered_title_padding"]
        self.assertEqual(padding(1024, 80, 600, 100), 382)
        self.assertEqual(padding(640, 80, 200, 190), 10)
        self.assertEqual(padding(640, 80, 100, 300), 0)

    def run_compatibility_guard(self, extension):
        tree = ast.parse((installer.HERE / "assets/qtile/config.py").read_text())
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                        and node.name == "ensure_x11_unmap_compatibility")
        module = ast.Module(body=[function], type_ignores=[])
        xproto = ModuleType("xcffib.xproto")
        xproto.xprotoExtension = extension
        xcffib = ModuleType("xcffib")
        xcffib.xproto = xproto
        namespace = {}
        exec(compile(module, "config.py", "exec"), namespace)
        with patch.dict("sys.modules", {"xcffib": xcffib, "xcffib.xproto": xproto}):
            namespace["ensure_x11_unmap_compatibility"]()

    def test_x11_compatibility_uses_the_unchecked_operation(self):
        class Extension:
            def UnmapWindow(self, window, is_checked=False):
                return window, is_checked

        self.run_compatibility_guard(Extension)
        self.assertEqual(Extension().UnmapWindowUnchecked(42), (42, False))
        first = Extension.UnmapWindowUnchecked
        self.run_compatibility_guard(Extension)
        self.assertIs(Extension.UnmapWindowUnchecked, first)

    def test_x11_compatibility_preserves_an_upstream_implementation(self):
        class Extension:
            def UnmapWindowUnchecked(self, window):
                return "upstream", window

        original = Extension.UnmapWindowUnchecked
        self.run_compatibility_guard(Extension)
        self.assertIs(Extension.UnmapWindowUnchecked, original)

    def test_wallpaper_matches_the_authorized_original(self):
        wallpaper = (installer.HERE / "assets/wallpapers/arch_black_and_white_simple.png").read_bytes()
        self.assertTrue(wallpaper.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(hashlib.sha256(wallpaper).hexdigest(),
                         "4dad40f48b9369eacd333cdd2e7de8e3c3f2fd3c02c103f88f99fce60229b0bb")

    def test_all_desktop_assets_survive_the_archinstall_handoff(self):
        command = installer.load_defaults()["custom_commands"][0]
        shell, flag, script = shlex.split(command)
        self.assertEqual((shell, flag), ("bash", "-c"))
        encoded_lines = [shlex.split(line) for line in script.splitlines() if line.startswith("printf %s ")]
        self.assertEqual(len(encoded_lines), len(installer.DESKTOP_FILES) + 1)
        for (source, destination), tokens in zip(installer.DESKTOP_FILES, encoded_lines):
            self.assertEqual(base64.b64decode(tokens[2]), (installer.HERE / source).read_bytes())
            self.assertEqual(tokens[-1], destination)
        self.assertEqual(base64.b64decode(encoded_lines[-1][2]),
                         (installer.HERE / "scripts/configure-target.sh").read_bytes())
        self.assertNotIn("curl ", script)
        self.assertNotIn("wget ", script)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() == 0, "isolated deployment test requires Linux root")
class DesktopDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.source = self.root / "usr/share/arch-installer/qtile/config.py"
        self.source.parent.mkdir(parents=True)
        shutil.copyfile(installer.HERE / "assets/qtile/config.py", self.source)
        (self.root / "etc").mkdir()
        (self.root / "etc/passwd").write_text(
            "root:x:0:0:root:/root:/bin/bash\n"
            "alice:x:1000:1000:Alice:/home/alice:/bin/bash\n"
            "bob:x:1001:1001:Bob:/home/bob:/bin/bash\n"
            "daemon:x:999:999:Daemon:/home/daemon:/usr/bin/nologin\n"
        )
        for user in ("alice", "bob", "daemon"):
            (self.root / "home" / user).mkdir(parents=True)

    def tearDown(self):
        self.directory.cleanup()

    def deploy(self):
        subprocess.run(["bash", str(installer.HERE / "scripts/install-desktop.sh"), str(self.root)],
                       check=True, capture_output=True, text=True)

    def test_seed_created_users_and_future_users_without_fixed_username(self):
        self.deploy()
        self.assertEqual((self.root / "etc/skel/.config/qtile/config.py").read_bytes(), self.source.read_bytes())
        for user, uid in (("alice", 1000), ("bob", 1001)):
            target = self.root / "home" / user / ".config/qtile/config.py"
            self.assertEqual(target.read_bytes(), self.source.read_bytes())
            self.assertEqual(target.stat().st_uid, uid)
            self.assertEqual(target.parent.stat().st_uid, uid)
        self.assertFalse((self.root / "home/daemon/.config").exists())
        self.assertFalse((self.root / "root").exists())

    def test_existing_config_and_directory_permissions_survive_repeated_runs(self):
        config_dir = self.root / "home/alice/.config"
        config_dir.mkdir(mode=0o700)
        qtile_dir = config_dir / "qtile"
        qtile_dir.mkdir()
        config = qtile_dir / "config.py"
        config.write_text("# existing customization\n")
        self.deploy()
        self.deploy()
        self.assertEqual(config.read_text(), "# existing customization\n")
        self.assertEqual(config_dir.stat().st_mode & 0o777, 0o700)

    def test_user_symlink_is_preserved_and_not_followed(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        (self.root / "home/alice/.config").symlink_to(elsewhere, target_is_directory=True)
        self.deploy()
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.assertTrue((self.root / "home/alice/.config").is_symlink())


if __name__ == "__main__":
    unittest.main()
