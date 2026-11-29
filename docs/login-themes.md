# KERNOVA login themes

The `kernova-branding` package installs five themes for the Qt 6 SDDM greeter.
In Plasma, open **System Settings → Login Screen (SDDM)**, select a theme and
click **Apply**. An administrator can also set `Current` under `[Theme]` in a
local SDDM configuration drop-in. Installation leaves the theme selection to
the administrator.

| Reference | Theme | SDDM theme ID |
| --- | --- | --- |
| 01 | Aurora Glass | `kernova-aurora-glass` |
| 02 | Ohrid Dawn | `kernova-ohrid-dawn` |
| 03 | Carbon | `kernova-carbon` |
| 04 | Porcelain | `kernova-porcelain` |
| 05 | Orbit | `kernova-orbit` |

The clock uses local system time. The profile displays SDDM's remembered
account and its configured photo when available. **Switch User** lets you
choose a listed account, enter another username or select an installed
desktop session. Press **Enter**, the arrow, or **Sign in** to submit the
password to SDDM. **Sleep** is available when SDDM reports suspend support.

To preview an installed theme on Debian 13, run the command below with its
theme ID. In a source checkout, use the corresponding directory under
`branding/sddm`. Keep the sibling `kernova-common` directory in place.

```sh
sddm-greeter-qt6 --test-mode --theme /usr/share/sddm/themes/kernova-aurora-glass
```

The assets in `branding/sddm` are based on `KERNOVA-Welcome-Screens.zip`.
The built-in ImageGen tool was prompted to remove the mockup controls and
continue the covered aurora and mountain scene, carbon weave, porcelain
curves and Earth cloud cover. For Ohrid Dawn it removed the two status icons
from the cropped photograph. Aurora Glass, Ohrid Dawn and Orbit use avatar
crops from their references when the selected account has no photo.
Carbon uses Anton under the SIL Open Font License.

## Verification

On 29 November 2026, candidate 0.1.35 loaded all five staged theme entry
points on Windows 11 amd64 with PySide 6.8.2.1 and the Qt Quick software
renderer. The probe checked the reference resolution, 1366×768, 1920×1080,
1024×768 and 2560×1080. It exercised clock updates, button and keyboard
submission, failed sign-in and retry, account and session selection, manual
usernames and the SDDM suspend request using a test backend.

The local evidence is in `build/login-theme-qa` in `greeter-qt.log`,
`package-staging.log` and `theme-previews.jpg`. The Windows source run and
its baseline recorded the same desktop-startup and OBS-path test failures.
The Debian 13 upgrade test installed all five themes from the signed test
repository and loaded each with `sddm-greeter-qt6 --test-mode` under Xvfb.
PAM authentication and system suspend remain pending on an installed guest.
[Debian upgrade test](https://github.com/upnexlpd-blip/kernova-os/actions/runs/46272578236)
