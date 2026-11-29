"""Keep a Plasma notification inhibition alive only for the Gaming session."""
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

NAME = "org.kernova.ModeNotifications"


class Gaming(dbus.service.Object):
    cookie = None

    @dbus.service.method(NAME, in_signature="b")
    def SetGaming(self, active):
        if active and self.cookie is None:
            server = bus.get_object("org.freedesktop.Notifications", "/org/freedesktop/Notifications")
            self.server = dbus.Interface(server, "org.freedesktop.Notifications")
            self.cookie = self.server.Inhibit("", "KERNOVA Gaming mode", dbus.Dictionary({}, signature="sv"))
        elif not active:
            if self.cookie is not None:
                self.server.UnInhibit(self.cookie)
                self.cookie = None
            GLib.idle_add(loop.quit)


if __name__ == "__main__":
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    name = dbus.service.BusName(NAME, bus)
    service = Gaming(name, "/Gaming")
    loop = GLib.MainLoop()
    loop.run()
