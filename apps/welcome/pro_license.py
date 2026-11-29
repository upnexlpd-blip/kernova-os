"""Verify a device-bound Kernova Pro license offline and redeem a purchased code."""

import base64
import binascii
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler, Request

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from system_info import boot_session, read_text


ACTIVATION_URL = "https://kernova-os.com/api/pro-activate.php"
PUBLIC_KEY = "TObsqpieQR3Z9r8dMjG_Q-Fvn6QMqQ4o5AWGKl9_5b4"
MAX_TOKEN = 4096
CODE_PATTERN = r"KPRO(?:-[0-9A-F]{4}){6}"


class LicenseError(Exception):
    """A translation key safe to display without logging credentials or server output."""


def device_id():
    if boot_session(read_text(Path("/proc/cmdline"))) != "installed":
        raise LicenseError("pro_install_first")
    machine_id = (read_text(Path("/etc/machine-id")) or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{32}", machine_id) or machine_id == "0" * 32:
        raise LicenseError("pro_device_missing")
    return hashlib.sha256(b"kernova-pro-device-v1\0" + bytes.fromhex(machine_id)).hexdigest()


def state_path():
    state_home = Path(os.environ.get("XDG_STATE_HOME", ""))
    if not state_home.is_absolute():
        state_home = Path.home() / ".local" / "state"
    return state_home / "kernova" / "pro" / "license"


def decode_part(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid base64url field")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def verify(token, device):
    try:
        if not isinstance(token, str) or len(token) > MAX_TOKEN:
            raise ValueError("Invalid license size")
        body, signature = token.split(".")
        payload = decode_part(body)
        key = Ed25519PublicKey.from_public_bytes(decode_part(PUBLIC_KEY))
        key.verify(decode_part(signature), payload)
        fields = json.loads(payload)
        if (not isinstance(fields, dict) or type(fields.get("v")) is not int or fields["v"] != 1
                or fields.get("product") != "kernova-pro" or fields.get("device") != device):
            raise ValueError("License does not match this installation")
    except (ValueError, binascii.Error, InvalidSignature, RecursionError) as exc:
        raise LicenseError("pro_invalid_license") from exc


def is_active():
    try:
        device = device_id()
        with state_path().open("r", encoding="ascii") as stream:
            verify(stream.read(MAX_TOKEN + 2).removesuffix("\n"), device)
        return True
    except (LicenseError, OSError, UnicodeError):
        return False


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def activate(code):
    device = device_id()
    code = code.strip().upper()
    if not re.fullmatch(CODE_PATTERN, code):
        raise LicenseError("pro_invalid_code")
    request = Request(
        ACTIVATION_URL, method="POST",
        data=json.dumps({"code": code, "device": device}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            body = response.read(8193)
        if len(body) > 8192:
            raise ValueError("Invalid activation response")
        result = json.loads(body)
        if not isinstance(result, dict) or result.get("ok") is not True:
            raise ValueError("Activation was not confirmed")
        token = result.get("license")
    except HTTPError as exc:
        exc.close()
        if exc.code in (400, 401, 403, 404, 422):
            raise LicenseError("pro_invalid_code") from exc
        if exc.code == 409:
            raise LicenseError("pro_device_conflict") from exc
        if exc.code == 429:
            raise LicenseError("pro_rate_limit") from exc
        raise LicenseError("pro_network_error") from exc
    except (OSError, URLError, HTTPException) as exc:
        raise LicenseError("pro_network_error") from exc
    except (ValueError, RecursionError) as exc:
        raise LicenseError("pro_invalid_license") from exc

    verify(token, device)
    path = state_path()
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # mkstemp creates a private file and replace keeps retries atomic.
        fd, filename = tempfile.mkstemp(dir=path.parent, prefix=".license-")
        try:
            with os.fdopen(fd, "w", encoding="ascii") as temporary:
                temporary.write(token + "\n")
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(filename, path)
        finally:
            Path(filename).unlink(missing_ok=True)
    except OSError as exc:
        raise LicenseError("pro_save_failed") from exc
