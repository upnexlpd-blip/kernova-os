"""Exercise saved launchers, actual file snapshots and the opt-in timer."""
import os
from pathlib import Path
import shlex
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1] / "apps" / "welcome"
sys.path.insert(0, str(APP))
import pro_actions as tools


class ProToolsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.enterContext(patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.home / ".config"),
                                                 "XDG_DATA_HOME": str(self.home / ".local/share")}))

    def test_automatic_native_and_steam_profiles(self):
        key = tools.save_entry("game", "Race", 'game "Track One" --level=2', profile="gaming")
        self.assertIn(f"launch {key}", tools.shortcut_path(key).read_text(encoding="utf-8"))
        self.assertTrue(tools.steam_options(key).endswith(f"{key} -- %command%"))
        with patch.object(os, "execv") as run:
            tools.launch(key)
            run.assert_called_with(tools.RUNNER, [tools.RUNNER, "gaming", "--", "game", "Track One", "--level=2"])
        tools.save_entry("game", "Race", "", profile="maximum", key=key)
        self.assertFalse(tools.shortcut_path(key).exists())
        with patch.object(os, "execv") as run:
            tools.launch(key, ["/path/game file", "a;b"])
            run.assert_called_with(tools.RUNNER, [tools.RUNNER, "maximum", "--", "/path/game file", "a;b"])
        tools.remove_entry(key)
        self.assertFalse(tools.entries("game"))

    def test_workspace_starts_both_tools_in_project_and_checks_all_before_launch(self):
        project = self.home / "project folder"
        project.mkdir()
        commands = [shlex.join([sys.executable, "-c", "import pathlib,sys; pathlib.Path(sys.argv[1]).write_text(str(pathlib.Path.cwd()))", name])
                    for name in ("first tool", "second tool")]
        key = tools.save_entry("workspace", "Project", "\n".join(commands), directory=project)
        tools.launch(key)
        for i in range(100):
            if all((project / f).exists() for f in ("first tool", "second tool")):
                break
            time.sleep(.03)
        for name in ("first tool", "second tool"):
            self.assertEqual((project / name).read_text(), str(project))
        tools.save_entry("workspace", "Project", commands[0] + "\nno_such_kernova_qa_app", directory=project, key=key)
        with patch("pro_actions.subprocess.Popen") as launch:
            with self.assertRaisesRegex(ValueError, "Program not found"):
                tools.launch(key)
            launch.assert_not_called()

    def test_two_snapshots_and_non_destructive_restore(self):
        src = self.home / "Documents"
        drive = self.root / "mounted backup drive"
        src.mkdir()
        drive.mkdir()
        self.assertRaises(ValueError, tools.save_backup_paths, src, src)
        self.assertRaises(ValueError, tools.save_backup_paths, drive, src)
        self.assertRaises(ValueError, tools.save_backup_paths, self.home, src)
        tools.save_backup_paths(src, drive)
        file = src / "example.txt"
        file.write_text("first")
        if os.name == "posix":
            (src / "outside-link").symlink_to(self.root)
            os.mkfifo(src / "pipe")
        first = tools.backup()
        file.write_text("current")
        second = tools.backup()
        self.assertEqual(set(tools.snapshots(drive)), {first, second})
        result = tools.restore(drive, first, self.home)
        self.assertEqual((result / "example.txt").read_text(), "first")
        self.assertEqual(file.read_text(), "current")
        self.assertFalse((result / "outside-link").exists())
        self.assertNotEqual(tools.restore(drive, first, self.home), result)
        self.assertRaises(ValueError, tools.restore, drive, "../unrelated", self.home)
        self.assertRaises(ValueError, tools.restore, drive, first, drive / "Kernova Backups")
        with patch.object(tools, "copy_files", side_effect=OSError("drive full")):
            self.assertRaises(OSError, tools.backup)
        self.assertEqual(set(tools.snapshots(drive)), {first, second})
        self.assertFalse(list((drive / "Kernova Backups").glob(".working-*")))

    def test_scheduling_is_explicit_and_uses_user_manager(self):
        drive = self.root / "drive"
        drive.mkdir()
        with patch("pro_actions.subprocess.run") as systemctl:
            self.assertRaises(ValueError, tools.schedule, True)
            tools.save_backup_paths(self.home, drive)
            systemctl.assert_not_called()
            tools.schedule(True)
            self.assertEqual(systemctl.call_args.args[0], ["systemctl", "--user", "enable", "--now", tools.TIMER])
            tools.schedule(False)
            self.assertEqual(systemctl.call_args.args[0], ["systemctl", "--user", "disable", "--now", tools.TIMER])

    def test_cli_denies_unactivated_backup(self):
        with patch("pro_license.is_active", return_value=False), patch.object(sys, "argv", ["pro_actions.py", "backup"]):
            with patch.object(tools, "backup") as action, self.assertRaises(SystemExit):
                tools.main()
            action.assert_not_called()
