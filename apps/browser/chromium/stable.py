#!/usr/bin/env python3
"""Resolve the current official Stable Chromium version to its immutable Git tag."""

import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen

STABLE_METADATA = "https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions.json"
UPSTREAM = "https://github.com/chromium/chromium.git"
PIN = Path(__file__).with_name("upstream.json")


def stable():
    with urlopen(STABLE_METADATA, timeout=20) as response:
        version = json.load(response)["channels"]["Stable"]["version"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){3}", version):
        raise ValueError("Invalid upstream stable version")
    pinned = json.loads(PIN.read_text())
    if tuple(map(int, version.split("."))) < tuple(map(int, pinned["version"].split("."))):
        raise ValueError("Stable feed advertises a revision older than the supported baseline")
    tag = f"refs/tags/{version}"
    entries = subprocess.check_output(
        ["git", "ls-remote", UPSTREAM, tag, tag + "^{}"], text=True, timeout=30
    ).splitlines()
    revisions = {ref: commit for commit, ref in (line.split() for line in entries)}
    revision = revisions.get(tag + "^{}", revisions.get(tag, ""))
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError(f"Chromium tag {version} is not resolvable")
    if version == pinned["version"] and revision != pinned["revision"]:
        raise ValueError("The known Chromium tag resolves to a different revision")
    return {"version": version, "revision": revision}


if __name__ == "__main__":
    print(json.dumps(stable()))
