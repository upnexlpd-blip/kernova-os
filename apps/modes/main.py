"""User-facing command used by the KERNOVA Modes Plasma widget."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys
import uuid

from model import Store, preset, recordings_folder

PRESETS = ("Coding", "Gaming", "Studio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["list", "save", "manage", "activate"])
    parser.add_argument("mode", nargs="?")
    args = parser.parse_args()
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    store = Store(config / "kernova/modes")
    session = Store(Path(os.environ["XDG_RUNTIME_DIR"]) / "kernova-modes")
    if args.action == "list":
        active = session.data.get("active")
        custom = store.data["custom"]
        print(json.dumps({"active": custom.get(active, {}).get("name", active if active in PRESETS else ""),
                          "modes": [{"id": k, "name": m["name"]} for k, m in custom.items()]}))
        return
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtCore import QStandardPaths
    from desktop import Applications, activate, gaming
    from dialogs import choose_folder, edit, manage, pick_app
    from windows import Windows
    app = QApplication(sys.argv[:1])
    app.setApplicationDisplayName("KERNOVA Modes")
    with (session.directory / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        store = Store(store.directory)
        session = Store(session.directory)
        apps, bridge = Applications(), Windows()
        custom = store.data["custom"]
        if args.action == "manage":
            manage(store, apps, bridge, PRESETS)
        elif args.action == "save":
            mode = edit(apps, bridge, reserved={s.casefold() for s in PRESETS} |
                        {m["name"].casefold() for m in custom.values()})
            if mode:
                custom[uuid.uuid4().hex] = mode
                store.save()
        else:
            ident = args.mode
            if ident == "Coding" and not store.data["coding"]:
                editor = pick_app(apps, "editor", "Choose your project editor")
                if not editor:
                    return
                folder = choose_folder("", "Choose your Coding project folder")
                if not folder:
                    return
                store.data["coding"] = {"editor": editor, "folder": folder}
                store.save()
            if ident in PRESETS:
                videos = QStandardPaths.writableLocation(QStandardPaths.MoviesLocation)
                if ident == "Studio":
                    default = videos
                    videos = recordings_folder(config, default)
                    if videos == default:
                        Path(videos).mkdir(parents=True, exist_ok=True)
                mode = preset(ident, store.data["coding"], videos)
            else:
                mode = custom[ident]
            def choose(key, role):
                choices = store.data["alternatives"]
                alias = apps.resolve(key)
                if alias not in apps.apps:
                    alias = apps.resolve(choices.get(key, key))
                if alias in apps.apps:
                    return alias
                alt = pick_app(apps, role, f"{key} is unavailable. Choose an installed alternative or Cancel to skip.")
                if alt:
                    choices[key] = alt
                    store.save()
                return alt
            def notifications():
                gaming(bridge.bus, ident == "Gaming")
            warnings = activate(mode, apps, bridge, session.data, choose, session.save, notifications)
            session.data["active"] = ident
            session.save()
            if warnings:
                QMessageBox.information(None, "KERNOVA Modes", "\n".join(warnings))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
