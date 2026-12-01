# KERNOVA on Chromium for Linux

This downstream source overlay builds the Linux amd64 browser directly from the Chromium tag and revision in [upstream.json](upstream.json). The Chromium Views toolbar owns **Ask AI** and the native side-panel registry hosts the Ollama UI. The New Tab page and panel reuse the English KERNOVA markup, stylesheet, icons and bundled photographs from the 0.1.4 preview. The three [reference screenshots](../README.md#linux-screenshots) show that installed preview.

The native address bar and New Tab search use Chromium's selected engine. The Ollama messages are registered only for the trusted internal sidebar. The browser process uses a fixed HTTP loopback endpoint with proxy bypass, no credentials and rejected redirects. Page capture runs in an isolated world in the active main frame on explicit request. Each streamed answer retains the title and URL from its attachment. Installed packages put the Chromium profile and managed device policies in KERNOVA-specific paths.

## Development status

On 1 December 2026, the Debian 13.8 amd64 guest generated the GN build for Chromium 158.0.8127.88 and passed the WebUI header dependency check. Chromium's own Clang compiled the KERNOVA sidebar and toolbar button, the Views toolbar, the native side-panel action registration, the popup navigator, the WebUI registrations and the New Tab rewrite. The linked Linux sandbox helper returned API version 1. The full build started on six hardware-accelerated virtual CPUs with 14 GiB of guest memory. The [0.1.5 package](https://github.com/upnexlpd-blip/kernova-os/releases/tag/browser-v0.1.5) is the published Electron preview. An installed-window test and a downloadable package for this direct Chromium build are pending.

In the same guest, all 143 KERNOVA repository tests passed. The popup test was also exercised against Debian Chromium 156.0.8078.114 with Seccomp-BPF enabled. A regular link opened in the foreground, Ctrl-click and middle-click opened in the background, and a POST form preserved its body, referrer and opener. The control browser opened the banner in another window. The KERNOVA test requires it to open in the original window.

AppStream 1.0.5 validated the direct package's metadata and composed a local catalog containing the developer **KERNOVA OS**, the desktop launcher and both 64- and 128-pixel icons. This development package uses the separate component ID `com.kernova_os.KernovaChromium`. The public Discover listing for version 0.1.5 uses `com.kernova_os.KernovaBrowser`.

## Build in a dedicated Linux guest

Use an amd64 Linux guest with at least 100 GB of free disk space. A guest with 200 GB of disk and 16 GB of memory leaves room for the checkout and first build. Resolve its runtime and test dependencies through the signed distribution package archive. Follow the [Chromium checkout and system dependency guide](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/build_instructions.md) and run Chromium's checked-out `build/install-build-deps.sh` once to prepare the host. To rebuild automatically across revisions, use the same dedicated build directory and toolchain.

```sh
cd apps/browser
bash chromium/build-linux.sh "$HOME/kernova-chromium-builder"
```

The script verifies the Chromium Git identity, runs dependency hooks, applies the source overlay, checks the GN graph for the new targets and builds Chromium's browser and sandbox helper. The package, source revision record and checksum are written to `apps/browser/release/chromium/<version>/`. The installed package uses the separate `kernova-chromium` command and its own profile, so it can be tested alongside version 0.1.5.

Install the generated package in the guest. Test it with a temporary profile, Xvfb, Openbox, AT-SPI and the distro packages `python3-pyatspi` and `python3-websocket`.

```sh
cd apps/browser
sudo apt install ./release/chromium/*/kernova-chromium_*_amd64.deb
dbus-run-session -- xvfb-run -a -s '-screen 0 1500x1000x24' bash -euc '
  openbox & wm=$!
  trap "kill $wm 2>/dev/null || true" EXIT
  /usr/bin/python3 chromium/smoke-linux.py
'
```

The native smoke test loads the browser's own WebUI, decodes a bundled photo, pauses motion, checks device permissions and observes the renderer sandbox. It checks the New Tab and address-bar search destinations with external host resolution blocked. A loopback site exercises foreground links, modified clicks, a banner popup and POST. The sidebar test checks explicit capture, changing and closing tabs, form exclusion, streaming while browsing and the saved answer source. It counts inference requests before the first question. The streaming fixture runs on loopback. A real Ollama model requires a separate native run.

## Stable updates

The [GitHub Actions workflow on main](https://github.com/upnexlpd-blip/kernova-os/actions/workflows/chromium-stable-linux.yml) is scheduled every ten minutes. It reads Google's Stable feed, resolves the corresponding Chromium Git tag, and updates the version and revision in this branch when they change. GitHub controls actual scheduling times.

To enable automatic binary builds, register the dedicated Linux amd64 build runner with the label `kernova-chromium` and set the repository variable `KERNOVA_CHROMIUM_RUNNER` to that label. The build checks out the recorded development commit. It publishes a separate GitHub prerelease only after compiling, installing and exercising the sandboxed browser. KERNOVA's signed APT channel distributes the Electron preview separately.
