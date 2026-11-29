"""Per-user modes, preset definitions and project-aware window matching."""
import configparser
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def preset(name, coding, videos):
    folder = coding.get("folder", "") if name == "Coding" else videos if name == "Studio" else ""
    if name == "Coding":
        apps = [(coding["editor"], "editor", "left"), ("org.kde.konsole", "terminal", "right")]
    elif name == "Gaming":
        apps = [("steam", "app", None)]
    else:
        apps = [("com.obsproject.Studio", "app", None), ("org.kde.dolphin", "folder", None)]
    theme = {"Coding": "carbon", "Gaming": "ember", "Studio": "aurora"}[name]
    return {"name": name, "folder": folder, "theme": {"global": "org.kernova." + theme,
            "colors": "Kernova" + theme.title()}, "apps": [
        {"app": app, "role": role, "place": {"side": side} if side else None} for app, role, side in apps]}


def recordings_folder(config, default):
    """Respect OBS's active local recording profile, including custom FFmpeg output."""
    root = config / "obs-studio"
    try:
        options = configparser.ConfigParser(interpolation=None, strict=False)
        options.read([root / "global.ini", root / "user.ini"], encoding="utf-8-sig")
        profile = options.get("Basic", "ProfileDir", fallback="")
        if profile and Path(profile).name == profile:
            options = configparser.ConfigParser(interpolation=None, strict=False)
            options.read(root / "basic/profiles" / profile / "basic.ini", encoding="utf-8-sig")
            advanced = options.get("Output", "Mode", fallback="Simple").lower() == "advanced"
            ffmpeg = options.get("AdvOut", "RecType", fallback="").lower() == "ffmpeg"
            folder = options.get("AdvOut" if advanced else "SimpleOutput",
                                 ("FFFilePath" if ffmpeg else "RecFilePath") if advanced else "FilePath", fallback="")
            if Path(folder).is_absolute():
                return folder
    except (configparser.Error, OSError, UnicodeError):
        pass
    return default


class Store:
    def __init__(self, directory):
        self.directory = directory
        self.path = directory / "modes.json"
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {
            "version": 1, "custom": {}, "coding": {}, "alternatives": {}}
        if self.data["version"] != 1:
            raise ValueError("This Modes file requires a newer version of KERNOVA Modes.")

    def save(self):
        with NamedTemporaryFile(mode="w", dir=self.directory, delete=False) as tmp:
            json.dump(self.data, tmp, indent=2, ensure_ascii=False)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, self.path)


def project_of(pid):
    """Only trust an exact directory argument or the working directory of a live shell."""
    proc = Path("/proc") / str(pid)
    try:
        args = (proc / "cmdline").read_bytes().split(b"\0")[1:]
        dirs = {os.path.realpath(s) for arg in args if (s := os.fsdecode(arg)).startswith("/") and os.path.isdir(s)}
        shell_dirs = set()
        for child in (proc / "task" / str(pid) / "children").read_text().split():
            try:
                shell = Path("/proc") / child
                if (shell / "comm").read_text().strip().lstrip("-") in ("bash", "sh", "zsh", "fish", "dash", "ksh", "tcsh"):
                    shell_dirs.add(os.readlink(shell / "cwd"))
            except OSError:
                continue
        return shell_dirs or dirs
    except OSError:
        return set()


def matching(windows, app, role, folder, known_id=None, project_lookup=project_of):
    candidates = [w for w in windows if w["app"] == app]
    scoped = folder and role in ("editor", "terminal", "folder")
    for w in candidates:
        if w["id"] == known_id:
            if scoped and role == "terminal":
                live = project_lookup(w["pid"])
                if live and folder not in live:
                    continue
            return w
    for w in candidates:
        if not scoped or folder in project_lookup(w["pid"]):
            return w
    return None
