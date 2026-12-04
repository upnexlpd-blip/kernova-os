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
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen

import pyatspi
from websocket import create_connection

CHAT_REQUESTS = []
SLOW_NAV_STARTED = threading.Event()
SLOW_NAV_RESUME = threading.Event()
PAGE = b'''<!doctype html><title>KERNOVA source fixture</title>
<main><p>Kernova fixture readable page text.</p>
<form><input value="PRIVATE FORM TEXT"><textarea>PRIVATE TEXTAREA</textarea></form>
<a id="link" href="/other" target="_blank">Open a second page</a>
<button id="banner" onclick="window.open('/banner', 'kernova_banner', 'popup,width=480,height=320')">Banner</button>
<form method="post" action="/submitted" target="_blank" rel="opener">
<input type="hidden" name="banner" value="test"><button id="submit">Submit</button></form></main>'''


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.server.server_port == 11434:
            if self.path != "/api/tags":
                self.send_error(404)
                return
            self.respond(b'{"models":[{"name":"qa-local:test"},{"name":"qa-cloud:latest"}]}',
                         "application/json")
        elif self.path == "/slow":
            SLOW_NAV_STARTED.set()
            SLOW_NAV_RESUME.wait(timeout=30)
            self.respond(b"<title>Slow page</title><main><p>Third fixture page.</p></main>",
                         "text/html; charset=utf-8")
        else:
            self.respond(PAGE if self.path == "/" else
                         b"<title>Other page</title><main><p>Second fixture page.</p></main>",
                         "text/html; charset=utf-8")

    def do_POST(self):
        if self.server.server_port != 11434 and self.path == "/submitted":
            body = self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 256))
            if body == b"banner=test":
                self.respond(b"<title>POST received</title>", "text/html; charset=utf-8")
            else:
                self.send_error(400)
            return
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


class InactivePage(RuntimeError):
    """Chromium is replacing the active renderer during navigation."""


def until(predicate, description, seconds=25):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if result := predicate():
                return result
        except (OSError, ValueError, InactivePage):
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
                    if answer["error"]["message"] == "Not attached to an active page":
                        raise InactivePage(answer["error"]["message"])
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


def expect_search(api, session, query):
    def matches():
        history = api.call("Page.getNavigationHistory", session=session)
        if history["currentIndex"] < 0:
            return False
        result = urlsplit(history["entries"][history["currentIndex"]]["url"])
        return (result.scheme == "https" and result.hostname in
                ("www.google.com", "google.com", "duckduckgo.com", "www.duckduckgo.com")
                and query in parse_qs(result.query).get("q", []))

    until(matches, f"search engine navigation for {query}")
    assert not CHAT_REQUESTS


def submit_home_search(api, session, query):
    api.expect_js(session, "document.readyState === 'complete' && typeof navigate === 'function'",
                  "New Tab search handlers ready")
    api.run(session, f"""
        document.querySelector('#home-search').value = {json.dumps(query)};
        document.querySelector('#home-search-form').requestSubmit();
    """)


def check_tab_open(api, opener, session, site, selector, path, *, button="left",
                   modifiers=0, background=False, expect_opener=False):
    position = api.expect_js(session, f"""(() => {{
        const element = document.querySelector({json.dumps(selector)});
        const rect = element?.getBoundingClientRect();
        if (!rect?.width || !rect.height) return false;
        const x = rect.x + rect.width / 2, y = rect.y + rect.height / 2;
        return document.elementFromPoint(x,y) === element && {{x,y}};
    }})()""", f"{selector} is ready for a click")
    api.call("Input.dispatchMouseEvent", dict(position, type="mouseMoved", modifiers=modifiers), session)
    for kind, buttons in (("mousePressed", 4 if button == "middle" else 1), ("mouseReleased", 0)):
        api.call("Input.dispatchMouseEvent", dict(position, type=kind, button=button,
                 buttons=buttons, modifiers=modifiers, clickCount=1), session)
    target = until(lambda: api.find(site + path), f"{selector} opened {path}")
    child = api.attach(target)
    child_id = {"targetId": target["targetId"]}
    opener_id = {"targetId": opener["targetId"]}
    assert api.call("Browser.getWindowForTarget", child_id)["windowId"] == (
        api.call("Browser.getWindowForTarget", opener_id)["windowId"]), f"{path} opened a new window"
    api.expect_js(child, f"document.hidden === {json.dumps(background)}", f"{path} tab visibility")
    api.expect_js(session, f"document.hidden === {json.dumps(not background)}", "opener tab visibility")
    assert api.run(child, "document.referrer") == site
    if expect_opener:
        assert api.run(child, "window.opener?.location.href") == site
    if path == "submitted":
        api.expect_js(child, "document.title === 'POST received'", "original POST body")
    api.call("Target.closeTarget", child_id)
    until(lambda: not api.find(site + path), "child tab closed")
    api.expect_js(session, "!document.hidden", "focus returned to the original tab")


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

    submit_home_search(browser_api, home_session, "kernova new tab test")
    expect_search(browser_api, home_session, "kernova new tab test")
    for query in ("site:example.com", "define:kernel"):
        browser_api.call("Page.navigate", {"url": "chrome://kernova-new-tab/"}, home_session)
        browser_api.expect_js(home_session, "!!document.querySelector('#home-search')", "New Tab search")
        submit_home_search(browser_api, home_session, query)
        expect_search(browser_api, home_session, query)

    browser_api.call("Page.navigate", {"url": "chrome://kernova-new-tab/"}, home_session)
    browser_api.expect_js(home_session, "!!document.querySelector('#home-search')", "New Tab search")
    submit_home_search(browser_api, home_session, "javascript:void(document.title='Unsafe scheme ran')")
    submit_home_search(browser_api, home_session, "file:///etc/passwd")
    assert browser_api.run(home_session, "new Promise(resolve => setTimeout(() => resolve("
                           "location.protocol === 'chrome:' && location.hostname === 'kernova-new-tab' "
                           "&& document.title !== 'Unsafe scheme ran'), 150))")
    submit_home_search(browser_api, home_session, site.removeprefix("http://").replace("127.0.0.1", "localhost"))
    browser_api.expect_js(home_session, "location.hostname === 'localhost' && !!document.querySelector('main > p')",
                          "New Tab localhost and port address")
    subprocess.run(["xdotool", "key", "--clearmodifiers", "ctrl+l"], check=True)
    subprocess.run(["xdotool", "type", "--clearmodifiers", "kernova address bar test"], check=True)
    subprocess.run(["xdotool", "key", "Return"], check=True)
    expect_search(browser_api, home_session, "kernova address bar test")
    print("PASS native New Tab and address-bar searches with zero inference", flush=True)

    browser_api.call("Page.navigate", {"url": site}, home_session)
    browser_api.expect_js(home_session, "!!document.querySelector('main > p')", "native website tab")
    check_tab_open(browser_api, home, home_session, site, "#link", "other")
    check_tab_open(browser_api, home, home_session, site, "#link", "other",
                   modifiers=2, background=True)
    check_tab_open(browser_api, home, home_session, site, "#link", "other",
                   button="middle", background=True)
    check_tab_open(browser_api, home, home_session, site, "#submit", "submitted", expect_opener=True)
    check_tab_open(browser_api, home, home_session, site, "#banner", "banner", expect_opener=True)
    assert not CHAT_REQUESTS
    print("PASS native foreground/background tabs, banner popup, referrer, opener and POST", flush=True)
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
    other = browser_api.call("Target.createTarget", {"url": site + "other", "background": True})
    other_session = browser_api.attach(other)
    browser_api.expect_js(other_session, "document.title === 'Other page'", "background tab loaded")
    assert browser_api.run(panel_session, "document.querySelector('#context-url').title") == site
    browser_api.call("Target.activateTarget", other)
    browser_api.expect_js(panel_session, "document.querySelector('#page-context').hidden",
                          "switching tabs clears the attachment")
    browser_api.click(panel_session, "#capture-page")
    browser_api.expect_js(panel_session,
                          "document.querySelector('#context-url').textContent === 'Other page'",
                          "capture follows the active tab")

    # Start a navigation before the panel begins observing this tab.
    browser_api.call("Target.activateTarget", {"targetId": home["targetId"]})
    try:
        browser_api.run(other_session, "setTimeout(() => location.assign('/slow'), 0)")
        assert SLOW_NAV_STARTED.wait(timeout=10), "background navigation did not start"
        browser_api.call("Target.activateTarget", other)
        browser_api.expect_js(panel_session,
                              "document.querySelector('#capture-page').disabled && "
                              "document.querySelector('#page-context').hidden",
                              "capture disabled while background-started navigation is pending")
        browser_api.run(panel_session, "chrome.send('kernovaCapture', [])")
    finally:
        SLOW_NAV_RESUME.set()
    browser_api.expect_js(other_session, "document.title === 'Slow page'", "pending navigation committed")
    browser_api.expect_js(panel_session,
                          "!document.querySelector('#capture-page').disabled && "
                          "document.querySelector('#page-context').hidden",
                          "capture enabled without restoring the previous page attachment")
    browser_api.click(panel_session, "#capture-page")
    browser_api.expect_js(panel_session,
                          "document.querySelector('#context-url').textContent === 'Slow page'",
                          "capture follows the committed page")
    browser_api.call("Target.closeTarget", other)
    browser_api.expect_js(panel_session, "document.querySelector('#page-context').hidden",
                          "closing the attached tab clears the attachment")
    browser_api.click(panel_session, "#capture-page")
    browser_api.expect_js(panel_session,
                          "document.querySelector('#context-url').textContent === 'KERNOVA source fixture'",
                          "capture returns to the original tab")
    assert not CHAT_REQUESTS
    print("PASS explicit capture follows tab activation and closure without inference", flush=True)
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
    assert browser_api.run(panel_session, "document.querySelector('.message-source').textContent") == (
        "[1] KERNOVA source fixture")
    browser_api.click(panel_session, ".message-source")
    opened = until(lambda: browser_api.find(site, excluded=(home["targetId"],)),
                   "source opened in a Chromium tab")
    assert opened["type"] == "page"
    print("PASS native sidebar, fixed loopback streaming fixture, capture and internal answer source", flush=True)

    browser_api.click(panel_session, "#close-panel")
    until(lambda: not browser_api.find("chrome://kernova-panel.top-chrome/"),
          "closed sidebar WebUI destroyed")
    assert browser.poll() is None
    until(click_ask_button, "reopening the native Ask AI sidebar")
    reopened = until(lambda: browser_api.find("chrome://kernova-panel.top-chrome/"),
                     "reopened side panel")
    browser_api.expect_js(browser_api.attach(reopened),
                          "document.querySelector('#model-select')?.value === 'qa-local:test'",
                          "reopened sidebar ready")
    print("PASS native sidebar closes and reopens without ending the browser", flush=True)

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
                     "--no-proxy-server",
                     "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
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
