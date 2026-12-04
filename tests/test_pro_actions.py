"""Exercise saved launchers, actual file snapshots and the opt-in timer."""
import json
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

    def test_absent_drive_never_saves_into_its_fallback_directory(self):
        drive = self.root / "drive"
        drive.mkdir()
        original = self.root / "detached"
        (self.home / "file").write_text("first")
        tools.save_backup_paths(self.home, drive)
        key = tools.backup()
        drive.rename(original)
        fallback = drive / "Kernova Backups"
        fallback.mkdir(parents=True)

        with self.assertRaisesRegex(ValueError, "unavailable or has changed"):
            tools.backup()
        with self.assertRaisesRegex(ValueError, "unavailable or has changed"):
            tools.save_backup_paths(self.home, drive)
        with patch("pro_actions.subprocess.run") as systemctl:
            with self.assertRaisesRegex(ValueError, "unavailable or has changed"):
                tools.schedule(True)
            systemctl.assert_not_called()
        self.assertFalse(list(fallback.iterdir()))

        fallback.rmdir()
        drive.rmdir()
        original.rename(drive)
        second = tools.backup()
        self.assertEqual(set(tools.snapshots(drive)), {key, second})

    def test_legacy_archive_stays_readable_and_can_be_confirmed_in_place(self):
        drive = self.root / "local backup"
        drive.mkdir()
        (self.home / "file").write_text("before upgrade")
        tools.save_backup_paths(self.home, drive)
        key = tools.backup()
        (drive / "Kernova Backups" / tools.DESTINATION_MARKER).unlink()
        previous = {"source": str(self.home), "destination": str(drive)}
        tools.write_text(tools.config_dir() / "backup.json", json.dumps(previous))

        with self.assertRaisesRegex(ValueError, "Browse to select"):
            tools.backup()
        with self.assertRaisesRegex(ValueError, "Browse to select"):
            tools.save_backup_paths(self.home, drive)
        self.assertEqual(tools.backup_settings(), previous)
        restored = tools.restore(drive, key, self.home)
        self.assertEqual((restored / "file").read_text(), "before upgrade")

        tools.save_backup_paths(self.home, drive, confirm_destination=True)
        second = tools.backup()
        self.assertEqual(set(tools.snapshots(drive)), {key, second})

    @unittest.skipUnless(sys.platform == "linux", "requires Linux directory descriptors")
    def test_started_backup_stays_on_the_opened_directory_if_path_is_replaced(self):
        drive = self.root / "drive"
        drive.mkdir()
        detached = self.root / "detached"
        (self.home / "file").write_text("source")
        tools.save_backup_paths(self.home, drive)
        read_identity = tools.destination_id

        def replace_path(archive):
            identity = read_identity(archive)
            drive.rename(detached)
            (drive / "Kernova Backups").mkdir(parents=True)
            return identity

        with patch.object(tools, "destination_id", side_effect=replace_path):
            key = tools.backup()
        self.assertEqual(tools.snapshots(detached), [key])
        self.assertFalse(list((drive / "Kernova Backups").iterdir()))

    def test_cli_denies_unactivated_backup(self):
        with patch("pro_license.is_active", return_value=False), patch.object(sys, "argv", ["pro_actions.py", "backup"]):
            with patch.object(tools, "backup") as action, self.assertRaises(SystemExit):
                tools.main()
            action.assert_not_called()
