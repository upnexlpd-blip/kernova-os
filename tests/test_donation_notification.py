import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch


NOTIFICATION = Path(__file__).resolve().parents[1] / "apps/integration/kernova-donation-notification"
SERVICE = "org.freedesktop.Notifications"
OWNER = ":1.42"


class DBusError(Exception):
    pass


class DonationNotificationTests(unittest.TestCase):
    def setUp(self):
        self.module = runpy.run_path(str(NOTIFICATION))
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.shown = directory / "donation-notification-shown"

        self.dbus = MagicMock(DBusException=DBusError)
        self.bus = self.dbus.SessionBus.return_value
        self.bus.name_has_owner.return_value = True
        self.bus.get_name_owner.return_value = OWNER
        self.signals = {}

        def listen(callback, *, signal_name, **match):
            self.assertEqual(match["bus_name"], OWNER)
            self.signals[signal_name] = callback
            return MagicMock()

        self.bus.add_signal_receiver.side_effect = listen
        self.server = MagicMock()
        self.server.GetCapabilities.return_value = ["actions"]
        self.server.Notify.return_value = 31
        self.properties = MagicMock()
        self.properties.Get.return_value = False
        self.dbus.Interface.side_effect = [self.server, self.properties]

        self.glib = MagicMock(SOURCE_REMOVE=False)
        self.loop = self.glib.MainLoop.return_value
        self.watchdog = self.glib.timeout_source_new_seconds.return_value
        self.enterContext(patch.dict(sys.modules, {
            "dbus": self.dbus,
            "dbus.mainloop": MagicMock(),
            "dbus.mainloop.glib": MagicMock(),
            "gi": MagicMock(),
            "gi.repository": MagicMock(GLib=self.glib),
        }))

    def test_uses_the_supported_plasma_translation_before_regional_formats(self):
        cases = (
            ({"LANGUAGE": "mk:en_US", "LANG": "en_US.UTF-8"}, "Донирај"),
            ({"LANGUAGE": "de:mk-MK", "LC_ALL": "en_US.UTF-8"}, "Донирај"),
            ({"LANGUAGE": "en_US:mk", "LANG": "mk_MK.UTF-8"}, "Donate"),
            ({"LANGUAGE": "de", "LC_MESSAGES": "mk_MK.UTF-8"}, "Донирај"),
            ({"LC_ALL": "en_US.UTF-8", "LC_MESSAGES": "mk_MK.UTF-8"}, "Donate"),
        )
        for environment, button in cases:
            with self.subTest(environment=environment), patch.dict(os.environ, environment, clear=True):
                self.assertEqual(self.module["notification_text"]()[2], button)

    def test_inhibited_login_defers_without_sending_or_consuming_the_notification(self):
        self.properties.Get.return_value = True

        self.assertFalse(self.module["show_notification"](self.shown))

        self.properties.Get.assert_called_once_with(SERVICE, "Inhibited", timeout=5)
        self.server.Notify.assert_not_called()
        self.loop.run.assert_not_called()
        self.assertFalse(self.shown.exists())

    def test_inhibition_starting_during_delivery_withdraws_the_notification(self):
        self.properties.Get.side_effect = [False, True]

        self.assertFalse(self.module["show_notification"](self.shown))

        self.server.Notify.assert_called_once()
        self.server.CloseNotification.assert_called_once_with(31, timeout=5)
        self.loop.run.assert_not_called()
        self.assertFalse(self.shown.exists())

    def test_server_without_inhibition_information_leaves_the_reminder_pending(self):
        self.properties.Get.side_effect = DBusError()

        self.assertFalse(self.module["show_notification"](self.shown))

        self.server.Notify.assert_not_called()
        self.assertFalse(self.shown.exists())

    def test_donate_requires_the_matching_notification_and_action(self):
        def choose_action():
            self.signals["ActionInvoked"](32, "donate")
            self.signals["NotificationClosed"](32, 2)
            self.signals["ActionInvoked"](31, "dismiss")
            self.loop.quit.assert_not_called()
            self.signals["ActionInvoked"](31, "donate")

        self.loop.run.side_effect = choose_action

        self.assertTrue(self.module["show_notification"](self.shown))

        self.assertTrue(self.shown.exists())
        self.loop.quit.assert_called_once_with()
        self.server.CloseNotification.assert_called_once_with(31, timeout=5)
        self.watchdog.destroy.assert_called_once_with()

    def test_server_closure_releases_the_watchdog_without_donating(self):
        self.loop.run.side_effect = lambda: self.signals["NotificationClosed"](31, 2)

        self.assertFalse(self.module["show_notification"](self.shown))

        self.assertTrue(self.shown.exists())
        self.loop.quit.assert_called_once_with()
        self.server.CloseNotification.assert_not_called()
        self.watchdog.destroy.assert_called_once_with()

    def test_watchdog_withdraws_a_still_open_notification(self):
        def run_until_watchdog():
            callback = self.watchdog.set_callback.call_args.args[0]
            self.assertFalse(callback())

        self.loop.run.side_effect = run_until_watchdog

        self.assertFalse(self.module["show_notification"](self.shown))

        self.glib.timeout_source_new_seconds.assert_called_once_with(120)
        self.loop.quit.assert_called_once_with()
        self.server.CloseNotification.assert_called_once_with(31, timeout=5)
        self.watchdog.destroy.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
