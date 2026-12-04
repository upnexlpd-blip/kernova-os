# Get KERNOVA updates in Discover

KERNOVA 0.1.3 includes the public signing key and package source. In an installed Plasma session, Discover periodically checks for updates and shows a notification when a newer package is available. Open **Discover â†’ Updates** to review and install it. A GitHub account is unnecessary.

## Install KERNOVA Browser

For the edition built directly on Chromium, search Discover for **KERNOVA Browser (Chromium)** by **KERNOVA OS**. Select **Install**, or run `sudo apt update` followed by `sudo apt install kernova-chromium`. It uses a separate Linux profile and can be installed alongside the Electron preview. The [current Chromium release](https://github.com/upnexlpd-blip/kernova-os/releases/tag/kernova-chromium-158.0.8127.107-7) includes the amd64 Debian packages, checksums and screenshots.

On an installed KERNOVA amd64 desktop, open **Discover**, refresh the catalog, search for **KERNOVA Browser**, and choose **Install**. The optional browser is available in the same signed APT archive as the desktop updates. Once installed, newer approved package versions appear in **Updates**.

```sh
sudo apt update
sudo apt install kernova-browser
```

The earlier Electron package is pinned by its [release checksum](../apps/browser/debian/kernova-browser-apt.sha256).

On 30 November 2026, Discover 6.3.6 on Debian 13.8 amd64 in QEMU returned one result for KERNOVA Browser. PackageKit installed 0.1.4 from the signed test snapshot and the sandboxed browser launched. APT refreshed the public channel and downloaded the exact approved package. [Signed publication](https://github.com/upnexlpd-blip/kernova-os/actions/runs/46323011464) · [Repository snapshot](https://github.com/upnexlpd-blip/kernova-linux/tree/909d219f7cc13afd8ff4f352d0e34099c2b60b2d)

On 30 November 2026, a Debian 13.8 amd64 guest upgraded the installed browser from 0.1.4 to 0.1.5 using the public APT source. The archive signature and package SHA-256 matched the approved release. AppStream returned the developer **KERNOVA OS** and release **0.1.5**. Searching for **KERNOVA Browser** in KDE Discover returned one result. [Signed publication](https://github.com/upnexlpd-blip/kernova-os/actions/runs/46486096335) · [Published archive](https://github.com/upnexlpd-blip/kernova-linux/tree/093a6e19a0095b264f270155a4f5533636b87476)

If APT finds the package and Discover search is empty, refresh the local application catalog. Close and reopen Discover after these commands.

```sh
sudo apt-get update --error-on=any -o Acquire::IndexTargets::deb::DEP-11::DefaultEnabled=true
sudo appstreamcli refresh-cache --force --source=os
appstreamcli get com.kernova_os.KernovaBrowser
```

## Apply the 0.1.36 donation notification update

Open **Discover → Updates → Refresh**, then install the signed KERNOVA updates.
Sign out and back in to Plasma. **Support KERNOVA OS** appears once for each
account on an installed system. [Release packages and screenshot](https://github.com/upnexlpd-blip/kernova-os/releases/tag/testing-v0.1.36)

## Upgrade an installed system to 0.1.35

Open **Discover → Updates → Refresh → Update All**. The signed desktop update
includes Cinnamon, KERNOVA Appearance, KERNOVA Modes and five SDDM login
themes. After restarting, choose Cinnamon from the session menu at sign-in.
In Plasma, add **KERNOVA Modes** from **Add Widgets** and select a login theme
under **System Settings → Login Screen (SDDM)** when ready.

The terminal uses the same signed GitHub package source.

```sh
sudo apt update
sudo apt upgrade
```

## Window Tools 0.1.23

On a standard installed KERNOVA desktop, open **Discover → Updates → Refresh → Update All** and authenticate if prompted. The stable desktop package version `0.1.23+stable1` installs Window Tools automatically. Enable it under **System Settings → Window Management → KWin Scripts → KERNOVA Window Tools → Apply**. See the [Window Tools guide](window-tools.md) for the layouts, templates and Undo.

## Connect phone, System Help and adaptive power in 0.1.21

Open **Discover → Updates → Refresh → Update All**. In **KERNOVA Welcome → Getting started → Connect phone**, allow Plasma to share the screen and input devices. On the same home network, enter Krfb’s address and desktop sharing password in RealVNC Viewer, then accept the incoming connection on the computer. Turn off **Enable Desktop Sharing** in Krfb to end the session. The desktop-side checks passed on Plasma Wayland. RealVNC Viewer checks on physical Android and iPhone devices are pending.

Run `kernova-doctor scan` for system diagnostics and `kernova-adaptive status` to inspect adaptive power management. Automatic low-battery profile changes are opt-in.

## KERNOVA Torrent and Steam startup in 0.1.7

Open **Discover > Updates > Refresh**, then select **Update All**. To start a download, double-click a torrent in Dolphin or open a magnet link and select **Download**. Find **KERNOVA Torrent** in the application menu to view progress, change speed limits, pause a transfer or open its folder. After signing back in, unfinished downloads resume automatically. Removing a transfer keeps its downloaded files.

For Steam, install the Flathub application in Discover and launch **Steam** from the application menu. The first launch downloads the Steam client before the sign-in screen appears. Restart KERNOVA once after applying the desktop update so the current user receives the new Steam device permissions. If the controller warning is already open, you can click **OK** to continue the client download. To capture a launch failure on the affected computer, run `flatpak run com.valvesoftware.Steam` in Konsole.

## Open Windows games in 0.1.6

Install the update in **Discover → Updates**. In Dolphin, double-click the downloaded Windows `.exe` installer and confirm **Execute** if prompted. The first launch downloads Wine and its runtime from Flathub for your account. Follow the game's installer, then open **Windows Programs** in the application menu and select the installed shortcut.

For OpenTTD 15.3, keep the default Start Menu shortcut and allow the game's first-run graphics download. The launcher disables this game's Windows MIDI music driver because it stalled during testing. Game compatibility depends on the title.

## Install Smart Performance 0.1.4

On an installed KERNOVA 0.1.3 desktop, connect to the internet and wait for the Discover notification, or open **Discover > Updates > Refresh**. Select **Update All**, authenticate and open **KERNOVA Performance Center** from the application menu. To verify the installed release, run `dpkg-query -W kernova-desktop kernova-performance`.

## Connect an existing 0.1.2 installation

Open Konsole on the installed system and run the following commands once. They verify the downloaded source configuration, register the archive and remove the old installer-only entry from the installed system. Your account and files stay in place.

```sh
(
  set -e
  work=$(mktemp -d)
  cd "$work"
  curl -fsSL https://raw.githubusercontent.com/upnexlpd-blip/kernova-linux/apt/kernova.sources -o kernova.sources
  echo '5501daf88da0afff004ba7c034792f76cb847f6382e0e277b3439d2f05a71fdf  kernova.sources' | sha256sum -c -
  sudo install -m 0644 kernova.sources /etc/apt/sources.list.d/kernova.sources
  if ! grep -qw 'boot=live' /proc/cmdline; then
    sudo sed -i '/^deb \[trusted=yes\] file:\/run\/live\/medium trixie main non-free-firmware$/d' /etc/apt/sources.list
  fi
  sudo apt-get update --error-on=any
)
```

Open **Discover â†’ Updates**. Check the candidate version with `apt-cache policy kernova-desktop`. Changes made in a regular Live session are temporary.

## Publish a release

Increase the version in `product.json` and `packages/debian/changelog` and push the release to the main branch of kernova-os. For 0.1.4, GitHub Actions promotes the five tested Debian packages, verifies them against the approved release manifest, signs the stable index and publishes it on the apt branch of kernova-linux. Every Monday it renews the indexes using the original packages. Live-only changes, such as boot menus, ship on new installation media.

A browser-only release updates the approved browser checksum and its Discover catalog. The stable publisher then includes the tested amd64 package under its own version and refreshes the same signed APT index.

The primary key fingerprint is `7656 A706 E55A 3F68 686D E0FD B9EF 5C29 B220 41E8`. Renew the signing subkey before November 2029 and distribute the refreshed public key through the current trusted channel. The primary private key stays outside GitHub. The publishing workflow uses GitHub Actions secrets for the signing subkey and the package repository deploy key.

The amd64 release may have separate executable data and runtime packages. Discover installs the matching dependencies automatically. For a manual GitHub install, download every amd64 package from the same release and pass them to APT together. The package installer verifies the executable checksum and reconstructs it locally. It requires no network access during configuration.
