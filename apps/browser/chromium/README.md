# KERNOVA on Chromium for Linux

This downstream source overlay builds the Linux amd64 browser directly from the Chromium tag and revision in [upstream.json](upstream.json). The Chromium Views toolbar owns **Ask AI** and the native side-panel registry hosts the Ollama UI. The New Tab page and panel reuse the English KERNOVA markup, stylesheet, icons and bundled photographs from the 0.1.4 preview. The screenshots below show the installed direct Chromium preview.

The native address bar and New Tab search use Chromium's selected engine. The Ollama messages are registered only for the trusted internal sidebar. The browser process uses a fixed HTTP loopback endpoint with proxy bypass, no credentials and rejected redirects. Page capture runs in an isolated world in the active main frame on explicit request. Each streamed answer retains the title and URL from its attachment. Installed packages put the Chromium profile and managed device policies in KERNOVA-specific paths.

## Linux preview 158.0.8127.107

The [current Weather release](https://github.com/upnexlpd-blip/kernova-os/releases/tag/kernova-chromium-158.0.8127.107-6) provides three Debian 13 amd64 packages and their SHA-256 manifest. Download the three matching packages and install them together with `sudo apt install ./kernova-chromium*158.0.8127.107-6_amd64.deb`. The direct preview uses the `kernova-chromium` launcher and its own profile.

On 3 December 2026, the three packages for the earlier Debian revision `-1` were installed in a Debian 13.8 amd64 QEMU/WHPX guest. Chromium reported Seccomp-BPF enabled. A pointer click on the live Ferox banner at RSPS List opened its Discord invite in a foreground tab in the original window. The original tab remained open. Native regression checks covered background and foreground tabs, request method and body, referrer, opener, history, focus, resizing, downloaded file contents, denied devices and shutdown persistence. Canceling a close retained the unsaved text and tabs. The sidebar closed and reopened without ending the browser.

The loopback test confirmed explicit capture, form exclusion and an answer source that persisted after navigation. The installed browser also streamed a genuine `qwen2.5-coder:7b` response from host Ollama over a loopback-only SSH forward. Browsing continued during inference, **Stop** retained the partial response, an unavailable model produced Ollama HTTP 404, and delaying delivery of a real response exercised the native 90-second timeout. New Tab and address-bar searches produced zero inference requests. The tests used disposable browser profiles.

### Screenshots from the installed package

**New Tab with Nature**

![KERNOVA New Tab with the Yosemite photograph](../../../docs/evidence/browser-chromium-158/01-nature-new-tab.png)

**Space wallpaper and motion control**

![KERNOVA Change background picker with Space selected](../../../docs/evidence/browser-chromium-158/02-background-picker.png)

**City wallpaper and Ollama sidebar**

![KERNOVA sidebar showing a real local Ollama answer](../../../docs/evidence/browser-chromium-158/03-ollama-sidebar.png)

## Browser widgets

Use **Widgets** next to **Ask AI** to choose **Below address bar**, **Left side**, **Right side**, or **Hide**. The dock is browser chrome and stays open when the active page changes. **Customize** enables or disables Clock, Date and Weather and moves individual cards earlier in the row or column. The cards, their order and the chosen weather location are saved in the browser profile.

Weather starts disabled. Enable it under **Customize**, search for a city and choose a result. The widget shows current conditions in Celsius, including apparent temperature, daily highs and lows, and the maximum precipitation probability for the day. It checks for updates every 15 minutes while the dock is visible. The photograph follows the current condition and local daylight for the chosen city, with scenes for clear day, clear night, cloud, rain, snow, thunderstorms and fog. Unavailable forecasts show the last reading for that city if one exists. When the widget has no reading, it uses a neutral background.

Open-Meteo receives the city search and selected coordinates through two fixed HTTPS endpoints in the browser process. The widget does not request the device location or receive the contents of any tab. Weather photographs are bundled with the browser, so changing the scene generates no image requests to external services. Clock and Date work offline. The space between cards shows the browser surface. The package includes [wallpaper credits](../ui/assets/wallpapers/CREDITS.md) and [weather photograph credits](ui/assets/weather/CREDITS.md).

**Live Weather in Skopje, Los Angeles and Sapporo**

![Three Weather cards from the same Linux package with live forecasts for three cities](../../../docs/evidence/chromium-linux-158.0.8127.107-6/weather-cities.png)

**Widgets alongside a webpage**

![Weather, Date and Clock in the right dock while a page is open](../../../docs/evidence/chromium-linux-158.0.8127.107-6/widgets-light.png)

**Widgets below the address bar**

![Weather, Date and Clock in a horizontal dock below the address bar](../../../docs/evidence/chromium-linux-158.0.8127.107-6/widgets-under-address.png)

Release 158.0.8127.107-6 is packaged by setting `KERNOVA_PACKAGE_REVISION=6` when invoking `package-linux.sh`. The signed Discover repository uses the split packages built from that package.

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
  export ACCESSIBILITY_ENABLED=1 GTK_MODULES=gail:atk-bridge
  openbox & wm=$!
  trap "kill $wm 2>/dev/null || true" EXIT
  /usr/bin/python3 chromium/smoke-linux.py
'
```

The native smoke test loads the browser's own WebUI, decodes a bundled photo, pauses motion, checks device permissions and observes the renderer sandbox. It checks the New Tab and address-bar search destinations with external host resolution blocked. A loopback site exercises foreground links, modified clicks, a banner popup and POST. The sidebar test checks explicit capture, changing and closing tabs, form exclusion, streaming while browsing and the saved answer source. It counts inference requests before the first question. The streaming fixture runs on loopback. A real Ollama model requires a separate native run.

## Stable updates

The [GitHub Actions workflow on main](https://github.com/upnexlpd-blip/kernova-os/actions/workflows/chromium-stable-linux.yml) is scheduled every ten minutes. It reads Google's Stable feed, resolves the corresponding Chromium Git tag, and updates the version and revision in this branch when they change. GitHub controls actual scheduling times.

To enable automatic binary builds, register the dedicated Linux amd64 build runner with the label `kernova-chromium` and set the repository variable `KERNOVA_CHROMIUM_RUNNER` to that label. The build checks out the recorded development commit. It publishes a separate GitHub prerelease only after compiling, installing and exercising the sandboxed browser. KERNOVA's signed APT publisher uses separately approved package hashes for each browser preview.
