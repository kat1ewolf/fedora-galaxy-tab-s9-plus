# Changelog

Fedora 45 with GNOME for the Galaxy Tab S9+ Wi-Fi (SM-X810).

## v1.2.0

Everything since v1.1.0 (2026-12-15). Installed systems get it as a normal
`dnf` update; the new image includes it.

### New

- **GPS**, in Linux apps (through GeoClue) and in Android apps.
- **Stay connected to Wi-Fi while asleep** (Galaxy Companion > Battery, off
  by default): the tablet keeps its Wi-Fi connection in sleep, still reaches
  its deepest power state, and wakes for a magic packet or an incoming
  connection (SSH, for example), then sleeps again. If the connection is lost
  during sleep, Wi-Fi comes back by itself.
- **Real refresh rates**: 120, 60, 30, 24 and 10 Hz switch without the screen
  going black. 60 and 30 Hz use the panel's own 60 Hz mode (about 0.6 W less
  than 120 Hz on a still screen) from medium brightness up.
- **Lower the refresh rate when idle** (Galaxy Companion > GNOME, off by
  default): 30 Hz five seconds after the last input, back at once on the next
  touch. Videos and other apps that keep the screen awake are left alone.
- **Increased touch sensitivity** (Galaxy Companion > System), Android's
  glove mode, for use with a screen protector.
- **Gyroscope** on Galaxy Companion's Sensors page.
- **This tablet's own fingerprint data.** Fedora ships generic fingerprint
  data from another S9+. Galaxy Companion's Fingerprint page now warns while
  it is in use and lets you choose this tablet's `egoptbds.dat`. With dual
  boot, the Dualboot app copies Android's file to Fedora by itself (once,
  or again on request). It can also copy the file to internal storage, so
  you can keep it before replacing Android: see the installation steps in
  the README.
- **Bug reports** (Galaxy Companion > Developer): choose the areas (Wi-Fi,
  Bluetooth and S Pen, booting and dual boot, fingerprint, audio, USB, sleep,
  screen and touch, sensors, battery, temperatures, cameras, keyboard cover,
  Galaxy Companion, the full journal) and get one zip in your home folder.
  Wi-Fi network names, hardware addresses, public IP addresses, your user
  name and the tablet's serial number are replaced before anything is
  saved. Check the zip before sharing it.
- **Developer page**: the panel's current refresh rate, and fingerprint data
  options (hide the warning, go back to the generic file).

### Better battery life

- The display pipeline drops its bandwidth and clocks while the screen is
  static, and the touchscreen goes into its low-power mode while the display
  is off.
- Fewer background wakeups from Galaxy Companion, the fingerprint overlay,
  TouchUp and adbd (adbd is frozen while no computer is attached).
- The compute DSP stops before sleep and starts again on demand.
- Wi-Fi power saving now waits 500 ms after traffic before sleeping the
  radio: much lower latency (about 36 ms instead of 170 ms) for about 20 mW.

### Fixed

- Audio after sleep (the microphone macro's power management) and a 5 s
  audio stall at boot.
- Sensors and GPS after starting from the charging screen.
- Bluetooth's address when it doesn't take the first time, and a
  controller that stops answering.
- The cameras when WirePlumber lists them late; Android apps get vibration,
  location and the cameras.
- adbd after a USB reconnect; the fingerprint reader after a sleep that left
  it open.
- Common USB keyboards, mice and touchpads work without loading modules.
- S Pen tilt and hover distance.
- The Dualboot app no longer stays on "Checking…" when the root manager
  never answers.

### Known issues

- When the tablet and a Mac are both able to be either side, which one
  becomes the USB host is random (issue #7).
- Wi-Fi in sleep is off by default while it gets more testing.
- 60 and 30 Hz stay on the 120 Hz mode at low brightness (with the 60 Hz
  mode the screen turns slightly cyan there).
- The new Galaxy Companion and Dualboot texts are translated into Spanish,
  French, German, Italian and Portuguese; a few older ones are English only.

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
