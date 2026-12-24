# Fedora for the Samsung Galaxy Tab S9+ Wi-Fi

![A galaxy tab s9+ running fedora](docs/tablet.jpg)

Fedora 45 arm64 for the Samsung Galaxy Tab S9+ Wi-Fi (`SM-X810`,
`gts9pwifi`), with GNOME 51 on Wayland and a mainline Linux 7.2.9 kernel.
It installs on the whole tablet or beside Android, and updates through dnf
like any Fedora system.

> [!warning]
> As you can see, this project is mostly AI generated, I do test stuff myself though and I use this as a daily driver so I try to ensure stuff works. I do read most of the code. Dont trust this if you really need your tablet to work perfectly, there will be plenty of bugs.

## Hardware compatibility

| Component                                                         | Status | Summary                                                                                     |
| ----------------------------------------------------------------- | -----: | ------------------------------------------------------------------------------------------- |
| Display                                                           |      ✅ | 120 Hz at 2800×1752, brightness, Night Light                                                |
| Desktop                                                           |      ✅ | GNOME 51, Wayland, GDM and the first-run setup                                              |
| GPU                                                               |      ✅ | Adreno 740 hardware acceleration (Mesa, Vulkan through Turnip)                              |
| Touchscreen                                                       |      ✅ | Multitouch                                                                                  |
| S Pen                                                             |      ✅ | Hover, pressure, tilt, charging, pairing, and air gestures all work                         |
| [Galaxy Companion](https://github.com/kat1ewolf/galaxy-companion) |      ✅ | Device settings and dual boot                                                               |
| Power and volume buttons                                          |      ✅ | Power, wake and volume                                                                      |
| Keyboard cover                                                    |      ✅ | EF-DX810: typing, Fn keys and the lid; the other S9+ covers untested                        |
| Wi-Fi                                                             |      ✅ | QCA6490, ath11k, with Samsung's MAC address                                                 |
| Bluetooth                                                         |      ✅ | Pairing, audio and the S Pen                                                                |
| Speakers                                                          |      ✅ | Tuned, with an equalizer; the amplifiers' protection runs with the tablet's own calibration |
| Microphones                                                       |      ✅ | Built-in microphones                                                                        |
| USB-C and Bluetooth audio                                         |      ✅ | Wired headphones and Bluetooth speakers                                                     |
| Vibration                                                         |      ✅ | On-screen keyboard and notifications                                                        |
| Cameras                                                           |      ✅ | Front, rear and ultra-wide, with autofocus, lens correction and noise reduction             |
| Flashlight                                                        |      ✅ | Quick Settings toggle                                                                       |
| Fingerprint reader                                                |      ✅ | Login, unlock, enrolment and recognition                                                    |
| Rotation and ambient light                                        |      ✅ | Auto-rotate and automatic brightness                                                        |
| Compass, magnetometer                                             |      ✅ | Read by the sensor stack                                                                    |
| Battery                                                           |      ✅ | Percentage, charge limit and live readings in Galaxy Companion                              |
| Charging                                                          |     🟡 | USB-PD up to 15 W with most chargers; PPS fast charging only partly working                 |
| Power modes                                                       |     🟡 | Power Saver, Balanced and Performance                                                       |
| Suspend / resume                                                  |      ✅ | Works as well as it probably will get                                                       |
| USB host                                                          |      ✅ | Keyboards, mice and storage                                                                 |
| USB-C DisplayPort                                                 |      ✅ | External displays; audio over DisplayPort untested                                          |
| microSD                                                           |      ✅ | Works as expected, mounts as a volume                                                       |
| NPU, virtual machines                                             |     🟡 | The NPU's DSP starts on demand; nothing uses it yet. Virtual machines untested              |
| GPS                                                               |      ✅ | Works in linux apps and android apps                                                        |

✅ working on the physical tablet · 🟡 partly working or still being
validated · ❌ unavailable · ❓ not tested

The full picture, with evidence and limits for every component:
[hardware-status.md](docs/hardware-status.md).

## Galaxy Companion

![The home page of galaxy companion](docs/companion.png)

[Galaxy Companion](https://github.com/kat1ewolf/galaxy-companion) is the
tablet's settings app:

- **S Pen:** pairing, button actions, air gestures and air-pointer mouse mode;
- **Sound & vibration:** a speaker equalizer with presets, and notification
  vibration;
- **Fingerprint:** enrolment with progress, deletion and recognition tests,
  using the same fingerprints as GNOME Settings and the login screen;
- **Battery:** live readings, a charge limit and the fast-charging switch;
- **Dual boot:** restart into Android, Recovery or Download Mode, with an
  optional Quick Settings tile;
- **Sensors**, **GNOME** integration (shell extensions, on-screen keyboard
  vibration) and **Developer** options (adb over USB and Wi-Fi, sleep mode,
  speaker protection status).

## Installation

These steps install a prebuilt image from the
[latest release](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus/releases/latest).
To build one yourself, see [Building from scratch](docs/building.md).

> [!WARNING]
> **Everything Android keeps in `userdata` is erased**: its apps, its
> settings and its files. Android's system itself is not touched. Back up
> anything you want to keep first. As always: I'm not responsible for bricked
> devices, missing recovery partitions, nuclear wars or you getting fired
> because you forgot to boot back into Android for the alarm.

You can put Fedora on the whole tablet, or beside Android (dual boot). Both
use the same installation ZIP; dual boot first splits the storage.

### Before you start

1. **An unlocked bootloader.** One UI 8 and later remove the *OEM unlocking*
   switch, so unlock while still on One UI 7 or earlier and only then update.
   The port boots with the One UI 7 and One UI 6.1.1 bootloaders.
   The *OEM unlocking* switch alone does not unlock it: Download Mode must
   show `OEM LOCK : OFF (U)`. With `ON (U)` the bootloader is still locked
   and flashing TWRP fails with `Custom Binary(recovery) Blocked By OEM
   Lock`; a long press on Volume Up in Download Mode (device unlock mode)
   unlocks it and erases the tablet.
   With a screen lock set, the Download Mode key combination stops at a teal
   *Reboot Device - D2* screen that never shows up over USB: remove the
   screen lock first.
2. **Root with Magisk**, only for dual boot.
3. From the [latest release](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus/releases/latest),
   download:
   - `fedora-45-sm-x810-<version>.zip`, the installation ZIP;
   - `vbmeta-disabled-gts9p.tar`, an empty vbmeta that turns off Android
     Verified Boot;
   - for dual boot only: `split-ufs-sm-x810-android50.zip`,
     `gts9p-keep-twrp.zip` (a Magisk module) and the
     [Galaxy Companion Dualboot APK](https://github.com/kat1ewolf/galaxy-companion/releases/latest).
4. **TWRP for the S9+** (`gts9p`): the `TWRP-gts9p-V2` release of
   [rainbowdashh's device tree](https://github.com/rainbowdashh/android_device_samsung_gts9p/releases),
   as an Odin tar for the AP slot.
5. **Save this tablet's fingerprint data** (recommended). The fingerprint
   reader works best with this tablet's own `egoptbds.dat`, which One UI
   keeps in its encrypted data. Installing Fedora erases that data, and
   Fedora then uses a generic copy from another S9+. To keep yours:
   1. In One UI, with Magisk installed, install the
      [Galaxy Companion Dualboot APK](https://github.com/kat1ewolf/galaxy-companion/releases/latest)
      and grant it root. It works even before Fedora is installed.
   2. Under **Fingerprint**, tap **Copy to internal storage**. If it says the
      file isn't found, register a fingerprint in One UI's settings first.
   3. Copy `egoptbds.dat` from the top of the internal storage to your
      computer (USB file transfer, or `adb pull /sdcard/egoptbds.dat`).
      Keep the name `egoptbds.dat`.

   After installing, open Galaxy Companion → **Fingerprint**, tap **Choose
   file…** and pick the saved file. With dual boot you can skip this: the
   Dualboot app copies Android's file to Fedora by itself the first time it
   runs after Fedora is installed, and Fedora uses it from its next start.

### Flash TWRP and vbmeta

1. Power off. Hold **Volume Up + Volume Down** and plug in the USB cable;
   press Volume Up to enter Download Mode.
2. Flash the TWRP tar in the **AP** slot with Odin (auto-reboot off), or
   `heimdall flash --RECOVERY recovery.img` on Linux or macOS.
3. Return to Download Mode and flash `vbmeta-disabled-gts9p.tar` in **AP**
   the same way.

   With Heimdall both fit in one session, using `vbmeta.img` from the tar
   (`tar -xf vbmeta-disabled-gts9p.tar`):
   `heimdall flash --RECOVERY TWRP-gts9p-V2.img --VBMETA vbmeta.img --no-reboot`.
   On macOS, Homebrew's Heimdall cask is disabled, but
   [grimler's Heimdall](https://git.sr.ht/~grimler/Heimdall) 2.2.2 builds
   from source on Apple Silicon (`cmake -DDISABLE_FRONTEND=true`, libusb from
   Homebrew) and runs without sudo. ADB sideload from macOS works for the
   split and installation ZIPs.
4. Leave Download Mode with **Volume Down + Power** until the screen goes
   dark, then at once **Volume Up + Power** to start TWRP.

**Don't let One UI start before TWRP has.** One UI writes its own recovery
back over TWRP at every boot. If that happens, flash TWRP again (vbmeta
doesn't need it). For dual boot, the Magisk module below stops it.

### Fedora on the whole tablet

1. In TWRP, flash the installation ZIP from a microSD card, a USB stick or
   with ADB sideload (Advanced → ADB Sideload, then
   `adb sideload fedora-45-sm-x810-<version>.zip`). **Don't flash it from
   internal storage**: that is what it erases.
2. Reboot.

### Fedora beside Android

The split gives Android 50 % of the storage and Fedora the rest.

1. In TWRP, flash `split-ufs-sm-x810-android50.zip`. It shortens Android's
   `userdata`, creates `linuxroot` after it, and recreates Android's data so
   Android can make fresh encryption keys.
2. Reboot to recovery (Reboot → Recovery).
3. Wipe → **Format Data**.
4. Flash the installation ZIP (as above, not from internal storage).
5. Reboot. Fedora starts.

Android starts fresh the next time you switch to it. Set it up, install the
Magisk app again, then:

- install `gts9p-keep-twrp.zip` from Magisk → Modules → Install from
  storage, so that One UI stops replacing TWRP;
- install the Galaxy Companion Dualboot APK and grant it root. It also
  copies this tablet's fingerprint data to Fedora once (see its
  **Fingerprint** section). Formatting Android's data removes the file, so
  register a fingerprint in One UI first, or choose the file you saved in
  Galaxy Companion → Fingerprint.

### The first boot

The first boot labels every file for SELinux and restarts once by itself.
Then GNOME's setup asks for the language, Wi-Fi and your account. The S Pen
and the on-screen keyboard work from the start.

### Switching systems

- **From Fedora:** the Dual boot tile in Quick Settings, or Galaxy Companion
  → Dualboot. *Restart now* switches at once; *On next restart* switches the
  next time you restart. The same page restarts into Recovery or Download
  Mode.
- **From Android:** open the Galaxy Companion Dualboot app and choose
  **Restart** for Fedora, or use its quick-settings tile.

## Updating

Everything updates with dnf, Fedora's packages and the port's alike:

```sh
sudo dnf upgrade
```

GNOME Software shows the same updates. The port's own packages (the kernel,
device files, Galaxy Companion, and the port's builds of libcamera, fprintd
and a few others) come from its signed repository,
[gts9p-fedora-packages](https://kat1ewolf.github.io/gts9p-fedora-packages/),
which the image already has. dnf checks every package against the port's key,
and a kernel update writes the boot partitions by itself, with a backup. Your
files and settings stay. If an update misbehaves,
`sudo dnf downgrade <package>` goes back to the previous build.

Flashing a new installation ZIP **erases Fedora**. Use it only for a clean
installation.

## Known issues

- **Battery while asleep:** suspend works, but the tablet uses about ten
  times more power asleep than Android does ([sleep.md](docs/sleep.md)).
- **Keyboard cover:** the EF-DX810 works on a second unit (typing, Fn keys,
  closing the cover). The EF-DX815/820/825 and their touchpads are untested
  here; reports welcome.
- **Rare shutdown in sleep:** once (2026-12-15) the tablet switched itself
  off while asleep on a charger and had to be powered on again. It has not
  happened again in 25 test sleeps on battery and on the charger or in a
  90-minute charging sleep, and no log survives it, so the cause is not
  known yet ([porting log](docs/porting-log.md)).
- **Charging:** about 15 W with most chargers; PPS "super fast" charging
  only partly works.
- **Speakers:** GNOME lists the raw speakers as "Built-in speakers (4x
  CS35L45)" next to the tuned "Speakers". Keep "Speakers" selected: the
  other skips the tuning.
- **Gyroscope:** read by the sensor stack but not passed on to applications.
- **GNOME Camera** sometimes freezes on the last frame; close and reopen it.
- **Fingerprint on other units** is unconfirmed: if it fails on yours,
  please open an issue.
- There are a lot of other issues as this is heavily WIP, so I'll list them
  here as they come up.

## Documentation

| Document | Contents |
|---|---|
| [Hardware status](docs/hardware-status.md) | Evidence, limitations and pending tests for every component |
| [Building from scratch](docs/building.md) | Building the installation image yourself, from the sources and your tablet's firmware |
| [Publishing packages](docs/publishing.md) | How the port's RPMs are signed and published to the dnf repository |
| [TWRP and vbmeta](docs/flashing.md) | The recovery and vbmeta files, and keeping TWRP |
| [Galaxy Companion](docs/galaxy-companion.md) | The settings app, its own repository pinned here as `external/galaxy-companion` |
| [Sleep](docs/sleep.md) | Suspend, wake and battery drain while asleep |
| [Wi-Fi](docs/wifi.md) | How the QCA6490 was brought up |
| [Hardware differences](docs/hardware-delta.md) | Where the S9+ differs from the tablet the port started from |
| [Development notes](docs/development-notes.md) | Durable technical conclusions and rejected approaches |
| [Porting log](docs/porting-log.md) | Chronological engineering history |

## Repository layout

```text
kernel/       Device tree, drivers, patches and kernel configuration
packages/     RPM specs for the port's packages
packaging/    Files the packages install: services, helpers, configuration
rootfs/       The Fedora image definition
boot/         Boot images and the initramfs
external/     Galaxy Companion submodule, including the Android Dualboot app
configs/      Boot configuration and the TWRP installers
scripts/      Build, publishing and validation tools
docs/         Documentation and engineering history
work/         Scratch space for builds; not versioned
```

## Firmware and licensing

Proprietary Samsung and Qualcomm firmware is not stored in Git. Build helpers
stage it from the tablet or official Samsung firmware and verify pinned
checksums. Each tablet's own calibration data never leaves it.

The project default license is MIT; per-file SPDX headers take precedence.
Kernel code and patches remain GPL-2.0-only, and the device tree remains
BSD-3-Clause. Imported sources are listed in
[kernel/PROVENANCE.md](kernel/PROVENANCE.md).

Contributions must be reproducible in the repository and validated on physical
hardware before a component is marked as working.

## Credits

- The cover keyboard support borrows from the
  [x810-fedroid](https://github.com/iamSlightlyWind/x810-fedroid) Fedora port
  for the Galaxy Tab S9+.
- This project wouldn't have been possible without
  [agcarbajo's](https://github.com/agcarbajo)
  [Ubuntu port to the Galaxy Tab S9 Ultra](https://github.com/agcarbajo/ubuntu-galaxy-tab-s9-ultra),
  which this port started from.
- The air-pointer concept is inspired by
  [PenMouse S](https://github.com/jojczak/PenMouseS) by
  [Jakub J](https://github.com/jojczak).
