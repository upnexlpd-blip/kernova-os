"""Exercise Appearance snapshots without changing the current desktop."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import os
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class Variant:
    def __init__(self, _signature, value):
        self.value = value

    def unpack(self):
        return self.value

    def get_type_string(self):
        return ""


class Settings:
    def __init__(self, **defaults):
        self.defaults = defaults
        self.values = {}

    def get_user_value(self, key):
        return Variant("", self.values[key]) if key in self.values else None

    def get_value(self, key):
        return self.get_user_value(key) or Variant("", self.defaults.get(key))

    def set_value(self, key, variant):
        self.values[key] = variant.unpack()
        return True

    def reset(self, key):
        self.values.pop(key, None)

    def get_strv(self, key):
        return self.get_value(key).unpack()

    get_int = get_strv

    def set_strv(self, key, value):
        return self.set_value(key, Variant("", value))

    set_int = set_strv

    def delay(self):
        pass

    apply = delay
    revert = delay


def import_appearance():
    spec = spec_from_file_location("kernova_appearance", ROOT / "apps/appearance/themes.py")
    module = module_from_spec(spec)
    native = {"gi": SimpleNamespace(), "gi.repository": SimpleNamespace(
        Gio=SimpleNamespace(Settings=SimpleNamespace(sync=lambda: None)), GLib=SimpleNamespace(Variant=Variant))}
    if sys.platform == "win32":
        native["fcntl"] = SimpleNamespace(flock=lambda *_: None, LOCK_EX=1)
    read_text = Path.read_text

    def manifest(path, *args, **kwargs):
        if path.as_posix() == "/usr/share/kernova/appearance/themes.json":
            path = ROOT / "branding/cinnamon/themes.json"
        return read_text(path, *args, **kwargs)

    with patch.dict(sys.modules, native), patch.object(Path, "read_text", manifest):
        spec.loader.exec_module(module)
    return module


themes = import_appearance()


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        directory = Path(temp)
        self.state = directory / "previous.json"
        self.groups = {schema: Settings() for schema, _ in themes.KEYS}
        self.panel = Settings(**{
            "panels-enabled": ["1:0:top", "2:1:bottom", "3:2:top"],
            "panels-height": ["1:42", "2:46", "3:50"],
            "enabled-applets": [], "next-applet-id": 1,
        })
        self.groups["org.cinnamon"] = self.panel
        self.enterContext(patch.multiple(themes, STATE=directory, BACKUP=self.state, THEME_HOME=directory,
                                         settings=lambda: self.groups))
        self.enterContext(patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "X-Cinnamon"}))

    def test_changing_primary_panel_uses_distinct_applets_and_restores_each_height(self):
        themes.change("Carbon")
        self.panel.set_strv("panels-enabled", ["1:1:top", "2:0:bottom", "3:2:top"])
        self.panel.set_strv("panels-height", ["1:34", "2:46", "3:61"])
        themes.change("Paper")
        themes.change("Paper")
        self.assertEqual(self.panel.get_strv("enabled-applets"), [
            f"panel1:left:0:{themes.CLASSIC}:1", f"panel2:left:0:{themes.CLASSIC}:2"])
        self.assertEqual(self.panel.get_strv("panels-height"), ["1:34", "2:40", "3:61"])

        themes.change()

        self.assertEqual(self.panel.get_strv("panels-enabled"), ["1:1:top", "2:0:bottom", "3:2:top"])
        self.assertEqual(self.panel.get_strv("panels-height"), ["1:42", "2:46", "3:61"])
        self.assertEqual(self.panel.get_strv("enabled-applets"), [])
        self.assertFalse(self.state.exists())

    def test_restore_removes_a_moved_instance_and_keeps_the_users_window_list(self):
        themes.change("Carbon")
        original, = self.panel.get_strv("enabled-applets")
        user = f"panel1:left:0:{themes.CLASSIC}:12"
        self.panel.set_strv("enabled-applets", [original.replace("panel1:left:0", "panel2:center:2"), user])
        themes.change()

        self.assertEqual(self.panel.get_strv("enabled-applets"), [user])
        self.assertIsNone(self.panel.get_user_value("panels-enabled"))

    def test_reapply_preserves_user_height_and_grouped_task_label_edits(self):
        task = f"panel1:left:0:{themes.GROUPED}:7"
        self.panel.set_strv("enabled-applets", [task])
        labels = {"7": 0}

        def task_labels(instance, value=None):
            previous = labels[instance]
            if value is not None:
                labels[instance] = value
            return previous

        with patch.object(themes, "task_labels", task_labels):
            themes.change("Carbon")
            self.assertEqual(labels["7"], 2)
            self.panel.set_strv("panels-height", ["1:62", "2:46", "3:50"])
            labels["7"] = 1
            themes.change("Paper")
            self.assertEqual(labels["7"], 2)
            themes.change()

        self.assertEqual(labels["7"], 1)
        self.assertEqual(self.panel.get_strv("panels-height"), ["1:62", "2:46", "3:50"])
        self.assertEqual(self.panel.get_strv("enabled-applets"), [task])

    def test_restore_keeps_a_created_panel_when_the_user_adds_an_applet(self):
        self.panel.set_strv("panels-enabled", ["2:1:bottom"])
        self.panel.set_strv("panels-height", ["2:46"])
        themes.change("Carbon")
        user = "panel1:right:0:calendar@cinnamon.org:7"
        self.panel.set_strv("enabled-applets", self.panel.get_strv("enabled-applets") + [user])
        themes.change()

        self.assertIn("1:0:bottom", self.panel.get_strv("panels-enabled"))
        self.assertEqual(self.panel.get_strv("enabled-applets"), [user])

    def test_legacy_snapshot_recognizes_and_removes_duplicate_instances(self):
        entry = f"panel1:left:0:{themes.CLASSIC}:4"
        old = {"settings": themes.current(self.groups), "panel_id": "1", "added_applet": entry,
               "panel_baseline": {key: self.panel.get_strv(key) for key in themes.PANEL_KEYS}}
        self.state.write_text(json.dumps(old), encoding="utf-8")
        self.panel.set_strv("panels-enabled", ["1:0:bottom", "2:1:bottom", "3:2:top"])
        self.panel.set_strv("panels-height", ["1:34", "2:46", "3:50"])
        moved = entry.replace("left:0", "center:1")
        self.panel.set_strv("enabled-applets", [moved, moved])

        themes.change("Paper")
        self.assertEqual(self.panel.get_strv("enabled-applets"), [moved])
        themes.change()
        self.assertEqual(self.panel.get_strv("enabled-applets"), [])
        self.assertIsNone(self.panel.get_user_value("panels-height"))
