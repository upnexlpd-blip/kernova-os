#!/usr/bin/python3
"""KERNOVA theme chooser for Debian Cinnamon."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile
from contextlib import contextmanager

import gi
from gi.repository import Gio, GLib

ROOT = Path("/usr/share/kernova/appearance")
THEMES = json.loads((ROOT / "themes.json").read_text(encoding="utf-8"))
THEME_HOME = Path("/usr/share/themes")
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "kernova-themes"
BACKUP = STATE / "previous.json"
KEYS = (
    ("org.cinnamon.desktop.interface", "gtk-theme"),
    ("org.cinnamon.theme", "name"),
    ("org.cinnamon.desktop.wm.preferences", "button-layout"),
    ("org.cinnamon", "panels-enabled"),
    ("org.cinnamon", "panels-height"),
    ("org.cinnamon.desktop.background.slideshow", "slideshow-enabled"),
    ("org.cinnamon.desktop.background", "picture-uri"),
    ("org.cinnamon.desktop.background", "picture-options"),
)


def installed(name):
    return THEME_HOME / ("KERNOVA-" + name)


@contextmanager
def locked():
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "settings.lock").open("a+") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def settings():
    schemas = Gio.SettingsSchemaSource.get_default()
    result = {}
    for schema_id, key in KEYS:
        schema = schemas.lookup(schema_id, True) if schemas else None
        if not schema or not schema.has_key(key):
            raise RuntimeError("Open this chooser in a Debian Cinnamon desktop session.")
        if schema_id not in result:
            result[schema_id] = Gio.Settings.new(schema_id)
        if not result[schema_id].is_writable(key):
            raise RuntimeError(f"The desktop setting {key} is read-only.")
    return result


def current(groups):
    values = {}
    for s, k in KEYS:
        user = groups[s].get_user_value(k)
        values[f"{s}/{k}"] = user.unpack() if user is not None else None
    return values


def write_settings(groups, values):
    for g in groups.values():
        g.delay()
    try:
        for s, k in KEYS:
            value = values[f"{s}/{k}"]
            if value is None:
                groups[s].reset(k)
            elif not groups[s].set_value(k, GLib.Variant(groups[s].get_value(k).get_type_string(), value)):
                raise RuntimeError(f"Could not apply {k}.")
    except Exception:
        for g in groups.values():
            g.revert()
        raise
    for g in groups.values():
        g.apply()
    Gio.Settings.sync()
    if current(groups) != values:
        raise RuntimeError("The settings were not saved. Check your Cinnamon session and use Restore previous.")


def bottom_panel(group, height):
    panels = list(group.get_strv("panels-enabled"))
    heights = list(group.get_strv("panels-height"))
    parsed = [item.split(":") for item in panels]
    indexed = [(i, parts) for i, parts in enumerate(parsed) if len(parts) == 3]
    primary = [(i, parts) for i, parts in indexed if parts[1] == "0"]
    if primary:
        i, parts = next(((i, a) for i, a in primary if a[2] == "bottom"), primary[0])
        panel_id = parts[0]
        panels[i] = f"{panel_id}:0:bottom"
    else:
        used = {a[0] for _, a in indexed} | {item.split(":")[0] for item in heights}
        panel_id = str(next(i for i in range(1, len(used) + 2) if str(i) not in used))
        panels.append(f"{panel_id}:0:bottom")
    entry = f"{panel_id}:{height}"
    for i, existing in enumerate(heights):
        if existing.split(":", 1)[0] == panel_id:
            heights[i] = entry
            break
    else:
        heights.append(entry)
    return panel_id, panels, heights


GROUPED = "grouped-window-list@cinnamon.org"
CLASSIC = "window-list@cinnamon.org"
PANEL_KEYS = ("panels-enabled", "panels-height")


def panel_entry(entries, panel_id):
    return next((entry for entry in entries if entry.startswith(panel_id + ":")), None)


def applet_identity(entry):
    parts = entry.split(":")
    return (parts[3].lstrip("!"), parts[4]) if len(parts) >= 5 else None


def normalize_snapshot(panel, snapshot):
    if "settings" not in snapshot:
        snapshot = {"settings": snapshot}
    owned = snapshot.setdefault("added_applets", [])
    old_applet = snapshot.pop("added_applet", None)
    old_identity = applet_identity(old_applet) if old_applet else None
    if old_identity and old_identity[0] == CLASSIC and old_identity[1] not in owned:
        owned.append(old_identity[1])
    changes = snapshot.setdefault("panel_changes", {})
    old_panel = snapshot.pop("panel_id", None)
    if old_panel:
        # Older snapshots recorded only the first panel and no applied values.
        expected = {"panels-enabled": {f"{old_panel}:0:bottom"},
                    "panels-height": {f"{old_panel}:{theme['height']}" for theme in THEMES.values()}}
        for key, baseline in snapshot.get("panel_baseline", {}).items():
            before = panel_entry(baseline, old_panel)
            live = panel_entry(panel.get_strv(key), old_panel)
            if live in expected[key] and live != before:
                changes.setdefault(old_panel, {})[key] = {"before": before, "applied": live}
    return snapshot


def record_panel_changes(panel, snapshot, panel_id, updates):
    snapshot.setdefault("panel_baseline", {key: list(panel.get_strv(key)) for key in PANEL_KEYS})
    changes = snapshot["panel_changes"].setdefault(panel_id, {})
    for key, entries in zip(PANEL_KEYS, updates):
        live = panel_entry(panel.get_strv(key), panel_id)
        applied = panel_entry(entries, panel_id)
        if live == applied:
            continue
        previous = changes.get(key)
        before = previous["before"] if previous and previous["applied"] == live else live
        changes[key] = {"before": before, "applied": applied}


def restored_panel_values(panel, snapshot, applets):
    values = dict(snapshot["settings"])
    enabled = panel.get_strv("panels-enabled")
    retained = set()
    for panel_id, changes in snapshot["panel_changes"].items():
        created = changes.get("panels-enabled")
        if created and created["before"] is None:
            live = panel_entry(enabled, panel_id)
            if live and (live != created["applied"] or any(entry.startswith(f"panel{panel_id}:") for entry in applets)):
                retained.add(panel_id)
    for key, baseline in snapshot.get("panel_baseline", {}).items():
        existing = list(panel.get_strv(key))
        restored = existing.copy()
        for panel_id, changes in snapshot["panel_changes"].items():
            change = changes.get(key)
            live = panel_entry(existing, panel_id)
            if not change or panel_id in retained or live is None or live != change["applied"]:
                continue
            before = change["before"]
            if before is None:
                restored.remove(live)
            elif key != "panels-height" or panel_entry(enabled, panel_id):
                restored[restored.index(live)] = before
        key_path = f"org.cinnamon/{key}"
        if restored != baseline and restored != existing:
            values[key_path] = restored
        elif restored != baseline:
            user = panel.get_user_value(key)
            values[key_path] = user.unpack() if user is not None else None
    return values


def label_file(instance):
    if not instance.isdecimal():
        raise ValueError("Invalid task list instance.")
    root = Path(GLib.get_user_config_dir()) / "cinnamon" / "spices"
    new = root / GROUPED / (instance + ".json")
    old = Path.home() / ".cinnamon" / "configs" / GROUPED / new.name
    return Gio.File.new_for_path(str(new if new.exists() or not old.exists() else old))


def task_labels(instance, value=None):
    # Edit just the label style, retaining launchers, grouping and other applet options.
    file = label_file(instance)
    if not file.query_exists():
        return None
    _, content, etag = file.load_contents()
    data = json.loads(content)
    item = data["title-display"]
    old = item["value"]
    if value is not None and old != value:
        item["value"] = value
        file.replace_contents(json.dumps(data, ensure_ascii=False, indent=4).encode(),
                              etag, False, Gio.FileCreateFlags.NONE, None)
    return old


def save_snapshot(snapshot):
    with tempfile.NamedTemporaryFile("w", dir=STATE, delete=False) as tmp:
        json.dump(snapshot, tmp)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, BACKUP)


def restore(groups, snapshot):
    panel = groups["org.cinnamon"]
    snapshot = normalize_snapshot(panel, snapshot)
    for instance, value in snapshot.get("labels", {}).items():
        if task_labels(instance) == 2:
            task_labels(instance, value)
    owned = {(CLASSIC, instance) for instance in snapshot["added_applets"]}
    existing = list(panel.get_strv("enabled-applets"))
    applets = [entry for entry in existing if applet_identity(entry) not in owned]
    if applets != existing and not panel.set_strv("enabled-applets", applets):
        raise RuntimeError("Could not restore the panel applets.")
    write_settings(groups, restored_panel_values(panel, snapshot, applets))
    BACKUP.unlink()
    return "Previous appearance restored."


def change(name=None):
    with locked():
        desktops = os.getenv("XDG_CURRENT_DESKTOP", "").lower().split(":")
        if "cinnamon" not in desktops and "x-cinnamon" not in desktops:
            raise RuntimeError("Sign in to Cinnamon to change its appearance.")
        groups = settings()
        panel = groups["org.cinnamon"]
        if name is None:
            if not BACKUP.exists():
                raise RuntimeError("There is no previous appearance to restore.")
            return restore(groups, json.loads(BACKUP.read_text()))

        path = installed(name)
        panel_id, panels, heights = bottom_panel(panel, THEMES[name]["height"])
        existing = list(panel.get_strv("enabled-applets"))
        snapshot = normalize_snapshot(panel, json.loads(BACKUP.read_text()) if BACKUP.exists() else current(groups))
        record_panel_changes(panel, snapshot, panel_id, (panels, heights))
        owned = {(CLASSIC, instance) for instance in snapshot["added_applets"]}
        seen = set()
        applets = []
        for entry in existing:
            identity = applet_identity(entry)
            if identity in owned:
                if identity in seen:
                    continue
                seen.add(identity)
            applets.append(entry)
        members = [entry.split(":") for entry in applets if entry.startswith(f"panel{panel_id}:")]
        tasks = [entry for entry in members if len(entry) >= 4 and entry[3].lstrip("!") in (CLASSIC, GROUPED)]
        labels = snapshot.setdefault("labels", {})
        grouped = []
        for entry in tasks:
            if len(entry) >= 5 and entry[3].lstrip("!") == GROUPED:
                old = task_labels(entry[4])
                if old is not None:
                    if old != 2:
                        labels[entry[4]] = old
                    grouped.append(entry[4])
        next_id = panel.get_int("next-applet-id")
        if not tasks:
            ids = [int(parts[4]) for item in applets if len(parts := item.split(":")) >= 5
                   and parts[4].isdigit()]
            ids.extend(int(instance) for instance in snapshot["added_applets"] if instance.isdecimal())
            ident = max(next_id, max(ids, default=-1) + 1)
            slots = [int(item[2]) for item in members if len(item) >= 4 and
                     item[1] == "left" and item[2].isdigit()]
            applets.append(f"panel{panel_id}:left:{max(slots, default=-1) + 1}:{CLASSIC}:{ident}")
            snapshot["added_applets"].append(str(ident))
            next_id = ident + 1

        save_snapshot(snapshot)
        if applets != existing:
            panel.delay()
            if not (panel.set_int("next-applet-id", next_id) and panel.set_strv("enabled-applets", applets)):
                panel.revert()
                raise RuntimeError("Could not add the panel task list.")
        for instance in grouped:
            task_labels(instance, 2)
        values = (path.name, path.name, THEMES[name]["layout"], panels, heights, False,
                  (path / "backgrounds/wallpaper.jpg").as_uri(), "zoom")
        write_settings(groups, {f"{s}/{k}": value for (s, k), value in zip(KEYS, values)})
        return f"KERNOVA {name} applied."


def chooser(initial="Ohrid"):
    gi.require_version("Gtk", "3.0")
    from gi.repository import GdkPixbuf, Gtk
    win = Gtk.Window(title="KERNOVA Appearance")
    win.set_resizable(True)
    header = Gtk.HeaderBar(title="Appearance")
    header.set_show_close_button(True)
    win.set_titlebar(header)
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=16)
    win.add(outer)
    visual = Gtk.Image()
    outer.pack_start(visual, False, False, 0)
    title = Gtk.Label(xalign=0)
    title.get_style_context().add_class("kernova-title")
    sub = Gtk.Label(xalign=0)
    sub.get_style_context().add_class("kernova-subtitle")
    headline = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    headline.add(title)
    headline.add(sub)
    outer.add(headline)
    choices = Gtk.ComboBoxText()
    for name in THEMES:
        choices.append(name, f"KERNOVA {name}")
    outer.add(choices)
    actions = Gtk.Box(spacing=8)
    restore = Gtk.Button(label="Restore previous")
    apply = Gtk.Button(label="Apply theme")
    apply.get_style_context().add_class("suggested-action")
    actions.pack_start(restore, False, False, 0)
    actions.pack_end(apply, False, False, 0)
    outer.add(actions)
    status = Gtk.Label(xalign=0, wrap=True, max_width_chars=40)
    status.set_no_show_all(True)
    outer.add(status)
    provider = [None]
    def select(combo):
        name = combo.get_active_id()
        header.set_decoration_layout(THEMES[name]["layout"])
        folder = installed(name)
        if provider[0]:
            Gtk.StyleContext.remove_provider_for_screen(win.get_screen(), provider[0])
        provider[0] = Gtk.CssProvider()
        provider[0].load_from_path(str(folder / "gtk-3.0/gtk.css"))
        Gtk.StyleContext.add_provider_for_screen(win.get_screen(), provider[0], Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        title.set_text(name)
        sub.set_text(THEMES[name]["tag"])
        visual.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(ROOT / "previews" / (name + ".jpg")), 500, 282, True))
        status.hide()
    def run_action(button, restore_requested=False):
        try:
            message = change(None if restore_requested else choices.get_active_id())
        except (RuntimeError, OSError, ValueError, KeyError, GLib.Error) as error:
            message = str(error)
        status.set_text(message)
        status.show()
        restore.set_sensitive(BACKUP.exists())
    restore.set_sensitive(BACKUP.exists())
    choices.connect("changed", select)
    choices.set_active_id(initial)
    apply.connect("clicked", run_action)
    restore.connect("clicked", run_action, True)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    return win


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--apply", choices=THEMES)
    group.add_argument("--restore", action="store_true")
    args = parser.parse_args()
    if args.apply or args.restore:
        print(change(args.apply))
    else:
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        if not Gtk.init_check()[0]:
            raise RuntimeError("Open the chooser in a graphical desktop session.")
        first = next(iter(THEMES))
        try:
            live = settings()["org.cinnamon.theme"].get_string("name").removeprefix("KERNOVA-")
        except RuntimeError:
            live = first
        chooser(live if live in THEMES else first)
        Gtk.main()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, KeyError, GLib.Error) as exc:
        sys.exit(str(exc))
