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
