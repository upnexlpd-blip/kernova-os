# KERNOVA on Chromium for Linux

This downstream source overlay builds the Linux amd64 browser directly from the Chromium tag and revision in [upstream.json](upstream.json). The Chromium Views toolbar owns **Ask AI** and the native side-panel registry hosts the Ollama UI. The New Tab page and panel reuse the English KERNOVA markup, stylesheet, icons and bundled photographs from the 0.1.4 preview. The three [reference screenshots](../README.md#linux-screenshots) show that installed preview.

The native address bar and New Tab search use Chromium's selected engine. The Ollama messages are registered only for the trusted internal sidebar. The browser process uses a fixed HTTP loopback endpoint with proxy bypass, no credentials and rejected redirects. Page capture runs in an isolated world in the active main frame on explicit request. Each streamed answer retains the title and URL from its attachment. Installed packages put the Chromium profile and managed device policies in KERNOVA-specific paths.

## Development status

On 30 November 2026, a Debian 13.8 amd64 QEMU guest ran GN generation and the WebUI header dependency check at the pinned Chromium revision. That check includes the toolbar's side-panel registry dependency. The public [0.1.5 package](https://github.com/upnexlpd-blip/kernova-os/releases/tag/browser-v0.1.5) uses Electron. Native Chromium packaging and installed-window verification for this development branch are pending.

## Build in a dedicated Linux guest

Use an amd64 Linux guest with at least 100 GB of free disk space. A guest with 200 GB of disk and 16 GB of memory leaves room for the checkout and first build. Resolve its runtime and test dependencies through the signed distribution package archive. Follow the [Chromium checkout and system dependency guide](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/build_instructions.md) and run Chromium's checked-out `build/install-build-deps.sh` once to prepare the host. To rebuild automatically across revisions, use the same dedicated build directory and toolchain.

```sh
cd apps/browser
bash chromium/build-linux.sh "$HOME/kernova-chromium-builder"
```

The script verifies the Chromium Git identity, runs dependency hooks, applies the source overlay, checks the GN graph for the new targets and builds Chromium's browser and sandbox helper. The package, source revision record and checksum are written to `apps/browser/release/chromium/<version>/`. The installed package uses the separate `kernova-chromium` command and its own profile, so it can be tested alongside version 0.1.4.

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

The native smoke test loads the browser's own WebUI, decodes a bundled photo, pauses motion, exercises the toolbar and panel, checks device permissions and observes the Chromium renderer sandbox. It uses a loopback fixture to verify streaming, explicit page capture, form exclusion, zero inference before send and source opening. A real Ollama model requires a separate native run.

## Stable updates

The [GitHub Actions workflow on main](https://github.com/upnexlpd-blip/kernova-os/actions/workflows/chromium-stable-linux.yml) is scheduled every ten minutes. It reads Google's Stable feed, resolves the corresponding Chromium Git tag, and updates the version and revision in this branch when they change. GitHub controls actual scheduling times.

To enable automatic binary builds, register the dedicated Linux amd64 build runner with the label `kernova-chromium` and set the repository variable `KERNOVA_CHROMIUM_RUNNER` to that label. The build checks out the recorded development commit. It publishes a separate GitHub prerelease only after compiling, installing and exercising the sandboxed browser. KERNOVA's signed APT channel distributes the Electron preview separately.
