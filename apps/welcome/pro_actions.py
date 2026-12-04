"""User-scoped launchers and dated backups for the activated Pro edition."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import uuid
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone


CLI = "/usr/share/kernova/welcome/pro_actions.py"
RUNNER = "/usr/bin/kernova-performance-run"
PROFILES = ("gaming", "coding", "battery", "maximum")
TIMER = "kernova-pro-backup.timer"


def config_dir():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kernova-pro"


def applications_dir():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"


def write_text(path, content):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def entry_path(key):
    if not re.fullmatch(r"[0-9a-f]{32}", key):
        raise ValueError("Invalid launcher identifier.")
    return config_dir() / "launchers" / (key + ".json")


def shortcut_path(key):
    return applications_dir() / ("org.kernova.pro." + key + ".desktop")


def load_entry(key):
    return json.loads(entry_path(key).read_text(encoding="utf-8"))


def entries(kind):
    items = []
    for file in (config_dir() / "launchers").glob("*.json"):
        entry = load_entry(file.stem)
        if entry["kind"] == kind:
            items.append((file.stem, entry))
    return sorted(items, key=lambda item: item[1]["name"].casefold())


def command_lines(text):
    return [shlex.split(line) for line in text.splitlines() if line.strip()]


def save_entry(kind, name, commands, *, profile=None, directory=None, key=None):
    name = name.strip()
    if not name or any(ord(char) < 32 for char in name):
        raise ValueError("Enter a launcher name on one line.")
    if kind not in ("game", "workspace"):
        raise ValueError("Unknown launcher type.")
    argv = command_lines(commands)
    if any(not line or not line[0] for line in argv):
        raise ValueError("Each command needs an executable.")
    if kind == "game" and (profile not in PROFILES or len(argv) > 1):
        raise ValueError("Choose a profile and enter at most one native game command.")
    if kind == "workspace":
        if not argv:
            raise ValueError("Add at least one project tool.")
        directory = str(existing_directory(directory))
    key = key or uuid.uuid4().hex
    file = entry_path(key)
    entry = dict(kind=kind, name=name, commands=argv, profile=profile, directory=directory)
    write_text(file, json.dumps(entry, ensure_ascii=False) + "\n")
    # Steam starts the original executable through its launch options, not a second Steam client.
    desktop = shortcut_path(key)
    if argv:
        escaped_name = name.replace("\\", "\\\\")
        icon = "applications-games" if kind == "game" else "folder-development"
        write_text(desktop, f"[Desktop Entry]\nType=Application\nName={escaped_name}\n"
                   f"Exec=/usr/bin/python3 {CLI} launch {key}\nIcon={icon}\nTerminal=false\n"
                   "Categories=Utility;\n")
    else:
        desktop.unlink(missing_ok=True)
    return key


def remove_entry(key):
    file = entry_path(key)
    shortcut_path(key).unlink(missing_ok=True)
    file.unlink()


def existing_directory(value):
    if not value:
        raise ValueError("Choose a folder.")
    folder = Path(value).expanduser().resolve(strict=True)
    if not folder.is_dir():
        raise ValueError(f"Not a folder: {folder}")
    return folder


def steam_options(key):
    entry_path(key)
    return f"/usr/bin/python3 {CLI} launch {key} -- %command%"


def launch(key, override=()):
    entry = load_entry(key)
    if entry["kind"] == "game":
        command = list(override) if override else next(iter(entry["commands"]), [])
        if not command:
            raise ValueError("Start this game from Steam with its saved launch options.")
        if entry["profile"] not in PROFILES:
            raise ValueError("Invalid game profile.")
        # The existing runner owns process-local policy and any lifetime-bound power profile.
        os.execv(RUNNER, [RUNNER, entry["profile"], "--", *command])
    elif entry["kind"] == "workspace" and not override:
        directory = existing_directory(entry["directory"])
        commands = entry["commands"]
        # Check the complete workspace before starting its first tool.
        for argv in commands:
            executable = argv[0]
            if "/" in executable:
                candidate = directory / executable
                found = candidate.is_file() and os.access(candidate, os.X_OK)
            else:
                found = shutil.which(executable)
            if not found:
                raise ValueError(f"Program not found: {executable}")
        for count, argv in enumerate(commands):
            try:
                process = subprocess.Popen(argv, cwd=directory, start_new_session=True,
                                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as exc:
                raise OSError(f"Started {count} project tools. Could not launch {argv[0]}: {exc}") from exc
            threading.Thread(target=process.wait, daemon=True).start()
    else:
        raise ValueError("Invalid workspace launch.")


def backup_paths(source, destination):
    source = existing_directory(source)
    if not source.is_relative_to(Path.home().resolve()):
        raise ValueError("Select your home folder or a folder inside it.")
    destination = existing_directory(destination)
    store = destination / "Kernova Backups"
    if store.is_symlink() or store.is_relative_to(source) or source.is_relative_to(store):
        raise ValueError("Choose a backup destination outside the folder being backed up.")
    return source, store


def backup_settings():
    file = config_dir() / "backup.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


DESTINATION_MARKER = ".destination-id"
DESTINATION_CHANGED = "The backup destination is unavailable or has changed. Reconnect the original drive or browse to choose a destination."
CONFIRM_DESTINATION = "Browse to select your existing backup destination before running backups again."


@contextmanager
def opened_directory(path):
    if sys.platform == "linux":
        # Anchor every write to the directory that was opened, even if its mount is detached.
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            yield Path("/proc/self/fd") / str(descriptor)
        finally:
            os.close(descriptor)
    else:
        if path.is_symlink() or not path.is_dir():
            raise NotADirectoryError(path)
        yield path


@contextmanager
def backup_archive(store, *, create=False):
    with ExitStack() as opened:
        try:
            destination = opened.enter_context(opened_directory(store.parent))
            archive = destination / store.name
            if create:
                archive.mkdir(mode=0o700, exist_ok=True)
            archive = opened.enter_context(opened_directory(archive))
        except (FileNotFoundError, NotADirectoryError) as error:
            raise ValueError(DESTINATION_CHANGED) from error
        yield archive


def destination_id(archive, *, register=False):
    marker = archive / DESTINATION_MARKER
    if marker.is_symlink():
        raise ValueError(DESTINATION_CHANGED)
    if register:
        try:
            with marker.open("x", encoding="ascii") as stream:
                stream.write(uuid.uuid4().hex + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError:
            pass
    if not marker.is_file():
        raise ValueError(DESTINATION_CHANGED)
    try:
        value = marker.read_text(encoding="ascii").strip()
    except (FileNotFoundError, UnicodeError) as error:
        raise ValueError(DESTINATION_CHANGED) from error
    if not re.fullmatch(r"[0-9a-f]{32}", value):
        raise ValueError(DESTINATION_CHANGED)
    return value


def save_backup_paths(source, destination, *, confirm_destination=False):
    source, store = backup_paths(source, destination)
    previous = backup_settings()
    saved_destination = str(store.parent)
    selected_path = os.path.abspath(Path(destination).expanduser())
    same_destination = previous.get("destination") in (saved_destination, selected_path)
    register = confirm_destination or not same_destination
    expected = previous.get("destination_id")
    if not register and not expected:
        raise ValueError(CONFIRM_DESTINATION)
    with backup_archive(store, create=register) as archive:
        identity = destination_id(archive, register=register)
        if not register and identity != expected:
            raise ValueError(DESTINATION_CHANGED)
    settings = {"source": str(source), "destination": saved_destination, "destination_id": identity}
    write_text(config_dir() / "backup.json", json.dumps(settings) + "\n")


@contextmanager
def configured_backup():
    settings = backup_settings()
    source, store = backup_paths(settings.get("source"), settings.get("destination"))
    expected = settings.get("destination_id")
    if not expected:
        raise ValueError(CONFIRM_DESTINATION)
    with backup_archive(store) as archive:
        if destination_id(archive) != expected:
            raise ValueError(DESTINATION_CHANGED)
        yield source, archive


def copy_files(source, target):
    def ignore(folder, names):
        skipped = []
        for name in names:
            item = Path(folder) / name
            mode = item.lstat().st_mode
            if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)) or (
                Path(folder) == Path.home() and name == ".cache"
            ):
                skipped.append(name)
        return skipped
    # Preserve executable bits and timestamps. Never traverse symlinked folders or devices.
    shutil.copytree(source, target, symlinks=True, ignore=ignore)


SNAPSHOT = re.compile(r"\d{4}-\d\d-\d\dT\d\d-\d\d-\d\dZ-[0-9a-f]{8}")


def backup():
    with configured_backup() as (source, store), tempfile.TemporaryDirectory(prefix=".working-", dir=store) as staging:
        key = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ-") + uuid.uuid4().hex[:8]
        snapshot = Path(staging) / key
        snapshot.mkdir(mode=0o700)
        copy_files(source, snapshot / "files")
        (snapshot / "source.txt").write_text(str(source), encoding="utf-8")
        snapshot.rename(store / key)
    return key


def snapshots(destination):
    store = existing_directory(destination) / "Kernova Backups"
    if not store.is_dir() or store.is_symlink():
        return []
    return sorted((p.name for p in store.iterdir() if SNAPSHOT.fullmatch(p.name)
                   and not p.is_symlink() and (p / "files").is_dir()), reverse=True)


def restore(destination, key, parent):
    store = existing_directory(destination) / "Kernova Backups"
    parent = existing_directory(parent)
    if key not in snapshots(destination) or parent.is_relative_to(store):
        raise ValueError("Choose an available backup and a restore location outside its archive.")
    data = store / key / "files"
    if data.is_symlink():
        raise ValueError("Invalid snapshot folder.")
    restored = Path(tempfile.mkdtemp(prefix=f"Kernova Restore {key[:19]} ", dir=parent))
    try:
        copy_files(data, restored / "files")
    except BaseException:
        shutil.rmtree(restored)
        raise
    return restored / "files"


def schedule(enable):
    if enable:
        with configured_backup():
            pass
    subprocess.run(["systemctl", "--user", "enable" if enable else "disable", "--now", TIMER],
                   check=True, capture_output=True, text=True, timeout=15)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    launch_parser = commands.add_parser("launch")
    launch_parser.add_argument("key")
    launch_parser.add_argument("command", nargs=argparse.REMAINDER)
    commands.add_parser("backup")
    restore_parser = commands.add_parser("restore")
    for arg in ("destination", "snapshot", "parent"):
        restore_parser.add_argument(arg)
    args = parser.parse_args()
    from pro_license import is_active
    if not is_active():
        parser.exit(1, "Activate Kernova Pro in Welcome to use these tools.\n")
    try:
        if args.action == "launch":
            override = args.command[1:] if args.command[:1] == ["--"] else args.command
            launch(args.key, override)
        elif args.action == "backup":
            print(backup())
        else:
            print(restore(args.destination, args.snapshot, args.parent))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
