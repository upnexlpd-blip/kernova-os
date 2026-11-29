# KERNOVA Modes v1 desktop verification

Tested the 0.1.34 preview packages on Debian 13 amd64 in a QEMU VM with
Plasma 6.3.6, KWin X11 6.3.6 and a 1440 × 900 virtual display. A separate
ordinary user ran the widget. The Debian builder installed the packages.

- Started Plasma with the settings from a new account's skeleton. The Modes
  button appeared on the bottom panel and opened the preset and saved-mode menu.
- Chose Kate on first use of Coding. Kate and Konsole opened side by side.
  Saved **KERNOVA Dev** using the actual review dialog, Carbon, the editor,
  terminal and `/home/modesqa/Projects/KernovaDev`. The preview included the
  two 720 × 856 logical frames and their workspace and output. [Save review](save-review.png)
- Selected Gaming. Ember applied, the notification server reported inhibited,
  and the missing Steam dialog offered installed applications. Selected
  Gwenview and observed its window open.
- Selected KERNOVA Dev. The global theme and color scheme returned to Carbon.
  Kate displayed the project. The Konsole shell's `/proc/<pid>/cwd` resolved
  to the exact project directory. The original home-folder Kate and Konsole
  and the unrelated Gwenview window stayed open. Selecting KERNOVA Dev again
  retained project Kate PID 138465 and project Konsole PID 138496. The window
  IDs also stayed identical. [Active mode and restored desktop](kernova-dev.png)
- Leaving Gaming cleared its notification inhibition. Repeated the round trip
  with an independent `kde-inhibit --notifications` request already active.
  The notification server still reported inhibited after leaving Gaming.
- Installed OBS Studio in the guest and selected Studio. Aurora applied,
  Dolphin displayed Videos, and OBS opened its first-run configuration wizard
  with Start Recording and Start Streaming available and both timers at zero.
- Submitted a placement with an absent HDMI output name to the installed KWin
  bridge. KWin placed the test window on the available screen at the requested
  512 × 400 geometry. This used a simulated missing output on a single display.
