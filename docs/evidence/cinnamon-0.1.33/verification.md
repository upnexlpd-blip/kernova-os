# Cinnamon theme verification

Tested the 0.1.33 candidate on 29 November 2026 in a Debian 13 amd64 QEMU VM. A real Cinnamon 6.4.10 session used Muffin 6.4.1 and a 1440 × 900 X11 framebuffer. The user account applied and restored every theme without elevated privileges.

| Theme | Bottom panel | Window controls | Desktop capture |
| --- | --- | --- | --- |
| Ohrid | 44 px | Right | [Ohrid](Ohrid.png) |
| Carbon | 34 px | Right | [Carbon](Carbon.png) |
| Paper | 40 px | Left | [Paper](Paper.png) |
| Ember | 48 px | Right | [Ember](Ember.png) |
| Aurora | 50 px | Right | [Aurora](Aurora.png) |

## Checks run

- Built all seven Debian packages and installed the resulting branding package in the VM. The source suite ran 136 tests with 2 skips and no failures.
- Launched KERNOVA Appearance from its installed desktop entry. Selected each preview and applied the theme from the running chooser.
- Clicked between Nemo and the chooser using their named bottom-panel buttons. Verified actual panel height and focused and idle button colors against the theme manifest for all five designs.
- Checked the order of the title-bar controls and used them to minimize, maximize, restore and close the chooser for each theme. Restored the minimized window using its task button.
- Opened the Cinnamon application menu in every theme and checked its rendered background against the theme palette.
- Switched through all five themes, closed and reopened the chooser, then used **Restore previous** to recover the initial theme, height and task-label setting.
- Repeated switching with a 37 px top panel and a separate 30 px right panel. Rebooted the VM and started a new Cinnamon session. Aurora rendered with a 50 px bottom panel. Restore recovered the original panel positions, heights, applet list, task-label preference and all tracked appearance settings.
- The ISO installer profile and its validator were updated. See the [installer verification](iso-install.md) for the subsequent ISO build and clean installation.

## Changed files

Paths are relative to the KERNOVA OS repository.

- `apps/appearance/themes.py`
- `apps/integration/kernova-appearance.desktop`
- `apps/welcome/system_info.py`
- `branding/cinnamon/previews/Aurora.jpg`
- `branding/cinnamon/previews/Carbon.jpg`
- `branding/cinnamon/previews/Ember.jpg`
- `branding/cinnamon/previews/Ohrid.jpg`
- `branding/cinnamon/previews/Paper.jpg`
- `branding/cinnamon/themes.json`
- `branding/cinnamon/themes/KERNOVA-Aurora/backgrounds/wallpaper.jpg`
- `branding/cinnamon/themes/KERNOVA-Aurora/cinnamon/cinnamon.css`
- `branding/cinnamon/themes/KERNOVA-Aurora/cinnamon/thumbnail.png`
- `branding/cinnamon/themes/KERNOVA-Aurora/gtk-3.0/controls/close.svg`
- `branding/cinnamon/themes/KERNOVA-Aurora/gtk-3.0/controls/maximize.svg`
- `branding/cinnamon/themes/KERNOVA-Aurora/gtk-3.0/controls/minimize.svg`
- `branding/cinnamon/themes/KERNOVA-Aurora/gtk-3.0/controls/restore.svg`
- `branding/cinnamon/themes/KERNOVA-Aurora/gtk-3.0/gtk-dark.css`
- `branding/cinnamon/themes/KERNOVA-Aurora/gtk-3.0/gtk.css`
- `branding/cinnamon/themes/KERNOVA-Aurora/index.theme`
- `branding/cinnamon/themes/KERNOVA-Carbon/backgrounds/wallpaper.jpg`
- `branding/cinnamon/themes/KERNOVA-Carbon/cinnamon/cinnamon.css`
- `branding/cinnamon/themes/KERNOVA-Carbon/cinnamon/thumbnail.png`
- `branding/cinnamon/themes/KERNOVA-Carbon/gtk-3.0/controls/close.svg`
- `branding/cinnamon/themes/KERNOVA-Carbon/gtk-3.0/controls/maximize.svg`
- `branding/cinnamon/themes/KERNOVA-Carbon/gtk-3.0/controls/minimize.svg`
- `branding/cinnamon/themes/KERNOVA-Carbon/gtk-3.0/controls/restore.svg`
- `branding/cinnamon/themes/KERNOVA-Carbon/gtk-3.0/gtk-dark.css`
- `branding/cinnamon/themes/KERNOVA-Carbon/gtk-3.0/gtk.css`
- `branding/cinnamon/themes/KERNOVA-Carbon/index.theme`
- `branding/cinnamon/themes/KERNOVA-Ember/backgrounds/wallpaper.jpg`
- `branding/cinnamon/themes/KERNOVA-Ember/cinnamon/cinnamon.css`
- `branding/cinnamon/themes/KERNOVA-Ember/cinnamon/thumbnail.png`
- `branding/cinnamon/themes/KERNOVA-Ember/gtk-3.0/controls/close.svg`
- `branding/cinnamon/themes/KERNOVA-Ember/gtk-3.0/controls/maximize.svg`
- `branding/cinnamon/themes/KERNOVA-Ember/gtk-3.0/controls/minimize.svg`
- `branding/cinnamon/themes/KERNOVA-Ember/gtk-3.0/controls/restore.svg`
- `branding/cinnamon/themes/KERNOVA-Ember/gtk-3.0/gtk-dark.css`
- `branding/cinnamon/themes/KERNOVA-Ember/gtk-3.0/gtk.css`
- `branding/cinnamon/themes/KERNOVA-Ember/index.theme`
- `branding/cinnamon/themes/KERNOVA-Ohrid/backgrounds/wallpaper.jpg`
- `branding/cinnamon/themes/KERNOVA-Ohrid/cinnamon/cinnamon.css`
- `branding/cinnamon/themes/KERNOVA-Ohrid/cinnamon/thumbnail.png`
- `branding/cinnamon/themes/KERNOVA-Ohrid/gtk-3.0/controls/close.svg`
- `branding/cinnamon/themes/KERNOVA-Ohrid/gtk-3.0/controls/maximize.svg`
- `branding/cinnamon/themes/KERNOVA-Ohrid/gtk-3.0/controls/minimize.svg`
- `branding/cinnamon/themes/KERNOVA-Ohrid/gtk-3.0/controls/restore.svg`
- `branding/cinnamon/themes/KERNOVA-Ohrid/gtk-3.0/gtk.css`
- `branding/cinnamon/themes/KERNOVA-Ohrid/index.theme`
- `branding/cinnamon/themes/KERNOVA-Paper/backgrounds/wallpaper.jpg`
- `branding/cinnamon/themes/KERNOVA-Paper/cinnamon/cinnamon.css`
- `branding/cinnamon/themes/KERNOVA-Paper/cinnamon/thumbnail.png`
- `branding/cinnamon/themes/KERNOVA-Paper/gtk-3.0/controls/close.svg`
- `branding/cinnamon/themes/KERNOVA-Paper/gtk-3.0/controls/maximize.svg`
- `branding/cinnamon/themes/KERNOVA-Paper/gtk-3.0/controls/minimize.svg`
- `branding/cinnamon/themes/KERNOVA-Paper/gtk-3.0/controls/restore.svg`
- `branding/cinnamon/themes/KERNOVA-Paper/gtk-3.0/gtk.css`
- `branding/cinnamon/themes/KERNOVA-Paper/index.theme`
- `config/profiles/installer/package-lists/cinnamon.list.chroot`
- `docs/evidence/cinnamon-0.1.33/Aurora.png`
- `docs/evidence/cinnamon-0.1.33/Carbon.png`
- `docs/evidence/cinnamon-0.1.33/Ember.png`
- `docs/evidence/cinnamon-0.1.33/Ohrid.png`
- `docs/evidence/cinnamon-0.1.33/Paper.png`
- `docs/evidence/cinnamon-0.1.33/verification.md`
- `docs/user-guide.md`
- `packages/debian/changelog`
- `packages/debian/control`
- `packages/debian/kernova-branding.install`
- `packages/debian/rules`
- `product.json`
- `scripts/build-packages`
- `scripts/validate-iso`
