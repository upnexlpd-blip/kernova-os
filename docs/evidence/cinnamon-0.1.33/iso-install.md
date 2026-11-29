# KERNOVA 0.1.33 installer verification

The 29 November 2026 Debian 13 amd64 builder created a complete hybrid ISO with 1,495 installed packages. Its media validator checked 91 required package versions, the BIOS and UEFI boot records, both internal hash lists and the Debian-authenticated installer. Windows independently matched the exported ISO SHA-256.

- File `kernova-os-0.1.33-amd64.iso`, 2,132,869,120 bytes
- SHA-256 `7f20cfa8457184da7d2d00170e8e67a061ee62b2d40aac14c83084b576fe6a44`
- Source revision `c1ecfa63416323516874411b3c3a0d5990b5324d`
- [Seven exact package hashes](../../../packages/releases/0.1.33.sha256)

The first boot test found that Debian's live-config left SDDM's autologin session empty when Cinnamon owned the session alternative. The corrected live hook sets Plasma for that case. The installer initializes the first preselected login session to Plasma and SDDM remembers later selections. The corrected image was mastered from the complete build with the two updated installer hooks and checksum lists. The root filesystem and Debian packages remained byte-for-byte identical and the full media validator ran again.

| Check | Result |
| --- | --- |
| Diskless BIOS Live startup | [Plasma desktop and Welcome 0.1.33](iso-bios-live.png) |
| UEFI Calamares installation | [Offline install complete](iso-cal-finish-repeat.png) on a fresh 48 GiB VirtIO disk with EFI and ext4 |
| First boot without the installer | [SDDM offered Plasma by default](iso-installed-fresh-login.png). The new user selected Cinnamon and signed in. |
| Installed package integrity and theme settings | [Terminal transcript](iso-installed-qa-pass.png) shows the ext4 root, matching versions of all seven packages, successful application of all five themes as UID 1000, restored settings, and a clean dpkg audit. |
| Graphical theme switching | Opened KERNOVA Appearance from the Cinnamon menu, applied Ohrid and clicked [Nemo](iso-installed-ohrid.png) and [Appearance](iso-installed-appearance-active.png) on the panel. The focused state moved to each application. |

QEMU used WHPX on Windows, with no network interfaces attached to the install VM. Secure Boot key enforcement and physical hardware were outside these runtime checks. The source suite finished with 135 passes and one skip.

## Persistence and stable Discover upgrade

After a cold restart of the installed disk, SDDM remembered the Cinnamon session and [Paper retained its panel, wallpaper and left-side controls](iso-paper-appearance-after-reboot.png). Restore previous was available after signing in again. The same account then opened the [installed Plasma Wayland desktop](iso-installed-plasma-wayland.png).

A disposable copy of the installed disk was set to the seven authenticated 0.1.32 packages. In Plasma Wayland, Discover [offered all seven 0.1.33 updates](iso-discover-updates.png). **Update All** completed and Discover [reported Up to date](iso-discover-upgrade-state.png). The [package query and audit](iso-discover-installed-versions.png) confirmed all seven at 0.1.33 with no dpkg issues.

The signed [stable publisher](https://github.com/upnexlpd-blip/kernova-os/actions/runs/46268789137) published the [APT archive snapshot](https://github.com/upnexlpd-blip/kernova-linux/commit/f0c8168b70ac2ad8f3c4174c61d382c40421429b). An independent download verified the InRelease signature against the archive key, the signed package index, and every package SHA-256 against the tested ISO manifest.
