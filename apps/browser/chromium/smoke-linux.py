#!/usr/bin/env python3
"""Smoke-test an installed KERNOVA Chromium build in an isolated Linux desktop."""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen

import pyatspi
from websocket import create_connection

CHAT_REQUESTS = []
PAGE = b'''<!doctype html><title>KERNOVA source fixture</title>
<main><p>Kernova fixture readable page text.</p>
<form><input value="PRIVATE FORM TEXT"><textarea>PRIVATE TEXTAREA</textarea></form>
<a href="/other" target="_blank">Open a second page</a></main>'''


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.server.server_port == 11434:
            if self.path != "/api/tags":
                self.send_error(404)
                return
            self.respond(b'{"models":[{"name":"qa-local:test"},{"name":"qa-cloud:latest"}]}',
                         "application/json")
        else:
            self.respond(PAGE if self.path == "/" else b"<title>Other page</title>",
                         "text/html; charset=utf-8")

    def do_POST(self):
        if self.server.server_port != 11434 or self.path != "/api/chat":
            self.send_error(404)
            return
        body = self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 500000))
        CHAT_REQUESTS.append(json.loads(body))
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        try:
            self.wfile.write(b'{"message":{"content":"First part. "},"done":false}\n')
            self.wfile.flush()
            time.sleep(1.5)
            self.wfile.write(b'{"message":{"content":"Last part."},"done":true}\n')
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def respond(self, body, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def start_fixture(port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Fixture)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def until(predicate, description, seconds=25):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if result := predicate():
                return result
        except (OSError, ValueError):
            pass
        time.sleep(0.15)
    raise RuntimeError(f"Timed out: {description}")


class DevTools:
    def __init__(self, url):
        self.socket = create_connection(url, timeout=8, suppress_origin=True)
        self.request_id = 0

    def call(self, name, params=None, session=None):
        self.request_id += 1
        packet = {"id": self.request_id, "method": name, "params": params or {}}
        if session:
            packet["sessionId"] = session
        self.socket.send(json.dumps(packet))
        while True:
            answer = json.loads(self.socket.recv())
            if answer.get("id") == self.request_id:
                if "error" in answer:
                    raise RuntimeError(answer["error"])
                return answer["result"]

    def find(self, prefix, excluded=()):
        return next((target for target in self.call("Target.getTargets")["targetInfos"]
                     if target["url"].startswith(prefix) and target["targetId"] not in excluded),
                    None)

    def attach(self, target):
        return self.call("Target.attachToTarget",
                         {"targetId": target["targetId"], "flatten": True})["sessionId"]

    def run(self, session, expression):
        result = self.call("Runtime.evaluate",
                           {"expression": expression, "returnByValue": True,
                            "awaitPromise": True, "userGesture": True}, session)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return result["result"].get("value")

    def click(self, session, selector):
        self.run(session, f"document.querySelector({json.dumps(selector)}).click()")

    def expect_js(self, session, expression, description):
        return until(lambda: self.run(session, expression), description)


def click_ask_button():
    pending = [pyatspi.Registry.getDesktop(0)]
    while pending:
        node = pending.pop()
        if not node:
            continue
        try:
            if node.name in ("Ask AI", "✦ Ask AI"):
                actions = node.queryAction()
                for index in range(actions.nActions):
                    if actions.getName(index).lower() in ("click", "press"):
                        return actions.doAction(index)
            pending.extend(child for child in node if child)
        except (NotImplementedError, RuntimeError):
            continue
    return False


def read_devtools_port(profile):
    return int((profile / "DevToolsActivePort").read_text().splitlines()[0])


def smoke(browser, profile, site):
    port = until(lambda: read_devtools_port(profile), "debugger in the isolated browser test profile")
    with urlopen(f"http://127.0.0.1:{port}/json/version", timeout=6) as response:
        info = json.load(response)
    browser_api = DevTools(info["webSocketDebuggerUrl"])
    print("Native executable:", browser.args[0], info["Browser"], flush=True)
    home = until(lambda: browser_api.find("chrome://kernova-new-tab/") or
                 browser_api.find("chrome://newtab/"), "custom Chromium New Tab")
    home_session = browser_api.attach(home)
    browser_api.expect_js(home_session, "!!document.querySelector('#choose-wallpaper')",
                          "wallpaper control")
    browser_api.click(home_session, "#choose-wallpaper")
    browser_api.click(home_session, '[data-wallpaper="nature"] button, button[data-wallpaper="nature"]')
    browser_api.expect_js(home_session, """
        (async () => {
          const photo = document.querySelector('.wallpaper-photo');
          const image = new Image();
          image.src = getComputedStyle(photo).backgroundImage.slice(5,-2);
          await image.decode();
          return image.naturalWidth >= 1920;
        })().catch(() => false)""", "bundled photograph decoded")
    browser_api.click(home_session, "#wallpaper-motion")
    browser_api.expect_js(home_session, """
        getComputedStyle(document.querySelector('.wallpaper-photo')).animationPlayState === 'paused'
    """, "wallpaper motion paused")
    assert not CHAT_REQUESTS
    print("PASS native New Tab, photograph decoding and motion pause", flush=True)

    browser_api.call("Page.navigate", {"url": site}, home_session)
    browser_api.expect_js(home_session, "!!document.querySelector('main > p')", "native website tab")
    until(click_ask_button, "the native Ask AI toolbar control")
    panel = until(lambda: browser_api.find("chrome://kernova-panel.top-chrome/"), "native side panel")
    panel_session = browser_api.attach(panel)
    browser_api.expect_js(panel_session,
                          "document.querySelector('#model-select')?.value === 'qa-local:test'",
                          "loopback model discovery")
    assert browser_api.run(panel_session,
                           "Array.from(document.querySelector('#model-select').options, x => x.value)") == [
                               "qa-local:test"]
    assert not CHAT_REQUESTS
    permissions = browser_api.run(home_session, """
        Promise.all(['geolocation', 'notifications', 'camera', 'microphone'].map(async (name) =>
          (await navigator.permissions.query({name})).state))
    """)
    assert permissions == ["denied"] * 4, permissions

    browser_api.click(panel_session, "#capture-page")
    browser_api.expect_js(panel_session, "!document.querySelector('#page-context').hidden",
                          "explicit page attachment")
    assert not CHAT_REQUESTS
    browser_api.run(panel_session, """
        const composer = document.querySelector('#ask-input');
        composer.value = 'Summarize the fixture.';
        composer.dispatchEvent(new Event('input'));
        document.querySelector('#ask-form').requestSubmit();
    """)
    browser_api.expect_js(panel_session,
                          "document.querySelector('.message.assistant .message-body')?.textContent === 'First part. '",
                          "first streamed delta")
    browser_api.call("Page.navigate", {"url": site + "other"}, home_session)
    browser_api.expect_js(panel_session, "document.querySelector('#page-context').hidden",
                          "attachment cleared by browsing")
    browser_api.expect_js(panel_session,
                          "document.querySelector('.message.assistant .message-body')?.textContent === 'First part. Last part.'",
                          "stream completion while browsing")
    assert len(CHAT_REQUESTS) == 1
    request = CHAT_REQUESTS[0]
    assert request["stream"] is True and request["model"] == "qa-local:test"
    assert "Kernova fixture readable page text." in str(request)
    assert "PRIVATE FORM TEXT" not in str(request) and "PRIVATE TEXTAREA" not in str(request)
    assert browser_api.run(panel_session, "document.querySelector('.message-source')?.title") == site
    browser_api.click(panel_session, ".message-source")
    opened = until(lambda: browser_api.find(site, excluded=(home["targetId"],)),
                   "source opened in a Chromium tab")
    assert opened["type"] == "page"
    print("PASS native sidebar, fixed loopback streaming fixture, capture and internal answer source", flush=True)

    sandbox = browser_api.call("Target.createTarget", {"url": "chrome://sandbox/"})
    sid = browser_api.attach(sandbox)
    browser_api.expect_js(sid, r"/Seccomp-BPF sandbox\s+Yes/i.test(document.body?.innerText || '')",
                          "Chromium Seccomp-BPF sandbox enabled")
    print("PASS Chromium process sandbox", flush=True)


def main():
    if os.getuid() == 0:
        raise RuntimeError("Run the Chromium smoke test as an unprivileged desktop user")
    ollama = start_fixture(11434)
    site = start_fixture(0)
    try:
        with tempfile.TemporaryDirectory(prefix="kernova-native-profile-") as temp:
            profile = Path(temp)
            log = profile / "browser.log"
            with log.open("w+b") as output:
                browser = subprocess.Popen(
                    ["kernova-chromium", f"--user-data-dir={profile}", "--no-first-run",
                     "--no-default-browser-check", "--disable-background-networking",
                     "--remote-debugging-port=0", "--force-renderer-accessibility", "chrome://newtab/"],
                    stdout=output, stderr=output)
                try:
                    smoke(browser, profile, f"http://127.0.0.1:{site.server_port}/")
                except BaseException:
                    output.flush()
                    output.seek(0)
                    print(output.read().decode("utf-8", errors="replace")[-8000:])
                    raise
                finally:
                    browser.terminate()
                    try:
                        browser.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        browser.kill()
                        browser.wait()
    finally:
        ollama.shutdown()
        site.shutdown()


if __name__ == "__main__":
    main()
