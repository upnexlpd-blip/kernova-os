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
THEMES = json.loads((ROOT / "themes.json").read_text())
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
    for instance, value in snapshot.get("labels", {}).items():
        task_labels(instance, value)
    added = snapshot.get("added_applet")
    if added:
        existing = list(panel.get_strv("enabled-applets"))
        if added in existing:
            existing.remove(added)
            if not panel.set_strv("enabled-applets", existing):
                raise RuntimeError("Could not restore the panel applets.")
    # Support the original archive chooser's flat snapshot as well.
    values = dict(snapshot.get("settings", snapshot))
    # Preserve edits made to other panels since the original snapshot.
    for key, baseline in snapshot.get("panel_baseline", {}).items():
        prefix = snapshot["panel_id"] + ":"
        existing = list(panel.get_strv(key))
        original = [item for item in baseline if item.startswith(prefix)]
        others = [item for item in existing if not item.startswith(prefix)]
        if others != [item for item in baseline if not item.startswith(prefix)]:
            pos = next((i for i, item in enumerate(existing) if item.startswith(prefix)), len(others))
            values["org.cinnamon/" + key] = others[:pos] + original + others[pos:]
    write_settings(groups, values)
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
        applets = list(panel.get_strv("enabled-applets"))
        members = [entry.split(":") for entry in applets if entry.startswith(f"panel{panel_id}:")]
        tasks = [entry for entry in members if len(entry) >= 4 and entry[3].lstrip("!") in (CLASSIC, GROUPED)]
        if BACKUP.exists():
            snapshot = json.loads(BACKUP.read_text())
            if "settings" not in snapshot:
                snapshot = {"settings": snapshot}
        else:
            snapshot = {"settings": current(groups), "panel_id": panel_id, "panel_baseline": {
                key: list(panel.get_strv(key)) for key in ("panels-enabled", "panels-height")}}
        labels = snapshot.setdefault("labels", {})
        for entry in tasks:
            if len(entry) >= 5 and entry[3].lstrip("!") == GROUPED and entry[4] not in labels:
                old = task_labels(entry[4])
                if old is not None:
                    labels[entry[4]] = old
        if not tasks and not snapshot.get("added_applet"):
            ids = [int(parts[4]) for item in applets if len(parts := item.split(":")) >= 5
                   and parts[4].isdigit()]
            ident = max(panel.get_int("next-applet-id"), max(ids, default=-1) + 1)
            slots = [int(item[2]) for item in members if len(item) >= 4 and
                     item[1] == "left" and item[2].isdigit()]
            snapshot["added_applet"] = f"panel{panel_id}:left:{max(slots, default=-1) + 1}:{CLASSIC}:{ident}"
            snapshot["next_id"] = ident + 1

        save_snapshot(snapshot)
        if not tasks and snapshot.get("added_applet"):
            panel.delay()
            if not (panel.set_int("next-applet-id", max(panel.get_int("next-applet-id"), snapshot["next_id"]))
                    and panel.set_strv("enabled-applets", applets + [snapshot["added_applet"]])):
                panel.revert()
                raise RuntimeError("Could not add the panel task list.")
        for entry in tasks:
            if len(entry) >= 5 and entry[3].lstrip("!") == GROUPED and entry[4] in labels:
                task_labels(entry[4], 2)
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
