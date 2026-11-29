import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/modes"))
from model import Store, matching, preset, recordings_folder


class Modes(unittest.TestCase):
    def test_presets_preserve_project_and_launch_roles(self):
        coding = preset("Coding", {"editor": "org.kde.kate", "folder": "/home/u/one two"}, "/videos")
        self.assertEqual(coding["folder"], "/home/u/one two")
        self.assertEqual([a["place"]["side"] for a in coding["apps"]], ["left", "right"])
        self.assertEqual(coding["theme"]["colors"], "KernovaCarbon")
        studio = preset("Studio", {}, "/videos")
        self.assertEqual(studio["folder"], "/videos")
        self.assertEqual(studio["apps"][0], {"app": "com.obsproject.Studio", "role": "app", "place": None})

    def test_match_full_project_path_even_when_basenames_agree(self):
        windows = [{"app": "kate", "id": "a", "pid": 13}, {"app": "kate", "id": "b", "pid": 17}]
        lookup = {13: {"/one/project"}, 17: {"/two/project"}}.get
        self.assertEqual(matching(windows, "kate", "editor", "/two/project", project_lookup=lookup), windows[1])
        self.assertIsNone(matching(windows, "kate", "editor", "/new/project", project_lookup=lookup))

    def test_selected_terminal_identity_has_priority(self):
        windows = [{"app": "konsole", "id": "a", "pid": 1}, {"app": "konsole", "id": "b", "pid": 2}]
        self.assertEqual(matching(windows, "konsole", "terminal", "/project", "b", lambda p: set()), windows[1])
        self.assertIsNone(matching(windows[:1], "konsole", "terminal", "/project", "b", lambda p: set()))

    def test_store_round_trip_edit_rename_delete(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            store = Store(root)
            store.data["custom"]["uuid"] = {"name": "KERNOVA Dev", "theme": {"colors": "KernovaCarbon"}}
            store.save()
            store = Store(root)
            store.data["custom"]["uuid"]["name"] = "Dev Work"
            store.save()
            self.assertEqual(json.loads(store.path.read_text())["custom"]["uuid"]["name"], "Dev Work")
            del store.data["custom"]["uuid"]
            store.save()
            self.assertEqual(Store(root).data["custom"], {})

    def test_recordings_use_the_active_obs_profile(self):
        with tempfile.TemporaryDirectory() as path:
            config = Path(path)
            root = config / "obs-studio"
            profile = root / "basic/profiles/Personal"
            profile.mkdir(parents=True)
            self.assertEqual(recordings_folder(config, "/videos"), "/videos")
            (root / "global.ini").write_text("[Basic]\nProfileDir=Personal\n")
            (profile / "basic.ini").write_text("[Output]\nMode=Advanced\n[AdvOut]\nRecFilePath=/my recordings\n")
            self.assertEqual(recordings_folder(config, "/videos"), "/my recordings")

    def test_moved_shell_uses_another_terminal(self):
        win = {"app": "konsole", "id": "a", "pid": 13}
        self.assertIsNone(matching([win], "konsole", "terminal", "/new", "a", lambda pid: {"/old"}))

    def test_layout_and_image_inputs(self):
        widget = ROOT / "packages/defaults/plasma/plasmoids/org.kernova.modes"
        self.assertEqual(json.loads((widget / "metadata.json").read_text())["KPlugin"]["Id"], widget.name)
        self.assertIn(widget.name, (ROOT / "packages/defaults/plasma/updates/kernova-add-modes.js").read_text())
        self.assertIn("kernova-desktop", (ROOT / "config/profiles/preview.list.chroot").read_text().split())
