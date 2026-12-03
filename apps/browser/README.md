# KERNOVA Browser + AI

A desktop developer preview with real Chromium-backed browser tabs and an optional Ollama sidebar. The interface is English. It runs separately from the hosted KERNOVA Search website.

## Direct Chromium preview for Linux

Open Discover and search for **KERNOVA Browser (Chromium)**. Existing installations can use **Discover → Updates**. KERNOVA OS publishes this Debian 13 amd64 preview as a separate package with its own browser profile.

The Weather update adds clock, date and live city forecasts in a browser dock that can sit below the address bar or beside the page. The weather card changes its photograph with the selected city's conditions and daylight. GitHub provides the three matching packages, their checksums and screenshots. [Weather update 158.0.8127.107-6](https://github.com/upnexlpd-blip/kernova-os/releases/tag/kernova-chromium-158.0.8127.107-6)

See the direct Chromium README for the widget controls and native browser verification. [Direct Chromium documentation](https://github.com/upnexlpd-blip/kernova-os/tree/browser/chromium-linux/apps/browser/chromium)

## Linux screenshots

Captured from the installed KERNOVA Browser 0.1.5 package on Debian 13.8 amd64 in QEMU. The bookmarks are sample entries. Ollama was offline.

**Change background** with Light selected, the colour palette open and the Nature photograph.

![New Tab showing the wallpaper and colour picker](../../docs/evidence/browser-0.1.5/01-change-background.jpg)

**Ask and bookmarks** with the local client launch buttons and four saved sites.

![Bookmarks bar and Ask panel with Codex and Claude Code terminal buttons](../../docs/evidence/browser-0.1.5/02-ask-and-bookmarks.jpg)

**Browser menu** with the local Chromium profile, incognito window and browsing tools.

![Three-dot menu open in KERNOVA Browser on Debian](../../docs/evidence/browser-0.1.5/03-browser-menu.jpg)

## Linux preview 0.1.5

**Change background** on a new tab contains Light, Dark and Device modes, fifteen colour swatches and a custom colour picker alongside the photographs and motion setting. The bookmarks bar opens saved pages, with extra entries under **»** and the full list under **All bookmarks**.

Open the toolbar’s three-dot menu to find, print, zoom, copy the address or save a page. **Local Chromium profile → Continue current page in this profile** reopens the selected URL in Debian Chromium. That separate Linux profile handles Gmail sign-in, saved passwords, autofill, bookmarks, tab groups and extensions with Chromium’s own interface. Google sign-in happens on Google's site. Chromium sync is disabled. Its bookmarks and cookies are separate from the preview window. **New incognito window** uses Chromium’s private browsing mode. The Debian package recommends Chromium and its sandbox; on minimal installs use `sudo apt install chromium chromium-sandbox`.

In **Ask → Open in terminal**, Codex and Claude Code launch the installed interactive client with its own sign-in. Make `codex` or `claude` available on the desktop PATH or in `~/.local/bin`. The launcher passes no prompt, attachment, credentials or browsing history. Ollama continues to answer inside the sidebar.

## Everyday browsing

- The tab strip shares the top row with the native Windows controls. The New Tab page has a centered search field and shortcuts.
- Select **Change background** in the lower-right corner of New Tab. Space, Nature and City are real photographs stored in the app, with a slow pan and zoom. [Photo credits](ui/assets/wallpapers/CREDITS.md) are included. Choose **Default** for the standard background. Animation can be paused and follows the system's reduced-motion preference.
- **Change background** and **Ask AI** show a soft moving colour glow on pointer hover or keyboard focus. They respect the system’s reduced-motion preference.
- Enter a web address or ordinary search in the address bar. Search opens Google, or DuckDuckGo if selected in Settings, inside a KERNOVA tab. It never invokes an AI model.
- Supported links requesting a new window open in KERNOVA. Foreground links select the new tab. Background links leave the current tab and its focus in place.
- The browser supports independent tabs, Back, Forward, Reload, local bookmarks, local history, and download save dialogs.
- When a website warns about unsaved changes, choose **Stay** to keep the tab and form intact or **Leave** to close it. Closing the browser checks all open tabs before closing any of them.
- The sidebar starts closed. Open it with **Ask AI**, **Settings**, or the **Bookmarks** shortcut on a new tab.
- In **Ask**, prompt starters fill an editable draft. The composer shows an attached page next to the message before you send it.
- Browsing and search continue to work when Ollama is stopped or no model is installed. An internet connection is still required for websites and search engines.

## Run from source

Install Node.js 22.12 or newer. In this directory:

```sh
npm ci
npm start
```

The first install downloads the pinned Electron runtime for your operating system. Run the browser as a normal desktop user with Chromium's sandbox enabled. Do not use `--no-sandbox`.

## Optional AI on this computer

1. Install Ollama from its official website, https://ollama.com/download.
2. Install the default local model:

   ```sh
   ollama pull qwen3:8b
   ```

3. For strictly local inference, set `OLLAMA_NO_CLOUD=1` in Ollama's service environment, or set `"disable_ollama_cloud": true` in its `server.json` configuration, and restart Ollama. A localhost API alone does not guarantee that an externally configured model alias never routes to a cloud provider.
4. Keep Ollama's API on its default loopback address, `127.0.0.1:11434`. This desktop app requires no hosted gateway, API key, permissive CORS rule, or public Ollama port.
5. Open Settings in KERNOVA and select **Refresh models**, then an installed local model.
6. Ask a question in the separate AI composer. Responses stream while browser tabs remain usable. **Stop** cancels the current answer.

**Use current page** attaches a snapshot of the current page's readable text. It does not automatically send a chat request. Only an explicit question invokes the model. The attachment is shown in the panel and cleared when its page navigates or when you remove it. Page extraction excludes form controls and editable areas, reads only the main document, and is capped at 12,000 characters. It is not a PDF, image or embedded-frame reader.

Each answer created using a page snapshot keeps the original page title and URL for this session. Its **[1]** source button opens a new KERNOVA tab, including after you clear the live attachment or navigate away.

Answers are informational and may contain mistakes. The assistant has no browsing action, shell, file, purchase, login, or message-sending tools. It cannot automatically follow instructions embedded in a webpage. Model instructions distinguish page text from trusted app instructions; citations should still be checked against the page.

## Shortcuts

| Shortcut | Action |
| --- | --- |
| Ctrl/Cmd + L | Focus address bar |
| Ctrl/Cmd + T | New tab |
| Ctrl/Cmd + W | Close tab |
| Ctrl + Tab / Ctrl + Shift + Tab | Next / previous tab |
| Alt + Left / Right | Back / forward |
| Ctrl/Cmd + R | Reload |
| Ctrl/Cmd + D | Save current page |
| Ctrl/Cmd + Shift + A | Toggle AI sidebar |

## Install on KERNOVA OS or Debian 13 amd64

With the signed KERNOVA APT source enabled, use **Discover → Search → KERNOVA Browser → Install**. In a terminal, use `sudo apt update` and `sudo apt install kernova-browser`. [KERNOVA update guide](../../docs/github-updates.md#install-kernova-browser)

For manual installation, download `kernova-browser_0.1.5_amd64.deb` and `SHA256SUMS` from the [Linux browser release](https://github.com/upnexlpd-blip/kernova-os/releases/tag/browser-v0.1.5). In the download directory:

```sh
sha256sum -c SHA256SUMS
sudo apt install ./kernova-browser_0.1.5_amd64.deb
```

Open **KERNOVA Browser** from the application menu. An older version installed from a Debian package upgrades in place.

## Build a Linux package or portable preview

```sh
bash scripts/build-deb.sh
npm run package -- --platform=win32
npm run package -- --platform=linux
```

The Debian build requires an amd64 Linux build host with Node.js, npm and dpkg. Run `npm ci` before packaging. Outputs are under `release/<version>/`. Portable builds should stay together in their extracted application folder.

## Data and boundaries

The trusted application shell and ordinary websites have separate Electron sessions. Websites have no Node.js integration, no preload bridge, and no access to the app's privileged commands. Chromium sandboxing, context isolation, web security and certificate checks remain enabled. The app never opens arbitrary operating-system protocol handlers.

History, saved pages, settings and normal website cookies live in Electron's user-data directory on this device. AI conversations, their source metadata and page snapshots live in session memory. Ollama's logging and configuration are independent. Ordinary search terms go to the selected search engine. Webpage text enters an AI request after you attach the page and send a question.

## Preview limits

This preview supports HTTP and HTTPS main-frame destinations. Some specialized sign-in popups and non-web links are unsupported. Camera, microphone, location, notifications and screen capture are denied. Unsaved-change warnings depend on the page using Chromium's `beforeunload` mechanism and an orderly browser close. Debian users receive package updates via APT or Discover. Password management, extensions and private windows use the separate local Chromium profile. DRM depends on the site and installed browser components.

Ollama is optional and must already run on this machine with an installed local model. It is not bundled or downloaded by KERNOVA. One AI answer runs at a time, with bounded input/output and a 90-second deadline. The software does not promise a particular generation speed or concurrent-user capacity.

## Verification

```sh
npm test
npm run check
npm run test:native
```

The 18 unit tests cover navigation, persistence, local launch actions and Ollama transport. The native suite uses a disposable profile and a loopback website in a real Electron window. Set `KERNOVA_TEST_OFFLINE_OLLAMA=1` to simulate a failed model lookup, or use `KERNOVA_TEST_LIVE_OLLAMA=1` and optionally `KERNOVA_TEST_OLLAMA_MODEL` to run real inference against an installed local model.

Version 0.1.1 was tested on Windows 11 Pro x64 with Electron 45.5.0 and sandboxing enabled. Tests covered tab and window close cancellation, POST/referrer/opener behavior, native view bounds, history navigation, focus, bookmarks, stored settings, downloads and denied device permissions. The portable package was launched on Windows. An ordinary banner click, a middle click, Ctrl+Enter, the unsaved-changes dialog and the native Save and Cancel download controls were exercised in that package.

The installed `qwen2.5-coder:7b` model streamed through the native sidebar. Stop, browsing during inference, a missing-model response and internal answer-source opening were observed. The 90-second deadline was verified by stalling delivery after the first bytes from the real Ollama connection. The search test checked both engine destinations and counted zero chat requests across searches, navigation and capture. The [Linux workflow](../../.github/workflows/browser-linux.yml) runs tests with a sandboxed Electron window in a hosted Ubuntu 24.04 VM and launches the installed Debian package as an unprivileged desktop user.

On 30 November 2026 the Linux workflow passed the unit, syntax, sandboxed native and installed-window checks for 0.1.5. In a Debian 13.8 QEMU guest the release package opened the dedicated Chromium profile, displayed the native Password Manager and bookmark manager, persisted a sample bookmark and opened a private window. The terminal launch checks used fixture executables in real terminals. In a disposable local Chromium profile, the native Password Manager saved a synthetic login. Personal Gmail, Codex and Claude accounts were not used. [Build and native checks](https://github.com/upnexlpd-blip/kernova-os/actions/runs/46484530693)

The installed 0.1.5 Linux browser also completed a live Ollama run using the test host's existing `qwen2.5-coder:7b` model over loopback forwarding. The run exercised streaming, browsing during an answer, Stop, source reopening, an absent model and the response deadline. Google and DuckDuckGo searches, navigation and explicit page capture made zero inference requests. [Linux release verification](../../docs/evidence/browser-0.1.5/linux-verification.txt)

## Official technical references

- https://www.electronjs.org/docs/latest/api/web-contents-view
- https://www.electronjs.org/docs/latest/tutorial/security
- https://www.electronjs.org/docs/latest/api/navigation-history
- https://www.electronjs.org/docs/latest/api/structures/window-open-handler-response
- https://docs.ollama.com/api/chat
- https://docs.ollama.com/faq

Electron and bundled Chromium components retain their upstream licenses and notices in portable builds. The KERNOVA application code in this project is provided as a development deliverable; no upstream branding or affiliation is implied.
