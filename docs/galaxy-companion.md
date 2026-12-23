# Galaxy Companion on the S9+

Galaxy Companion is the port's GNOME settings app. The X910 release ships
version 1.0.0, which only knows the X910 (`gts9uwifi`) and the Galaxy S9+
phone. On the S9+ tablet it fell back to the generic profile: Home,
Haptics and Fingerprint only, with no dual boot.

The S9+ build carries Galaxy Companion from the `gts9p` branch of
`external/galaxy-companion`. `build-ubuntu-bundle.sh` overlays its
committed `usr/` tree onto the release's identical 1.0.0 package and
records the commit in `/usr/lib/gts9p-port.json` (`galaxy_companion_commit`).

## The S9+ profile

`usr/share/galaxy-companion/devices/gts9pwifi.json`, matched on
`samsung,gts9pwifi`:

| Feature | What it drives on the S9+ |
|---|---|
| `spen`, `spen-dock` | The W90xx digitizer and its dock attributes (`pen_docked`, `pen_orientation`, `pen_charging`), the same driver as the X910 |
| `spen-remote` | Bluetooth LE pairing of the S Pen while docked, air actions, pointer mode and pen battery. Untested on the S9+ |
| `haptics` | `gpio-vibrator` (GPIO18), fixed intensity |
| `fingerprint` | fprintd enrolment page (the EL721 reader) |
| `flashlight` | The port's own `gts9u-flashlight` helper and Quick Settings tile |
| `dual-boot` | `boot`, `init_boot`, `vendor_boot`, `dtbo` (the same sizes and `sda21/22/24/30` as the X910), root `linuxroot`, Android device `gts9pwifi`, sets in `/var/lib/gts9u-boot-sets` where the installer saved them |
| `battery` | Battery page from `sm5714-battery` and `sm5714-usb` |
| `charge-limit` | `threshold` method: `charge_control_end_threshold` and `start = end - 5`. Levels 50-95 % |
| `fast-charge` | `/sys/module/sm5440_direct/parameters/fast_charge` |

Left out: `keyboard-cover` (the S9+ pogo controller is disabled) and
`updates` (no published S9+ releases).

## What changed in Galaxy Companion

Changes on the `gts9p` branch include:

1. **Charge limit:** the thresholds are written only when they change. The
   service runs every minute, and identical writes made sm5714 re-evaluate
   and send a uevent each time.
2. **Fast charging:** new profile features `battery` and `fast-charge`. The
   root helper `galaxy-companion-charge-limit fast-charge on|off` saves the
   choice in `/var/lib/galaxy-companion/fast-charge.json`. The service
   writes it back at boot. Until the switch is used, the driver's default
   (on) stays.
3. **Battery page:**
   - Header: level, status and time left (from UPower).
   - Charging: charger type and negotiated V/A/W, battery power, and the
     fast-charging switch with "In use".
   - Battery protection: the charge limit.
   - Details: voltages, currents, temperature, design capacity and
     thresholds. They refresh every 2 s while the page is shown.
4. **S Pen page:**
   - Information: pen model, dock state, charging, orientation, Bluetooth,
     pen battery, pressure levels, tilt, digitizer grid and module version.
   - "Try the S Pen": a drawing box that shows live pressure, tilt and
     button state.
5. **The S9+ profile**, with tests and documentation.
6. **Deep sleep switch** (Developer → Sleep, profile feature `sleep-mode`,
   S9+ only): the S9+ uses light sleep. The switch lets deep sleep be used
   for debugging. The root helper `galaxy-companion-sleep-mode set
   light|deep` creates or removes `/var/lib/ubuntu-gts9u/allow-deep-sleep`
   and switches `/sys/power/mem_sleep` at once. See [sleep.md](sleep.md).

Port side: `sm5440_direct` gains the read-only `active` parameter (Y while
PPS direct charging runs). The Battery page uses it to show "Fast charging"
only when direct charging is actually running.

## Dual boot

The Linux side switches through Galaxy Companion's Dualboot page (or its
Quick Settings button). Android needs the **Dualboot** app, which carries
the same profiles. The published 1.0.0 APK does not have the S9+ profile,
so the app is built from this branch:

```sh
D=~/Code/port/work/android-tools   # Gradle 8.10.2 and SDK platform 35, fetched there
cd external/galaxy-companion/android/dualboot
ANDROID_HOME=$D/sdk GRADLE_USER_HOME=$D/gradle-home \
  $D/gradle-8.10.2/bin/gradle --no-daemon assembleDebug testDebugUnitTest
# app/build/outputs/apk/debug/app-debug.apk
```

It is a debug build, signed with this PC's debug key. It cannot update a
release build of the app, or be updated by one, without uninstalling first.

On Android the app needs root (Magisk) and `magiskboot`, which Magisk
provides, to confirm that the boot partition holds the running Android
kernel before it saves Android's set.

## Sensors page

Feature `sensors` (S9+ profile). `galaxy_companion/sensors.py` runs one
`ssccli --sensor <name>` process per sensor (compass, accelerometer,
gyroscope, magnetometer) while the page is shown and parses its measurement lines;
a stream that a suspend ends is restarted after 3 s. Screen orientation and
ambient light come from iio-sensor-proxy (`net.hadess.SensorProxy`), the
source GNOME itself uses. `sensors_page.py` draws the compass rose (it
turns so its N points to magnetic north; the marker at the top is the
tablet's top edge) and refreshes labels at 5 Hz and the dial at 10 Hz.
The gyroscope row shows X/Y/Z and the rotation speed in °/s (ssccli prints
"m/s", but the SSC reports rad/s, which the page converts); iio-sensor-proxy
has no gyroscope interface, so nothing else on the desktop reads it. The
light row reads "Not available" when iio-sensor-proxy has no light sensor. Tests: `scripts/test-sensors.py` (parsing, compass points, the
stream runner with a fake command, the profile).
