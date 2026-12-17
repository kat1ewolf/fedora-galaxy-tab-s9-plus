# S9+ development notes

Durable conclusions from the SM-X810 port, the working environment, and the
things **not to repeat**. It is the S9+ counterpart of
[`reference/development-notes.md`](reference/development-notes.md), which still applies to
this board in everything that is not listed here. The chronological record
is [porting-log.md](porting-log.md); the current state is
[hardware-status.md](hardware-status.md).

Start here when continuing the port in a new session: read this file,
`README.md` in this folder, `hardware-status.md`, the last few entries of
`porting-log.md`, and the repository's `AGENTS.md`.

## Working agreement with the owner

- The owner tests every build on the tablet and reports back. When a step
  needs the tablet, **stop and ask**, listing exactly what to run, what to
  look at, how to recover, and which log to send. Do not guess at physical
  results.
- `AGENTS.md` applies: explicit permission before anything writes a
  partition or reboots the tablet. Switching systems from Linux writes the
  four boot partitions, so it is announced before the owner tries it.
- The owner sets the order of work and decides what is deferred. The current
  deferred list is at the end of hardware-status.md.
- Commits go on `gts9p-port` (this repository) and `gts9p`
  (`external/galaxy-companion`), many small ones, with the
  `Co-Authored-By: Claude …` trailer. **Nothing is pushed.**
- Privacy:
  - `~/Code/port/device-info/backup/` is the owner's EFS/persist/param
    backup. It is **never read, copied or shared**. `device-info/info/` may
    be read.
  - The device serial, the panel cell id, the owner's account and e-mail,
    and the Wi-Fi country do not go into the repository, the docs or any
    external request. The Wi-Fi country lives in `/etc/gts9p/wifi-country`
    on the tablet.
  - The S9+ image carries the tablet's own firmware and calibration
    (ADSP/CDSP, GPU zap, WLAN, speaker tuning, fingerprint, SPSS). It stays
    on the owner's PC and is never published.
- TWRP mounts of tablet partitions are **read-only** (`mount -o ro`, and
  `noload` for ext4), even just to copy a journal.

## Workspace

Everything sits under `~/Code/port/` on the owner's CachyOS (Arch) PC. The
build runs natively, not in WSL as the Ultra's AGENTS.md describes.

| Path | Contents |
|---|---|
| `ubuntu-galaxy-tab-s9-ultra/` | This repository, branch `gts9p-port` |
| `ubuntu-galaxy-tab-s9-ultra/external/galaxy-companion/` | Submodule, local branch `gts9p` on top of release 1.0.0 (`cbf80fd`) |
| `ubuntu-26.04-sm-x910-v2.0.0.zip`, `work/ultra-release/` | The X910 v2.0.0 release that the S9+ image is built from, and its extracted copy |
| `SM-X810_…_fac.zip`, `work/stock/` | One UI 8 stock firmware `X810XXS6EZI2`, **analysis only** (anti-rollback, see below) |
| `TWRP-gts9p-V2.img`, `flash/` | TWRP and the empty vbmeta, as Odin tars, with `SHA256SUMS` |
| `android-boot-set/` | The verified backup of One UI's boot set, for `twrp-boot-set.sh flash` |
| `device-info/info/` | What `collect-device-info.sh` read from the tablet, including `info/firmware/*.tar` (the tablet's own firmware, used by the bundle) |
| `diag-logs/` | Logs from the owner's tablet that carry per-unit identifiers (kept out of the repo) |
| `android_device_samsung_gts9p/`, `android_device_samsung_gts9u/`, `android_kernel_samsung_sm8550-q5q/` | Reference trees (TWRP device trees, Samsung GKI kernel without vendor drivers) |
| `postmarketos-galaxy-tab-s9-ultra/` | The postmarketOS reference port, read-only |
| `work/build/linux-mainline/` | Kernel source, pinned v7.2.9 (`5fce161649b4`) |
| `work/build/out/` | Build outputs (below) |
| `work/android-tools/` | Gradle 8.10.2, Android SDK platform 35 / build-tools 35, for the Dualboot APK |
| `work/logs/` | Build logs (`kernel-build-N.log`, `gts9p-ubuntu-N.log`, `libfprint-build.log`, `dualboot-apk-build.log`) |

## Builds

The order matters: the kernel first, then (when it changed) libfprint, then
the bundle. Each build writes a numbered log in `work/logs/`.

```sh
cd ~/Code/port/ubuntu-galaxy-tab-s9-ultra

# 1. Kernel, modules and both DTBs (X910 DTB must stay byte-identical to the release)
UBUNTU_WORKDIR=$HOME/Code/port/work/build \
KERNEL_SRC=$HOME/Code/port/work/build/linux-mainline \
BUILD_WIFI_MODULES=1 bash scripts/build-mainline-kernel.sh

# 2. Only when libfprint's el721 driver changed. It builds in a chroot, so it
#    runs as root; without UBUNTU_WORKDIR it defaults to /root/ubuntu-gts9u.
sudo UBUNTU_WORKDIR=$HOME/Code/port/work/build \
  bash scripts/build-libfprint-el721.sh   # -> work/build/out/packages/

# 3. Boot set, rootfs, full/split/update ZIPs
LIBFPRINT_DEB=$(ls ~/Code/port/work/build/out/packages/libfprint-2-2_*gts9p1_arm64.deb) \
  bash scripts/gts9p/build-ubuntu-bundle.sh
```

Output in `work/build/out/gts9p-ubuntu/`:

| File | Use |
|---|---|
| `ubuntu-26.04-sm-x810-dev-update-<commit>.zip` | **The usual deliverable.** The boot set plus an overlay of every file the S9+ patch changes; keeps the account and data. Named after this repository's HEAD |
| `ubuntu-26.04-sm-x810-dev.zip` | Full install into `linuxroot` (erases Ubuntu) |
| `split-ufs-sm-x810-android50.zip` | The one-time UFS split (erases Android's data) |
| `bundle/`, `rootfs.img`, `overlay/`, `SHA256SUMS` | The pieces |

Things the bundle checks or enforces, and why:

- The X910 release's hashes, and `flash/vbmeta.img` against `flash/SHA256SUMS`.
- `init_boot.img` must be byte-identical in payload to the release (only the
  avbtool version string differs).
- Galaxy Companion is overlaid from the submodule's **committed** tree
  (`git archive HEAD`). Uncommitted changes under
  `packaging/galaxy-companion/usr` stop the build. Commit in the submodule
  first, then move the pointer here.
- File modes for the Companion overlay are set explicitly (libexec and the
  two `usr/bin` programs 0755, the rest 0644), because git keeps most of
  its helpers at 0644 and only the Debian package build fixes that.
- `patch-release-rootfs.py` reads every file back from the image and runs
  `e2fsck -fn`. A non-zero result fails the build.
- `/usr/lib/gts9p-port.json` on the tablet records the base image, this
  repository's commit, the Galaxy Companion commit and the boot image hash:
  check it first when a report does not match expectations.

Delivery to the tablet is always by TWRP sideload:
Advanced → ADB Sideload, then `adb sideload <zip>`.

### Galaxy Companion

Changes go into the submodule on its `gts9p` branch, never edited from this
repository's side, as AGENTS.md says. The tests run headless against a
Broadway GDK backend:

- Python deps (dbus-python, markdown-it-py) in a private `PYTHONPATH`.
- A `broadwayd :5` and `GDK_BACKEND=broadway`, `DISPLAY=:broadway`.
- From the submodule root: `python3 scripts/test-*.py`.

Four suites fail on this host, and fail identically on the untouched
1.0.0: `test-companion-fingerprint` (the fprintd fixture does not start),
`test-system-update-ui`, `test-update-notifications-ui` and
`test-update-readiness` (no `dpkg`). Treat a new failure elsewhere as real.
Those tests start private dbus-daemons. Kill them afterwards **by PID**
(see "Host traps").

The Dualboot Android app (`android/dualboot`):

```sh
D=~/Code/port/work/android-tools
cd external/galaxy-companion/android/dualboot
ANDROID_HOME=$D/sdk GRADLE_USER_HOME=$D/gradle-home \
  $D/gradle-8.10.2/bin/gradle --no-daemon assembleDebug testDebugUnitTest
```

It is debug-signed with this PC's key, so it cannot replace a release build
of the app, or be replaced by one, without an uninstall. The current copy is
`work/build/out/gts9p-ubuntu-extra/galaxy-companion-dualboot-gts9p-debug.apk`.

## Host traps (CachyOS)

- **`pkill -f` / `pgrep -f` with a pattern that also appears in your own
  command line kills your own shell** (exit 144). Find the PID with
  `ps -eo pid=,args= | awk '…'` and kill that.
- **debugfs 1.47.4 `mkdir` of an existing directory corrupts the image.** It
  reports "already exists" but leaves an inode and a block allocated, and
  `e2fsck` then fails with "Unconnected directory inode". The patcher
  `stat`s first and creates only missing directories. Any new debugfs-based
  step must do the same.
- **git file modes are not package modes.** Anything taken from a git tree
  into the image needs explicit modes (see the Companion overlay above).
- **debootstrap, not mmdebstrap.** Arch has no mmdebstrap. CachyOS's
  `pacman-conf` lists four x86_64 architecture levels and confuses
  debootstrap's host detection, so `build-libfprint-el721.sh` uses a private
  `DEBOOTSTRAP_DIR` with an `arch` file. Its `--include` resolver fails on
  renamed and virtual packages, so only the base is bootstrapped and apt
  installs the rest. There is no host `dpkg-source`/`dpkg-deb`, so they run
  in the chroot.
- debootstrap leaves `wget-log*` files in the current directory (the
  repository root, when the build runs from there). They are untracked
  noise and can be deleted.
- Clang/LLD kernel build. The host kernel is newer than the tablet's; never
  install anything from `work/` on the host.

## Tablet and Android traps

- **One UI puts its stock recovery back on its first boot if TWRP has not
  been booted first.** This happened after the dual-boot work (see the
  porting log, 2026-11-14). Recovery: Download Mode (power off, hold Vol Up +
  Vol Down, plug in USB), flash `flash/twrp-gts9p-V2.tar` in AP with
  auto-reboot off (or `heimdall flash --RECOVERY TWRP-gts9p-V2.img`), then
  Vol Down + Power and, as the screen goes dark, Vol Up + Power, so TWRP
  boots before Android. **Do not re-flash vbmeta for this**: One UI only
  replaces recovery, and a vbmeta change costs Android's `/data` again.
  Without TWRP, Ubuntu and both boot sets are untouched; only sideloading
  and the `twrp-boot-set.sh` restore are lost.
- **Android's setup wizard after a data wipe.** Wi-Fi can normally be
  skipped ("Skip" / "Set up offline", sometimes below the network list). If
  Factory Reset Protection is armed (any wipe outside Settings arms it),
  setup must go online once to verify the previous Google account; a phone
  hotspot is enough. Do not help with FRP bypasses.
- **Changing vbmeta forces Format Data** in One UI (as on the X910). The S9+
  runs the empty `flags=2` vbmeta; patching Samsung's signed vbmeta does not
  work on these ABLs.
- **Never flash the One UI 8 firmware** (`X810XXS6EZI2`). The tablet's fuse
  is at anti-rollback 5 (`RpVerOnFuse = 5`). That firmware is revision 6:
  it would raise the fuse for good, and One UI 8 removes the OEM-unlock
  switch.
- The tablet's bootloader is One UI 7, `X810XXS5CYG1`, board-id 04, panel
  rev E (`lcd_id 0x800005`). The X910 development unit is rev D.
- **I2C adapter numbers move when buses are enabled.** Enabling CCI moved
  the touch controller from `9-0049` to `13-0049`. Resolve devices by
  driver (`/sys/bus/i2c/drivers/stm-fts1ba90a/*-0049`), never by bus
  number.
- Logs: ask for `sudo journalctl -b -o short-monotonic > ~/<name>.txt`. In
  that view the gap between `suspend entry` and `Freezing` is the sleep
  itself, because journald stamps kernel lines when it reads them.
- When Ubuntu does not boot, the journal can be read from TWRP with a
  read-only `noload` mount of `linuxroot`; `/proc/last_kmsg` and pstore via
  `twrp-boot-set.sh last-kmsg DIR`.

## Conclusions about the hardware

These are settled, with the evidence in the porting log. Do not re-derive
them.

### Boot and board

- The X910 boot chain works unchanged: appended DTB, deliberately invalid
  `dtbo`, legacy-LZ4 `init_boot`, empty flags-2 vbmeta. The partitions and
  sizes are the X910's (`boot` sda21, `init_boot` sda22, `vendor_boot` sda24,
  `dtbo` sda30, `userdata` sda34; `linuxroot` is GPT 35 after the split).
- The DTS keeps the X910's phandle numbering (581 phandles since the
  Wi-Fi XO-clock node). The X910 DTB must stay **byte-identical** to the
  v2.0.0 release; the kernel build checks it.
- ABL's own `uh_heap`/`uh_guest` carveouts overlap ours and our reservation
  logs a failure. That is harmless, as on the X910.

### Display

- The AMSA24VU05 panel has the X910's cold-boot DDIC lock-up (id `00 00 00`)
  and the same cure, a `pm_test=platform` cycle; afterwards it reads
  `80 00 05`. The cycle also kills USB host, which
  `ubuntu-gts9u-usb-host-resume` (ported from pmOS) repairs, and Wi-Fi is
  unbound and rebound around it.
- The panel data has no FOD-circle command (`7A`).

### Touch

- FTS1BA90A speaks Samsung's 16-byte `sec_ts` events behind FTS5-style
  reset/scan commands. Neither mainline `stmfts` nor the FTS5 series fits.
  The driver is `kernel/drivers/stm_fts1ba90a.c` (touchscreen.md). It also
  provides the Goodix patch's FOD ABI (`fod_enable`, `fod_rect`,
  `fod_state`) from ordinary contacts.

### Wi-Fi and Bluetooth (QCA6490 / WCN6855)

Wi-Fi has its own reference: [wifi.md](wifi.md) (fix, tools, safety rules,
ruled-out list). The points below are the short version.


- The power-up needs **`xo-clk-gpios` on GPIO204**. Without it, PCIe finds no
  device and Bluetooth times out.
- PCIe must be capped at **Gen2** (`max-link-speed = <2>`), as stock does.
  Gen3 gives physical-layer errors.
- Samsung's `bdwlang.elf` works only with Samsung's HSP.2.0 firmware, and
  HSP.2.0 crashes under ath11k about 1 s after the vdev comes up (QuRT
  exception `cause=7003`, data TLB miss, no symbols). linux-firmware HSP.1.1
  rejects Samsung's BDF. The working combination is **HSP.1.1 with the
  upstream `board-2.bin` reference calibration**, which is why Wi-Fi is
  slow (about 1.5-2 MB/s). Power save is **not** the cause. Setting the
  country doubled throughput. `gts9p-wlan-samsung-dump` reproduces the
  HSP.2.0 crash for a later attempt (with `CONFIG_ATH11K_DEBUG` QMI/WMI
  tracing).
- **Solved 2026-11-15 (see below):** linux-firmware's newer
  `WLAN.HSP.1.1-04866.5` IOE build (`ath11k/WCN6855/hw2.0/nfa765/`) **does
  load Samsung's `bdwlang.elf` unmodified**: 5 GHz receive −42 dBm (the
  reference gives −85 to −89), 2.4 GHz send ~3× faster. 5 GHz transmit still
  fails (most frames lost, DHCP times out). See the porting log.
- Splicing Samsung bytes into the reference BDF crashes HSP.1.1 for every
  subset, even 3 bytes: the fields depend on each other. Use whole files only.
  The only checksum is the u16 XOR at payload 0x0A (== 0xFFFF overall).
- Samsung's `bdwlang.elf1`/`.elf2` are chain-mask variants (fields at payload
  0x424, 0x426, 0x4B0-0x4B6: 3 = both, 1 = chain 0, 2 = chain 1). Chain 1 is
  the strong antenna on both bands; chain 0 is 16-60 dB weaker. A chain-0-only
  file left the tablet offline (most likely no usable link), so tests need a watchdog that restores the
  default firmware path and rebinds (safe when the firmware has not crashed).
- `iw phy set antenna` returns EOPNOTSUPP on this chip even with the
  interface down.
- **The 5 GHz fix:** BDF payload 0xcc67 (24 bytes) is the 5 GHz front-end
  field. Samsung's version enables an external front-end path that receives
  well but does not transmit under ath11k (any firmware); the reference
  version transmits. The reference field with byte 0xcc77 0x6f→0x00 gives
  Samsung-level receive (−35 dBm) and working transmit. The build uses
  Samsung's bdwlang.elf with that field (`gts9p_bdf` in
  `patch-release-rootfs.py`) on HSP.1.1-04866.5. Only 04866.5 tolerates such
  spliced BDFs; 03125 crashes on any edit.
- Do not use Samsung's HSP.2.0 under ath11k without the WMM workaround: it
  crashes on `WMI_VDEV_SET_WMM_PARAMS` (any state, any values).
- `cfg80211` fails to load `regulatory.db` from the initramfs. After that
  failure, user hints are ignored until `iw reg reload`. `gts9p-wifi-regdom`
  does the reload first. `wireless-regdb` itself is still not in the image.
- Bluetooth: `hpbtfw21.tlv` + `hpnv21g.bin`. hci_qca is built in, so the
  firmware also goes into the vendor_boot ramdisk.

### Sound

- The S9+ card name needs its own topology file and UCM. The X910's
  topology works under the S9+ name (same DAI links). The amplifier volume
  is capped at 400 instead of 420, because speaker protection is not loaded
  and the speakers are smaller.

### Battery and charging

- Float voltage **4400 mV** (X910: 4440). No X910 charging value reaches
  this battery; sm5714 never writes a voltage.
- Direct charging (sm5440) only starts with a `PD_PPS`/`PD_PPS_SPR_AVS`
  contract. Earlier, failed PPS attempts every 30 s bounced the PD
  contract and blinked the charging icon.
- The charge limit is the standard `charge_control_{start,end}_threshold`
  on `sm5714-battery`, implemented with Samsung's ENQ4FET switch (register
  0x13 bit 3). End 20-100 in the kernel; Galaxy Companion offers 50-95 with
  `start = end - 5`. Rewriting identical thresholds re-runs the charger
  sequence, so writes happen only on change.
- `sm5440_direct.fast_charge` (rw) turns PPS charging off/on;
  `sm5440_direct.active` (ro) says whether a PPS session runs.
- The remaining short icon blinks on the owner's 15 W adapter are the
  adapter re-announcing its contract. Deferred.

### Cameras

- The sensor nodes are the X910's except that the front ultra-wide does not
  exist, and the front HI1337 is strapped to **0x21**, not 0x20.
- camss waits for every graph endpoint. A disabled sensor's endpoint must be
  skipped (`camss-skip-unavailable-sensors.patch`), not renamed.
- The rear-main clicking is the patched soft-ISP continuous AF probing after
  lock (DW9808 voice coil), and the colour cast and noise come from the X910
  tuning files. Both are deferred.
- WirePlumber 0.5 only reads `.conf`. The X910's rule hiding v4l2loopback
  devices exists only in the legacy Lua file, so the S9+ has its own
  `52-gts9p-cameras.conf`.

### Suspend and the power key

- Kernel resume is fast. The 2-3 s to a lit screen is the compositor,
  because `ubuntu-gts9u-powerkey` swallows the wake press. It now sends
  `KEY_WAKEUP` and decides at key-down from Mutter's `PowerSaveMode`
  whether a press wakes or suspends. That change is generic and also
  correct on the X910.
- Taking the S Pen out of its dock wakes the tablet.

### Fingerprint (Egis EL721)

- The secure side needs the S9+'s own SPSS image (`spss1p.mdt` + `b00-b02`),
  which provisioning copies from this unit's `apnhlos` into
  `/usr/lib/firmware/updates` on every boot. No release carries it. The
  `spdaemon-cwd`/`firmware_name` is filled in after `modprobe`, because the
  attribute only exists once the SPSS modules are loaded.
- S9+ geometry: 167 mm short side, sensor 13.3 mm from the edge, 14.8 mm
  target, touch rectangle `798 2583 954 2738`. libfprint and the GNOME
  overlay choose it from the device tree.
- The owner's presses landed about 2.5 cm short of the predicted centre in
  y, but enrolment and unlock work with the on-screen target, so the
  prediction rule was kept.
- One UI can split `vendor`, `system` and `system_ext` over several extents
  of `super` (a second SM-X810 on One UI 6.1.1: 3, 7 and 3). Provisioning
  maps the extents in order as one read-only device-mapper linear device
  (`dmsetup create --readonly`, named after the mount root) and removes it
  afterwards; a single extent still goes through a read-only loop device.
  `gts9p-firmware-provision` reads `vendor` through the same helpers.
- `egoptbds.dat`, the optical calibration, belongs to one unit. That One UI
  keeps it only in `/data/vendor/biometrics/meta`, which Fedora cannot read
  (Android's file-based encryption). Provisioning takes it from EFS, then
  from a copy the owner imported into
  `/var/lib/ubuntu-gts9u/fingerprint-import/`, then from the packaged
  firmware. A new import replaces a blob that did not come from EFS at the
  next boot.

### Galaxy Companion

- 1.0.0 knows only `samsung,gts9uwifi`. The S9+ profile `gts9pwifi.json`
  and the new Battery and S Pen pages are on the submodule's `gts9p`
  branch (galaxy-companion.md). The dual-boot sets live where the
  installer saved them, `/var/lib/gts9u-boot-sets`.
- S Pen tilt and pressure are reported as the digitizer's raw ranges. The
  driver's resolution is a hard-coded constant, so no millimetres are
  derived from it.

## What not to repeat

- Guessing a Wi-Fi BDF variant. It is chosen from the QMI board id and what
  stock `cnss2.ko` formats (`bdwlang.elf` here).
- Gen3 PCIe on this board, and HSP.2.0 under ath11k without new evidence.
- Treating `wifi.powersave` as the cause of slow Wi-Fi.
- Renaming a DTS graph endpoint to hide a camera.
- Hard-coding an I2C bus number.
- Putting a charge-limit floor in the kernel above values the owner might
  test with; ask for a value just above the current level.
- debugfs `mkdir` without a `stat` first; copying git trees into the image
  without explicit modes.
- Flashing vbmeta or the One UI 8 firmware to "fix" a recovery problem.
- Telling the owner a feature works because it built, bound or passed tests
  on the host. Only the owner's observation or the tablet's logs count.
