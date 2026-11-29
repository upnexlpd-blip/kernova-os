import base64
import io
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/welcome"))
import pro_license


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


class ProLicenseTests(unittest.TestCase):
    code = "KPRO-1234-5678-9ABC-DEF0-0123-4567"
    machine = "12" * 16

    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        key = self.key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.enterContext(patch.object(pro_license, "PUBLIC_KEY", encode(key)))
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {"XDG_STATE_HOME": str(self.directory)}))
        self.read = self.enterContext(patch.object(pro_license, "read_text"))
        self.read.side_effect = lambda path: self.machine if path.name == "machine-id" else "quiet root=/dev/vda1"
        self.server = self.enterContext(patch.object(pro_license, "build_opener")).return_value

    def token(self, **changes):
        data = {"product": "kernova-pro", "device": pro_license.device_id(), "v": 1, **changes}
        raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
        return encode(raw) + "." + encode(self.key.sign(raw))

    def test_activate_and_verify_offline_after_restart(self):
        token = self.token()
        self.server.open.return_value = io.BytesIO(json.dumps({"ok": True, "license": token}).encode())
        pro_license.activate(" " + self.code.lower() + " ")
        request = self.server.open.call_args.args[0]
        self.assertEqual(request.full_url, pro_license.ACTIVATION_URL)
        self.assertEqual(request.method, "POST")
        self.assertEqual(json.loads(request.data), {"device": pro_license.device_id(), "code": self.code})
        self.assertNotIn(self.machine, request.data.decode())
        self.assertNotIn(self.code, pro_license.state_path().read_text())
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(pro_license.state_path().stat().st_mode), 0o600)
        self.server.open.reset_mock()
        self.assertTrue(pro_license.is_active())
        self.server.open.assert_not_called()
        self.machine = "21" * 16
        self.assertFalse(pro_license.is_active())

    def test_invalid_local_state_and_unsigned_or_mismatched_responses_stay_locked(self):
        token = self.token()
        body, signature = token.split(".")
        tokens = (token[:-8], body + "." + encode(bytes(64)), self.token(v=True), self.token(v=2),
                  self.token(device="0" * 64), self.token(product="other"), "bad", "", None)
        for invalid in tokens:
            with self.subTest(invalid=invalid), self.assertRaisesRegex(pro_license.LicenseError, "pro_invalid_license"):
                self.server.open.return_value = io.BytesIO(json.dumps({"ok": True, "license": invalid}).encode())
                pro_license.activate(self.code)
            self.assertFalse(pro_license.state_path().exists())
        path = pro_license.state_path()
        path.parent.mkdir(parents=True)
        path.write_bytes(b"corrupt\xff")
        self.assertFalse(pro_license.is_active())
        self.server.open.return_value = io.BytesIO(b"{}")
        with self.assertRaisesRegex(pro_license.LicenseError, "pro_invalid_license"):
            pro_license.activate(self.code)
        self.assertEqual(path.read_bytes(), b"corrupt\xff")

    def test_live_unknown_machine_and_invalid_code_make_no_request(self):
        for command, machine, reason in (
            ("boot=live components", self.machine, "pro_install_first"),
            ("", self.machine, "pro_install_first"),
            ("root=/dev/vda", "0" * 32, "pro_device_missing"),
            ("root=/dev/vda", "uninitialized", "pro_device_missing"),
            ("root=/dev/vda", self.machine, "pro_invalid_code"),
        ):
            self.read.side_effect = lambda path: machine if path.name == "machine-id" else command
            with self.subTest(reason=reason), self.assertRaisesRegex(pro_license.LicenseError, reason):
                pro_license.activate("unexpected")
        self.server.open.assert_not_called()

    def test_declined_and_retryable_responses_leave_prior_license_usable(self):
        path = pro_license.state_path()
        path.parent.mkdir(parents=True)
        path.write_text(self.token(), encoding="ascii")
        for error, reason in ((409, "pro_device_conflict"), (404, "pro_invalid_code"),
                              (429, "pro_rate_limit"), (503, "pro_network_error")):
            self.server.open.side_effect = HTTPError(pro_license.ACTIVATION_URL, error, "", {}, io.BytesIO())
            with self.subTest(status=error), self.assertRaisesRegex(pro_license.LicenseError, reason):
                pro_license.activate(self.code)
            self.assertTrue(pro_license.is_active())
        self.server.open.side_effect = URLError("offline")
        with self.assertRaisesRegex(pro_license.LicenseError, "pro_network_error"):
            pro_license.activate(self.code)
        self.assertTrue(pro_license.is_active())
