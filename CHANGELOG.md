# Changelog

Fedora 45 with GNOME for the Galaxy Tab S9+ Wi-Fi (SM-X810).

## v1.1.0

Everything since v1.0.0 (2026-12-06). Installed systems get it as a normal
`dnf` update; the new image includes it.

### New

- **Android apps** (Galaxy Companion > Subsystems): Android apps in their own
  windows through Droidloom, with an Android apps page, an APK installer
  (open an `.apk` file) and an option for Google services. Starting Android
  at login and Android alarms waking the tablet are separate switches, both
  off by default.
- **x86 programs** (Galaxy Companion > Subsystems): run x86 Linux programs
  with FEX.
- **File transfer over USB (MTP)**: connect the tablet to a computer and it
  shows your home folder, as an Android phone does. The tablet first asks
  "Allow access to tablet data?"; until you allow it, the computer sees the
  tablet but no files. Works at the same time as USB debugging, with both
  prompts. Tested with KDE on Linux.
- **USB data switch** (Galaxy Companion > System): turn data over the USB-C
  port off: no file access, no USB debugging and no USB devices. Charging
  keeps working. It only applies while Fedora runs, so booting and Android
  are never affected.
- **Button actions** (Galaxy Companion > System, formerly the Flashlight
  page): a double press and a press-and-hold action for the power, volume up
  and volume down buttons, from the same list as the S Pen's air actions.
  "Do nothing" leaves a button exactly as it was.
- **A USB keyboard wakes the tablet** with a key press.
- **Double tap to wake** (Galaxy Companion > Battery, off by default).
- **SAMSUNG Galaxy logo on the boot screen**, read from the tablet's own
  bootloader (it is not shipped). Press volume up during boot to see the boot
  log.
- **TouchUp** is now a built-in GNOME extension, on by default: touch
  gestures, an Android-style navigation bar and on-screen keyboard
  improvements. It can be turned off in Galaxy Companion's GNOME page.
- **Factory reset** on the Dualboot page (tested in a container only).
- **Cover keyboard** support for the S9+ (untested: no cover to try).
- **S Pen** re-pairs by itself as soon as the pen rejects its key.
- **Dualboot app for Android** updates from this project's own releases.

### Better

- **Waking from sleep is much faster.** Wi-Fi's firmware now starts in the
  background after the wake instead of holding it up (about 1.5 s), and the
  rear camera's focus motor no longer has to move its lens at every sleep and
  wake. Wi-Fi reconnects as quickly as before.
- **Less battery drain with the screen off while awake.** The cameras, audio,
  DisplayPort and display stop holding power when idle; the fingerprint
  overlay stops checking 20 times a second while the screen is off; Galaxy
  Companion no longer writes a setting every second.
- **USB devices keep working after sleep** (they used to need replugging).
- The rear camera's focus motor is only powered while the camera is in use.

### Fixed

- The panel's cold-boot recovery waits for Wi-Fi before taking it down, so
  Wi-Fi comes back.

### Changed

- The debug serial console (which needs a special cable) is no longer on the
  kernel command line: it kept the chip from idling.
- The Flashlight page in Galaxy Companion is now called System.

### Known issues

- Wi-Fi does not stay connected while asleep; it reconnects after each wake.
- USB devices attached during sleep may reconnect at wake, which can add
  about a second and a half with a hub.
- Rarely (once in 40 boots), the boot stops at the splash screen during the
  panel recovery. Pressing the power button may wake it; otherwise hold the
  power button to restart.
- With a double-press action set, a single press of that button acts after
  about 0.3 s; with a hold action on a volume button, holding it no longer
  repeats.
- File transfer was tested with KDE on Linux only; Windows and macOS are
  untested. The new Galaxy Companion texts are English only for now.
