"""Read and arrange ordinary KWin windows on both Plasma session types."""
import json
import os
import tempfile
from pathlib import Path

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

API = "org.kernova.Modes.Windows"


class Windows(dbus.service.Object):
    def __init__(self):
        DBusGMainLoop(set_as_default=True)
        self.bus = dbus.SessionBus()
        super().__init__(self.bus, "/Modes")
        self.available = True

    @dbus.service.method(API, out_signature="s")
    def Request(self):
        return json.dumps(self.actions)

    @dbus.service.method(API, in_signature="s", sender_keyword="sender")
    def Result(self, raw, sender=None):
        if sender != self.kwin_owner:
            return
        self.result = json.loads(raw)
        self.loop.quit()

    def query(self, actions=None):
        if not self.available:
            return []
        self.actions = actions or {}
        self.result = None
        self.loop = GLib.MainLoop()
        name = f"kernova-modes-{os.getpid()}"
        bridge = None
        timer = None
        try:
            self.kwin_owner = self.bus.get_name_owner("org.kde.KWin")
            bridge = dbus.Interface(self.bus.get_object("org.kde.KWin", "/Scripting", introspect=False), "org.kde.kwin.Scripting")
            with tempfile.NamedTemporaryFile(mode="w", suffix=".js", dir=GLib.get_user_runtime_dir()) as script:
                script.write("const destination = " + json.dumps(str(self.bus.get_unique_name())) + ";\n")
                script.write(Path(__file__).with_name("kwin.js").read_text())
                script.flush()
                ident = bridge.loadScript(script.name, name, signature="ss")
                if ident < 0:
                    raise RuntimeError("KWin could not load the Modes window script.")
                obj = self.bus.get_object("org.kde.KWin", f"/Scripting/Script{ident}")
                dbus.Interface(obj, "org.kde.kwin.Script").run()
                timer = GLib.timeout_add(2500, self.loop.quit)
                self.loop.run()
        except (dbus.DBusException, RuntimeError, OSError):
            self.available = False
        finally:
            if timer and self.result is not None:
                GLib.source_remove(timer)
            if bridge:
                try:
                    bridge.unloadScript(name)
                except dbus.DBusException:
                    pass
        if self.result is None:
            self.available = False
            return []
        if isinstance(self.result, dict):
            raise RuntimeError(self.result["error"])
        return self.result
