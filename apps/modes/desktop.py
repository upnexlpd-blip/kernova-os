"""Plasma application, theme and notification adapters."""
import os
from pathlib import Path
import subprocess
import time

import dbus
from gi.repository import Gio, GLib

from model import matching
from notifications import NAME

EDITORS = {"kate", "code", "code-insiders", "codium", "subl", "geany", "emacs"}
TERMINALS = {"konsole", "gnome-terminal", "xfce4-terminal", "xterm", "alacritty", "kitty"}
ALIASES = {"obs": "com.obsproject.Studio", "steam": "steam", "steamwebhelper": "steam"}


def executable(info):
    return os.path.basename(info.get_executable())


class Applications:
    def __init__(self):
        self.apps = {info.get_id().removesuffix(".desktop"): info for info in Gio.AppInfo.get_all()
                     if isinstance(info, Gio.DesktopAppInfo) and info.should_show() and info.get_id()}
        self.aliases = {}
        for key, info in self.apps.items():
            for alias in (key, info.get_startup_wm_class(), executable(info), key.split(".")[-1]):
                if alias:
                    self.aliases.setdefault(alias.casefold(), key)
        for alias, key in ALIASES.items():
            if key in self.apps:
                self.aliases[alias] = key

    def resolve(self, key):
        if key in self.apps:
            return key
        return self.aliases.get(key.removesuffix(".desktop").casefold(), key)

    def role(self, app):
        info = self.apps.get(app)
        if info:
            prog = executable(info)
            if prog in EDITORS:
                return "editor"
            if prog in TERMINALS:
                return "terminal"
            if prog in {"dolphin", "nemo", "thunar", "nautilus"}:
                return "folder"
        return "app"

    def launch(self, app, role, folder):
        info = self.apps[app]
        program = executable(info)
        args = None
        if role == "editor":
            flags = {"kate": ["--startanon"], "code": ["--new-window"], "codium": ["--new-window"],
                     "code-insiders": ["--new-window"], "subl": ["--new-window"], "geany": ["--new-instance"]}
            if program in EDITORS:
                args = [info.get_executable(), *flags.get(program, []), folder]
        elif role == "terminal":
            switches = {"konsole": ["--separate", "--workdir", folder], "gnome-terminal": ["--window", "--working-directory", folder],
                        "xfce4-terminal": ["--disable-server", "--working-directory", folder],
                        "alacritty": ["--working-directory", folder], "kitty": ["--directory", folder], "xterm": []}
            if program not in switches:
                raise ValueError(f"{info.get_display_name()} has no supported working-directory option.")
            args = [info.get_executable(), *switches[program]]
        elif role == "folder" and program == "dolphin":
            args = [info.get_executable(), "--new-window", folder]
        if args:
            return subprocess.Popen(args, cwd=folder, start_new_session=True, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL).pid
        files = [Gio.File.new_for_path(folder)] if role in ("folder", "editor") and folder else []
        info.launch(files, None)
        return None

    def windows(self, bridge):
        windows = bridge.query()
        if not bridge.available:
            for proc in Path("/proc").iterdir():
                if not proc.name.isdigit():
                    continue
                try:
                    if proc.stat().st_uid != os.getuid():
                        continue
                    app = self.resolve(Path(os.readlink(proc / "exe")).name)
                    if app in self.apps:
                        windows.append({"id": "pid:" + proc.name, "pid": int(proc.name), "app": app, "title": "", "place": None})
                except OSError:
                    continue
        for w in windows:
            w["app"] = self.resolve(w["app"])
        return windows


def current_theme():
    def setting(group, key, default):
        return subprocess.check_output(["kreadconfig6", "--file", "kdeglobals", "--group", group,
                                        "--key", key, "--default", default], text=True).strip()
    return {"global": setting("KDE", "LookAndFeelPackage", "org.kde.breeze.desktop"),
            "colors": setting("General", "ColorScheme", "BreezeLight")}


def apply_theme(theme):
    roots = [Path(GLib.get_user_data_dir()), *(Path(p) for p in GLib.get_system_data_dirs())]
    global_id, colors = theme["global"], theme["colors"]
    for item, relative in [(global_id, Path("plasma/look-and-feel") / global_id / "metadata.json"),
                           (colors, Path("color-schemes") / (colors + ".colors"))]:
        if not any((base / relative).is_file() for base in roots):
            return f"Theme {item} is unavailable. Your current appearance was kept."
    before = current_theme()
    if before["global"] != global_id:
        subprocess.run(["plasma-apply-lookandfeel", "--apply", global_id], check=True, capture_output=True)
    if current_theme()["colors"] != colors:
        subprocess.run(["plasma-apply-colorscheme", colors], check=True, capture_output=True)
    return ""


def gaming(bus, active):
    if active or bus.name_has_owner(NAME):
        service = bus.get_object(NAME, "/Gaming")
        dbus.Interface(service, NAME).SetGaming(active)


def activate(mode, apps, bridge, session, choose, persist, notify, apply=apply_theme, pause=time.sleep):
    warnings = []
    try:
        msg = apply(mode["theme"])
        if msg:
            warnings.append(msg)
    except (OSError, subprocess.SubprocessError) as e:
        warnings.append(f"Could not apply {mode['theme']['global']}: {e}")
    try:
        notify()
    except dbus.DBusException as e:
        warnings.append(f"Plasma could not change the Gaming notification pause: {e.get_dbus_message()}")
    folder = os.path.realpath(mode["folder"]) if mode["folder"] else ""
    bindings = session.setdefault("windows", {})
    used, actions = set(), {}
    for index, spec in enumerate(mode["apps"]):
        role = spec["role"]
        app = choose(spec["app"], role)
        if not app:
            warnings.append(f"Skipped missing application {spec['app']}.")
            continue
        scoped = bool(folder and role in ("editor", "terminal", "folder"))
        if scoped and not os.path.isdir(folder):
            warnings.append(f"Folder unavailable for {app}: {folder}")
            continue
        key = "\n".join((app, role, folder if scoped else "", str(sum(
            s["app"] == spec["app"] and s["role"] == role for s in mode["apps"][:index]))))
        windows = [w for w in apps.windows(bridge) if w["id"] not in used]
        match = matching(windows, app, role, folder, bindings.get(key))
        if not match:
            before = {w["id"] for w in windows}
            try:
                pid = apps.launch(app, role, folder)
            except (OSError, GLib.Error, ValueError) as e:
                warnings.append(f"Could not open {app}: {e}")
                continue
            for attempt in range(40):
                windows = [w for w in apps.windows(bridge) if w["id"] not in before | used]
                candidates = [w for w in windows if w["app"] == app]
                match = next((w for w in candidates if pid and w["pid"] == pid), None)
                if not match:
                    match = matching(candidates, app, role, folder)
                if not match and len(candidates) == 1:
                    match = candidates[0]
                if match:
                    break
                pause(.15)
        if match:
            bindings[key] = match["id"]
            used.add(match["id"])
            actions[match["id"]] = {"place": spec.get("place"), "focus": False}
            persist()
    if actions and bridge.available:
        next(iter(actions.values()))["focus"] = True
        bridge.query(actions)
    return warnings
