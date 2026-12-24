# Tab S9+ porting log

Chronological record. Each entry separates measured facts from hypotheses,
following `AGENTS.md`.

## 2026-11-13: baseline and stock analysis

Inputs supplied by the owner:

- Tablet: SM-X810, One UI 7 / Android 15, kernel 5.15.153, bootloader
  unlocked, Magisk root, no TWRP installed yet.
- Firmware `X810XXS6EZI2` (One UI 8 / Android 16, `OS16`). This is **newer**
  than the tablet's. It is used only as a data source and must not be flashed.
- `TWRP-gts9p-V2.img`, the Ultra release ZIP v2.0.0, the postmarketOS
  reference repository, and the `android_kernel_samsung_sm8550-q5q` GKI tree.
  That tree has no vendor display or touch drivers.

Facts (from the firmware, not from the tablet):

- Same PIT layout and partition sizes as the X910, and identical reserved
  memory and splash region.
- Board overlays exist for board-ids 00, 02 and 04 (`GTS9PWIFI PROJECT`).
- Differences: AMSA24VU05 2800×1752 panel (same ANA38407 DDIC and GPIOs), STM
  FTS1BA90A touchscreen at 0x49, QCA6490 (WCN6855 family) Wi-Fi/BT instead
  of WCN7850, no keyboard booster, 4400 mV float voltage, one front camera.
  Details are in hardware-delta.md.
- The panel's complete Samsung command data ships as
  `vendor/firmware/GTS9P_ANA38407_AMSA24VU05.dat`, so no kernel source
  download is needed for the panel.
- Mainline v7.2.9 has `pwrseq-qcom-wcn` with WCN6855, ath11k WCN6855 hw2.0
  and hw2.1, and hci_qca WCN6855. It has no FTS5/FTS1BA90A touch support. The
  `stmfts` FTS5 series (LKML, 2026-03, v2 WIP) targets the Pixel 3.

Prepared, not flashed: `twrp-gts9p-V2.tar` and `vbmeta-disabled-gts9p.tar`
(hashes in flashing.md).

Blocked on the tablet: board revision, live FDT and installed firmware
versions, via `scripts/gts9p/collect-device-info.sh`.

## 2026-11-13: facts from the owner's tablet (One UI 7, X810XXS5CYG1)

Collected with `scripts/gts9p/collect-device-info.sh`. The private backup of
efs/sec_efs/persist/param/modemst/fsg/steady/vbmeta and the boot set is kept
by the owner, hashed (14 images) and readable only by the owner.

Measured:

- `/proc/device-tree/model`: `Samsung GTS9PWIFI PROJECT (board-id,04)`,
  `qcom,board-id = <0x10008 0x4>`. ABL: `FindBestMatch GetBoardRev = 6`.
  The `gts9pwifi` DTS already declares `0x04`.
- `qcom,msm-id` matches the DTS.
- Partitions: boot sda21, init_boot sda22, vendor_boot sda24, dtbo sda30
  and userdata sda34 (496 GB), with the sizes the installer expects. vbmeta is
  sde15 and read-only to the kernel, as on the X910.
- Panel: XBL `lcd_id 0x800005` (revision E; the X910 unit is D). The panel
  data's `DtoZ` branches apply. The driver now expects `80 00 05` for this
  variant.
- Touch: `fts_touch 59-0049`, vendor `STM_fts1ba90`, module
  `ST27001600L1`, firmware v0x0016. A `gt9916` client is also instantiated
  at 0x5d on the same bus (stock overlay leftover).
- Wi-Fi: PCI `17cb:1103`, subsystem `17cb:0108` (QCA6490 = WCN6855
  family), confirming the ath11k route.
- ABL accepts a modified, unsigned `init_boot` on this unlocked tablet
  (`AUTHENTICATE fail but allow Init_boot binary`).
- Anti-rollback: `[AR] vbmeta, RpVerOnFuse = 5`. The downloaded One UI 8
  firmware is binary revision 6, and flashing it would raise the fuse
  permanently. It stays analysis-only.
- The live FDT matches the One UI 8 stock analysis for every property used
  so far. ABL adds `kaslr`, `uh_heap` and `uh_guest` (`0x3600000`) carveouts
  at boot. The DTS reserves the X910's larger `uh_guest` (`0x3a00000`), which
  covers it.

## 2026-11-13: first kernel build and diagnostic bundle

Built on the Arch host (CachyOS, clang/LLD) with `scripts/build-mainline-kernel.sh`
against the pinned v7.2.9 (`5fce161649b4`), with `BUILD_WIFI_MODULES=0`.

- The X910 DTB is **byte-identical** to the one in the published v2.0.0
  `vendor_boot` (`613b3bb7…cc4`, checked by the build script and against the
  release ZIP). This is evidence that the host build reproduces the
  validated pipeline.
- `sm8550-samsung-gts9pwifi.dtb`: `92d9fa37b7ee9a9204f085ae992e14d3813296216c808af0e47a36bebed50f2d`.
  It has 580 `__symbols__`, as the X910 DTB does. Outside the WCN PMU, every
  phandle number equals the X910's.
- Gadget support for the diagnostic is built in: `USB_CONFIGFS_{ACM,NCM}`,
  dwc3 dual role, TCPM.

Diagnostic bundle (`scripts/gts9p/build-diag-bundle.sh`, busybox
`1:1.37.0-7ubuntu1` verified through the signed resolute index):

| Image | SHA-256 |
|---|---|
| boot.img | `da4c56b848b1fc5a071a7bf1274219d4bd01bb5874f38c4e6495147e2dc85312` |
| init_boot.img | `e1f750aa7fb86cfb23a4b86a68829f17295fded4107fe3a26e59c169bacb9462` |
| vendor_boot.img | `cfe1ea1890b2e0afcb5dd7fe2f094be148ce5e0ea66e5f7f9da39b3e21ed7a6e` |
| dtbo.img | `dcec1ada3d35b566029eafeeaabaf570dfa1640ead7cfa96bbe4b6782c05d980` |

Checked offline: header v4 on all images; boot carries Image.gz followed by
the gts9pwifi DTB; vendor_boot carries the same DTB and the diagnostic
cmdline; init_boot is legacy LZ4 holding only `/init`, busybox,
`/dev/console` and `/dev/tty0`; dtbo starts with zeros (appended-DTB route).
The init parses under the arm64 busybox ash (qemu-user), and every applet
it uses is present.

Not yet tested on the tablet.

## 2026-11-13: run 1 of the RAM-only diagnostic on the owner's tablet

Flashed by the owner: TWRP + empty vbmeta (Heimdall, one session), then the
diagnostic set via `twrp-boot-set.sh` after a verified backup of the One UI
boot set. Outcome reported by the owner plus `report.txt` read over telnet.

Measured:

- **ABL accepts the mainline boot set** on the X810: the appended
  `gts9pwifi` DTB, the v4 header and legacy-LZ4 init_boot. ABL appends
  `msm_drm.dsi_display0=GTS9P_ANA38407_AMSA24VU05:` and `lcd_id=800005`.
- **USB gadget works**: bound to `a600000.usb`. The host saw both the NCM
  interface and the serial port, and telnet to 172.16.42.1 worked. That
  proves dwc3, the eUSB2 PHY and the `ptn3222` repeater (10-004f).
- **UFS enumerates**: every LUN and partition label is the same as the
  collected PIT. Nothing was mounted.
- **DRM**: `card1-DSI-1: connected 2800x1752`, backlight `ae94000.dsi.0`.
  **The panel stayed completely black.**
  `panel-samsung-ana38407: failed to read panel cell id: 0`, followed by
  `dpu_encoder_frame_done_timeout ... enc35 frame done timeout`.
- Probed: sm5714 fuel gauge and USB-PD, sm5440, 4× cs35l45, ps5169, Wacom
  W90xx (`Wacom EMR Digitizer`), pwrkey/resin, gpio-keys, vibrator.
- Expected in a RAM-only boot: no `qcom/sm8550/adsp.mdt` (sound deferred),
  and no `regulatory.db`.
- `uh-heap@b0200000` and `uh-guest@b1000000` failed to reserve. ABL inserts
  its own `uh_heap`/`uh_guest` carveouts at boot, and those overlap ours. The
  memory stays reserved either way; to be compared with the X910 log.
- `cpu7: Voltage update failed freq=3360000`: to be compared with the X910.
- `hi1337-gts9u 5-0021` front camera: `-EBUSY` powering the module. Cameras
  are out of scope for now.

Hypothesis for the black panel (not yet proven): it is the cold-boot DDIC
lock-up that the X910 shows. There the ANA38407 reads id `00 00 00` after
Samsung's hand-off and recovers only after a `pm_test=platform`
suspend/resume (`ubuntu-gts9u-panel-coldboot-recover`). The run-1 report
filtered dmesg on error keywords, so it does not show the `ana38407 panel id`
line. A cell-id read returning 0 bytes is consistent with an unresponsive
DDIC. Separately, the DSC parameters the driver derives for 1400×73 slices
were checked against the stock PPS in `GTS9P_ANA38407_AMSA24VU05.dat` and
match field for field (scale decrement 19, nfl_bpg 342, slice_bpg 136, final
offset 4304).

Changed after run 1, to take effect in the next diagnostic build: the report
always lists the panel/DSI/DPU lines, and the init writes
`/diag/panel-recover.sh` (the X910's platform cycle, by hand).

Not tested yet: the recovery cycle on the S9+.

## 2026-11-13: run 2, panel cold-boot recovery confirmed

Same diagnostic set, booted again. The owner ran the X910 platform cycle by hand
from the USB shell (first-boot.md).

Measured:

- Before: `ana38407 panel id: 00 00 00`, `failed to read panel cell id: 0`,
  the driver's mismatch warning, and `frame done timeout`.
- `pm_test=platform` with `pm_test_delay=0`, then `mem`: returned `rc=0`.
- After: `ana38407 panel id: 80 00 05`, and an 11-byte cell id read back.
  Its value is a per-unit identifier, so it is not recorded here.
  **The panel lit and showed the scrolling kernel console.**
- The USB gadget survived the cycle, and the shell stayed usable.

Conclusion: the S9+ has the X910's cold-boot DDIC lock-up and the same
cure. The AMSA24VU05 description (modes, DSC, init sequence, id) works on
real hardware. The Ubuntu image needs `ubuntu-gts9u-panel-coldboot-recover`
with the expected id generalised from `80 00 04` to the board's id.

Host note: the NCM interface lost its manual address between commands.
That fits NetworkManager managing the interface. `nmcli device set <iface>
managed no` before `ip addr add` should prevent it.

## 2026-11-13: full kernel log of run 2

`diag-logs/run2/dmesg.txt` on the owner's PC, kept outside the repository
because it carries per-unit identifiers. Everything not listed here is
either the same as run 1 or a clean probe.

- Suspend/resume (`pm_test=platform`) was clean. The dwc3 HS-PHY note, the
  ptn3222 overrides and the Wacom garage reply (`docked=1`) appear on resume.
  UFS and USB resumed without errors.
- `disp_cc_mdss_mdp_clk_src: rcg didn't update its configuration` WARN
  during dispcc probe. The RCG is still held by the ABL splash. It is not
  fatal; to be compared with an X910 log.
- `cam_cc_mclk4_clk status stuck at 'off'` WARN from `hi1337_power_on` for
  the Ultra's front ultra-wide on i2c9 0x21. The X810 has one front camera,
  so that node is now `disabled` in the gts9pwifi DTS (takes effect with the
  next build).
- `cpu7: Voltage update failed freq=3360000`: the known missing 3.36 GHz
  OPP (docs/reference/performance.md), the same as on the X910.
- `sm5440-direct: direct-charge start failed: -95` every 30 s. The
  charger is a laptop port without PPS. sm5714 charges at 5 V / 1.5 A.
- ABL quirks also present: `Kernel image misaligned`, `x1-x3 nonzero`, and the
  `uh-heap`/`uh-guest` reservation overlap.

## 2026-11-13: M3 development build

Read from the tablet in TWRP (GPT and properties only, nothing written):

- `ro.product.device=gts9p`, `ro.boot.em.model=SM-X810`.
- GPT: disk GUID `98101B32-BBE2-4BF2-A06E-2BB33D000C20`, Samsung's fixed
  value, the same as the X910. `userdata` (34) runs from sector **3568128**
  (X910: 3626496) to 124755958, 462.3 GiB. Entry 35 does not exist yet.
- vbmeta: AVB flags `00000002`, read-only to TWRP. TWRP has `sgdisk`,
  `make_f2fs`, `e2fsck`, `resize2fs` and `tune2fs`, but no `blkid`. The
  installer's label check falls back to `tune2fs`.
- Copied the tablet's GPU firmware from a read-only mount of `vendor` into
  `device-info/info/firmware/vendor-gpu-firmware.tar`. Its `a740_zap.mdt` and
  `.b02` differ from both the X910 release and One UI 8. The zap shader is
  signed per build, so the tablet's own copy is used.

Firmware comparison (tablet against the X910 release rootfs):
`cs35l45-dsp1-spk-prot.wmfw`, `stm32_gts9family.bin`, `a740_sqe.fw` and
`gmu_gen70200.bin` are identical. `cs35l45-dsp1-spk-prot{.bin,-calib.bin}`
and the zap shader differ. The whole ADSP/CDSP set differs (51 against 52
ADSP segments).

Build (`build-ubuntu-bundle.sh`): the kernel is rebuilt with modules (63
`.ko`, the same file list as the release, signed with this build's key). The
X910 DTB is still byte-identical to the release. The rebuilt `init_boot`
payload equals the release's; only the avbtool release string in the AVB
metadata differs (1.4.0 against 1.3.0). The rootfs patch wrote 161 files and
removed 77 X910 DSP files, with read-back and `e2fsck -fn` clean.

Checked for safety on the S9+:
- `gts9u-upgrade` only runs by hand.
- Galaxy Companion matches profiles on `samsung,gts9uwifi`, so the S9+ gets
  the generic profile with no updater.
- The pogo firmware updater needs a bound STM32 controller, which the S9+
  DTS disables, and its firmware file is identical anyway.
- `efs` is only mounted read-only with `noload`.

## 2026-11-13: M3 run 1, Ubuntu installed in dual boot

The owner flashed the split ZIP (50/50), ran Format Data and installed
`ubuntu-26.04-sm-x810-dev.zip` by sideload. No errors were noticed (the
TWRP output was not watched closely).

Observed by the owner:

- **Ubuntu boots to the desktop on the SM-X810.**
- Boot display: the screen misbehaved during the first boot. The Ubuntu
  boot logo appeared only after a press of the Power button. After that,
  the display was fine. Cause not yet known; logs requested.
- **S Pen works** as the pointer. **Brightness control works** (DCS 0x51 on
  AMSA24VU05).
- **USB host mode works**: a USB mouse and a Razer BlackWidow keyboard
  both work.
- An Apple Magic Keyboard does not work. `CONFIG_HID_APPLE=m`, but the
  port ships a curated set of 63 modules and `hid-apple` is not among them,
  on the X910 release too. Confirmation from dmesg is pending.
- Touch, Wi-Fi and Bluetooth do not work, as expected.

## 2026-11-13: M3 run 1 follow-up, journal analysis

Source: the owner's `journalctl -b` capture plus the persistent journal,
copied in TWRP from a read-only `noload` mount of `linuxroot` (kept on the
owner's PC, not in the repository).

- **Devices plugged in before boot were lost: explained.**
  `ubuntu-gts9u-panel-coldboot-recover` ran its platform cycle at 20.8 s.
  On resume (27.9 s): `xhci-hcd xhci-hcd.2.auto: WARNING: Host System
  Error`, then the GenesysLogic hub, mouse and keyboard all failed with
  `-108`. They came back only on a physical replug (42.7 s). The script
  already calls `ubuntu-gts9u-usb-host-resume`, which was never ported.
  It is now ported from the postmarketOS helper: it bounces the DWC3 role
  switch only when the role is `host`. The panel itself recovered as
  expected (`00 00 00` at 2.2 s, then `80 00 05`).
- **Apple Magic Keyboard**: no `05ac` device appears anywhere in the
  journal. The most likely explanation is that it was plugged in while the
  host was dead after the cycle. hid-generic would drive its basic keys
  without `hid-apple`, so no kernel change was made. Retest after the fix.
- **Crash when choosing dark mode in gnome-initial-setup**: that boot's
  journal stops at 574 s, about 5 s after the setup session closed and the
  user session started. There is no kernel message, no orderly shutdown,
  and pstore is empty on the next boot. That is a hard hang or reset with
  no evidence left, similar to unexplained X910 resets in the Ultra log.
  It has not recurred, and is not diagnosed.
- First-boot display oddity (logo shown only after a Power press): not
  seen again on later boots.

## 2026-11-13: USB host helper confirmed

The update ZIP `ubuntu-26.04-sm-x810-dev-update-db25ad5.zip` was sideloaded.
Measured by the owner: the mouse and the Razer keyboard, plugged in before
power-on, **work without replugging**. The Apple Magic Keyboard still does
not work. The owner deferred it until the major hardware is done (see the
to-do list in README.md).

## 2026-11-13: M4 step 1 build (Wi-Fi/Bluetooth power-up)

Goal: power the QCA6490 and let ath11k boot its target firmware, without a
board-data file yet. ath11k then logs `qmi chip_id ... board_id ...` and the
board name it searched for. The Samsung `bdwlan*` variant is chosen from
that, never guessed: a wrong one means wrong RF calibration and TX power
tables. The stock boot-time choice had rotated out of the collected One UI
dmesg.

Changes:
- DTS: `wcn6855_pmu`, `pcie0`, `pcie0_phy` and `uart14` (Bluetooth) enabled.
  580 phandles, unchanged.
- Kernel: ath11k (`ath11k`, `ath11k_pci`, `ath11k_ahb`) as an M= module set;
  `pci:v000017CBd00001103` maps to `ath11k_pci`. The pwrseq WCN6855 data
  gets the X910 patch's `cold_reset_wlan` (WLAN_EN driven low first).
- Firmware: the tablet's `qca6490/{amss20.bin,m3.bin,regdb.bin}` as
  `ath11k/WCN6855/hw2.{0,1}/{amss,m3,regdb}.bin`. Bluetooth
  `hpbtfw21.tlv` and all `hpnv21*` go in the rootfs and in the vendor_boot
  ramdisk, because hci_qca is built in.
- The panel cold-boot cycle unbinds `ath11k_pci` devices first and rebinds
  them afterwards (the X910 failed suspending with Wi-Fi bound).

Delivered as `ubuntu-26.04-sm-x810-dev-update-37d5508.zip` (overlay of 184
files plus the new boot set). Not yet tested on the tablet.

## 2026-11-13: M4 step 1 result, and the XO clock GPIO

Measured (owner's journal, pulled read-only from TWRP):
- All WCN rails were set: S4E 0.968, S2G 1.012, S4G 1.352, S6G 1.904, L15B 1.8 V.
- `qcom-pcie 1c00000.pcie: Device not found`, at boot and again after the
  panel cycle.
- `Bluetooth: hci0: setting up wcn6855`, then `command 0xfc00 tx timeout` and
  `Reading QCA version information failed (-110)`. In GNOME the Bluetooth
  switch cannot be turned on.
- Wi-Fi and Bluetooth silent together point at the shared power-up, not at
  either driver.

The stock live FDT shows what was missing. Both `qcom,cnss-qca6490` and
`bt_qca6490` carry `qcom,xo-clk-gpio = <&tlmm 204>`, which our DTS did not
have (the X910's WCN7850 has no such line). Mainline `pwrseq-qcom-wcn`
supports it for the WCN6855 as `xo-clk-gpios`: it asserts the line
before the enable edge and releases it 2–5 ms after. The upstream
`sm8450-hdk` uses the same GPIO204, and the same WLAN_EN 80 and BT_EN 81 —
the same reference design. Added `xo-clk-gpios` and an `xo-clk-state`
(GPIO204 output-low, pull-down) pinned to phandle 0x245. The new build
renumbers no existing phandle (580 unchanged, one added). The kernel
image is unchanged; only the S9+ DTB differs.

Also checked against stock and left alone: rails per supply (BT aon/dig on
S4E, WLAN aon on S2G; both rails are on through the PMU), and the WLAN_EN /
BT_EN pin configs, which are identical to the X910's.

## 2026-11-13: M4 step 1b, the XO clock fixed the power-up

Measured with `xo-clk-gpios` (update `420e5b1`):
- `qcom-pcie: PCIe Gen.3 x1 link up`, endpoint `[17cb:1103]`. ath11k:
  `wcn6855 hw2.1`, MHI powered on, target firmware `WLAN.HSP.2.0.c11-00358`
  booted.
- QMI: `chip_id 0x12 chip_family 0xb board_id 0xff soc_id 0x400c1211`.
  Board data was then missing, as intended: ath11k searched
  `bus=pci,vendor=17cb,device=1103,subsystem-vendor=17cb,subsystem-device=0108,qmi-chip-id=18,qmi-board-id=255`
  and then `board.bin`.
- **Bluetooth works**. hci_qca loaded `qca/hpbtfw21.tlv` and
  `qca/hpnv21g.bin` (GF variant, no board id), with firmware
  `BTFW.HSP_C.2.1.1.c2-00100`. GNOME's switch works and a speaker paired.
  Audio to it does not play, as expected: there is no audio stack yet (M6).
- The panel cycle's ath11k detach and reattach worked: unbound at 20.96 s,
  re-probed and the firmware booted again at 23.08 s.
- Correctable PCIe `RxErr` (physical layer) reports appear on the endpoint.
  They are not fatal, but worth watching.

BDF choice: the strings in the stock `vendor_dlkm/lib/modules/cnss2.ko`
format only `bdwlan.elf`, `bdwlang.elf`, `bdwlan.e%02x`, `bdwlang.e%02x` and
the `.b%02x`/`.bin` forms. Nothing in vendor init or userspace refers to the
numbered `.elf1/.elf2/.elf10` files. With board id `0xff` and the GF SoC,
stock loads `bdwlang.elf`, which is now shipped as
`ath11k/WCN6855/hw2.{0,1}/board.bin` (ath11k detects the ELF type).

Owner observation, deferred: when a USB device is plugged in, it drops and
reconnects a few times before staying connected.

## 2026-11-13: M4 step 2, the board data loads but the firmware crash-loops

Measured (update `414c513`, owner's journal):
- `bdwlang.elf` was accepted. `wlp1s0` appeared and NetworkManager manages
  it, with the rfkill switch exposed. GNOME's Wi-Fi switch toggles, but a
  scan finds **no networks**.
- `firmware crashed: MHI_CB_EE_RDDM` 6 times in about 300 s (7, 22, 59,
  119 and 225 s, ...). Each was followed by a coredump upload, WMI timeouts
  (`WMI_STA_POWERSAVE_PARAM`, `WMI_VDEV_SET_WMM_PARAMS`) and an ath11k
  restart.
- 49 AER reports on the endpoint: `RxErr` (Physical Layer, correctable) and
  `BadTLP`.
- The owner noticed general slowness (login, lag spikes while a Bluetooth
  device connected). It fits the crash/coredump/restart loop, but that
  is not proven.

Stock comparison: the X810's `pcie@1c00000` carries
`qcom,target-link-speed = <2>`, while the X910's carries `<3>`. Both say
`qcom,no-l0s-supported`. The mainline sm8550 pcie0 has no speed cap, so the
X810 link trained at **Gen3**, a speed this board's stock firmware never
uses. That fits the physical-layer errors. Added `max-link-speed = <2>` to
the gts9pwifi `&pcie0`. The kernel image is unchanged; the DTB keeps 581
phandles.

If crashes continue at Gen2, the next candidate is the target firmware:
the tablet's Android `WLAN.HSP.2.0.c11` against the `WLAN.HSP.1.1` line
that linux-firmware ships for ath11k WCN6855.

## 2026-11-13: M4 step 3, a clean link still crashes; upstream target firmware

Measured (update `89e7a32`): `PCIe Gen.2 x1 link up` and **no** RxErr/BadTLP
reports any more (49 before). The owner reports less lag, but it is still
present. The firmware still crashes into RDDM, 7 times in about 280 s,
again about 1.4 s after `wlp1s0` comes up (during the WMI vdev setup). The
Gen2 cap stays, since it is what stock uses and it cleared the link
errors.

Next experiment: replace the target firmware, keep the calibration.
`linux-firmware` tag 20261019 `ath11k/WCN6855/hw2.0/{amss,m3,regdb}.bin`
(`WLAN.HSP.1.1-03125-QCAHSPSWPL_V1_V2_SILICONZ_LITE-3.6510.41`, the line
ath11k is developed against), fetched and hash-checked by
`scripts/gts9p/fetch-wcn6855-firmware.sh`. Upstream's `m3.bin` and
`regdb.bin` also differ from Samsung's.
`board.bin` stays Samsung's `bdwlang.elf`.

Fallback if this firmware rejects Samsung's BDF: upstream `board-2.bin` has
an exact entry for this unit's name
(`...subsystem-device=0108,qmi-chip-id=18,qmi-board-id=255`). That is a
Qualcomm reference calibration, not this tablet's antenna tuning.

## 2026-11-13: M4 step 4, HSP.1.1 rejects Samsung's calibration

Measured (update `689e2cb`): `WLAN.HSP.1.1-03125` booted, then
`firmware crashed: MHI_CB_EE_RDDM` 0.35 s later, before `failed to wait
board file download request: -110` and `failed to load board data file`.
This happened on both bring-ups (boot and after the panel cycle). No
`wlp1s0` was created, so GNOME shows no Wi-Fi at all. The lag spikes are
gone, which fits the crash-and-reinitialise loop of step 2/3 no longer
running: the device now simply stays down.

Reading: Samsung's `bdwlang.elf` matches the HSP.2.0 firmware it ships with
(HSP.2.0 accepted it). HSP.1.1 crashes on it. HSP.2.0 in turn crashes
under ath11k during vdev setup.

Step 5: the full upstream set, including `board-2.bin` (tag 20261019,
sha256 `3a92de58...`). Its exact entry for this name is Qualcomm's
reference-design calibration, not this tablet's antenna tuning, so range
and TX power may differ from One UI. Samsung's `board.bin` stays installed
but is unused, because ath11k tries board-2.bin first.

## 2026-11-13: M4 step 5, Wi-Fi works with reference calibration, but weak

Measured (update `ea57a77`): the upstream HSP.1.1 firmware with upstream
`board-2.bin` stays up. Networks are listed and connecting works. No lag.
**Signal is poor**: on 5 GHz, right next to the router, 1 bar and about
1 MB/s. The owner wants proper speed. (This boot's journal capture came
through empty.)

Reading: weak **receive** (bars are RSSI), not only weak transmit. A BDF
also configures the antenna switching and front end. The reference entry
is for an M.2-style reference design, not this tablet's antennas and FEM, so
only Samsung's `bdwlang.elf` can be right here. It works only with
Samsung's HSP.2.0 firmware, which crashes under ath11k during vdev setup.
The X910 is no help: it runs the official firmware with a Qualcomm QRD BDF
and its throughput was never measured.

Next: capture the HSP.2.0 crash dump. `gts9p-wlan-samsung-dump`
(`/usr/libexec`) switches `firmware_class.path` at runtime to
`/usr/lib/firmware/gts9p-wlan-samsung` (the tablet's HSP.2.0 amss/m3/regdb
plus a one-entry board-2.bin wrapping bdwlang.elf under this unit's name,
so the default path's reference board-2.bin cannot shadow it). It rebinds
ath11k, saves the first devcoredump and its printable crash strings, and
restores the default set. Nothing persists past a reboot.

## 2026-11-13: M4 step 6, the HSP.2.0 crash dump

Captured with `gts9p-wlan-samsung-dump` (16.6 MB devcoredump, kept on the
owner's PC). HSP.2.0 + `bdwlang.elf` booted, `wlp1s0` appeared, and 1.0 s
later came `firmware crashed: MHI_CB_EE_RDDM`. The dump's only dynamic
crash record, repeated in several buffers:

    ExIPC: Exception recieved tid=1a inst=17be7d0 cause=7003

That is a QuRT exception in firmware thread 0x1a at 0x17be7d0. As read
from memory of the Hexagon architecture, not checked against a manual:
cause class 0x70 is a data TLB miss. No log text precedes it in the dump,
and the firmware has no symbols, so the faulting module cannot be named. A
fix would be guesswork (candidates: a target-memory request that ath11k
answers differently from cnss2, or a WMI feature that HSP.2.0 does not
support). **Parked**: per the owner, the port moves on. To retry later:
`CONFIG_ATH11K_DEBUG` with QMI/WMI tracing to see the memory requests and
the last command before the fault.

Working state kept: linux-firmware HSP.1.1 with upstream `board-2.bin`.
Owner's measurement next to the router, 5 GHz: `CHAN 40, RATE 270
Mbit/s, SIGNAL 40`, with downloads at about 1 MB/s.

Two cheaper suspects for the throughput gap (270 Mbit/s link, about 8
Mbit/s real), both measured in the image:
- NetworkManager sets `wifi.powersave = 3` (`default-wifi-powersave-on.conf`).
  ath11k on WCN6855 is widely reported to be slow with power save on.
- No `regulatory.db`. `wireless-regdb` is not installed and every boot logs
  `cfg80211: failed to load regulatory.db`, so cfg80211 stays on the world
  domain. The X910 release has the same gap, although its initramfs hook
  expects the file.

Owner's speed test (`wget youtube.com`, same spot; phone 10.7 MB/s, laptop
10.8 MB/s): S9+ 1.13 MB/s on the first run, then 404 KB/s. With
`iw dev wlp1s0 set power_save off`: 456 KB/s and 222 KB/s, and power save
on again gives about the same. **Power save is not the cause.** The
`wireless-regdb` download itself averaged about 200 KB/s. The regdb test is
pending.

## 2026-11-14: M5, a touchscreen driver from the stock module

The FTS1BA90A protocol was recovered from the stock `stm_ts_fts1b90a.ko`
(not stripped): see touchscreen.md. It is Samsung's 16-byte `sec_ts` event
format behind the FTS5-family reset and scan commands, so neither mainline
`stmfts` nor the FTS5 v8 series applies. New built-in driver
`kernel/drivers/stm_fts1ba90a.c` (`st,fts1ba90a`, `CONFIG_TOUCHSCREEN_STM_FTS1BA90A=y`).
The DTS node is enabled with the X910 GT9916 orientation flags. The build is
clean; the X910 DTB is unchanged; the S9+ DTB keeps 581 phandles. Not yet
tested on the tablet.

## 2026-11-14: touchscreen works; auto-rotation flipped; regdb result

Touch (update `6c11343`), measured by the owner: **touch works**, with
gestures, scrolling and pinch, and taps land correctly. Kernel:
`stm-fts1ba90a 9-0049: chip id 53 54 39 36 03` ("ST96").

Auto-rotation is always 180 degrees wrong, in both landscape and portrait.
That is the accelerometer, not touch: touch follows whatever rotation GNOME
applies. The X910's `61-gts9u-sensor-mount-matrix.rules` sets
`0,1,0;-1,0,0;0,0,1` for its SSC accelerometer. The new
`62-gts9p-sensor-mount-matrix.rules` sets the same matrix rotated by 180
degrees (`0,-1,0;1,0,0;0,0,1`), only when the device tree is
`samsung,gts9pwifi` (`udevadm verify` passes).

Wi-Fi with `wireless-regdb` installed by the owner via apt:
`wget youtube.com` 1.45 and 1.39 MB/s (before: 1.13 and 0.40 MB/s).
`iw reg get` still reports `global` `country 00`, so nothing sets a
country. A small gain at most; the reference calibration remains the
limit. Image follow-up: ship `regulatory.db` (`wireless-regdb`) in the
S9+ image.

## 2026-11-14: rotation confirmed, Wi-Fi country

The owner confirms auto-rotation now always ends up the right way up
(update `8c97906`). `iw reg set US` (the owner's country) doubled throughput
to about 2 MB/s. To keep the country out of the repository, the owner
writes it to `/etc/gts9p/wifi-country`. `62-gts9p-wifi-regdom.rules` runs
`/usr/libexec/gts9p-wifi-regdom` (`iw reg set`) whenever an ieee80211
device appears. Without the file, nothing changes.

GPU status from the last boot: `msm 1.13.0` binds `3d00000.gpu`, and after
the root mounts it loads `qcom/a740_sqe.fw` and `qcom/gmu_gen70200.bin`
(GMU v4.1.9). No zap, fault or hang messages were logged; zap success
itself is silent. GNOME creates GBM renderers on card0 and card1. Whether
GNOME renders through freedreno is not yet confirmed (owner check: Settings
→ About → Graphics).

## 2026-11-14: M6, sound

Measured on the last boot: the tablet's own ADSP firmware boots through
`ubuntu-gts9u-adsp-boot` (`remote processor adsp is now up`), GPR services
register, and the four amplifiers probe (`cs35l45 2-0030..0033`, REVID A0,
OTPID 0B). The only failure is `qcom-apm: tplg firmware loading
qcom/sm8550/Samsung-Galaxy-Tab-S9-Plus-tplg.bin failed -2`: the S9+ card
name has no topology, so no card is created. The LPASS LPI pinctrl and the
VA macro defer until the ADSP clocks exist, the same order as on the X910.

Changes:
- Topology: the X910's `Samsung-Galaxy-Tab-S9-Ultra-tplg.bin`, installed
  under the S9+ name. The S9+ DTS has the same DAI links: four CS35L45 on
  PRIMARY MI2S, DMICs on the VA macro.
- UCM `conf.d/sm8550/Samsung-Galaxy-Tab-S9-Plus.conf` plus
  `Qualcomm/sm8550/GTS9P/HiFi.conf`: the X910 routing, with the amplifier
  digital volume capped at **400** instead of 420 (457 = 0 dB, so about 14
  dB of headroom instead of 9). Speaker protection is still not loaded
  and the S9+ speakers are smaller. Mic and HDMI profiles are the X910's.

## 2026-11-14: sound works; GPU confirmed; country fix, take 2

Owner (update `e4487b7`):
- **GPU**: GNOME About shows Adreno, so hardware rendering through freedreno
  works.
- **Speakers work**: all four play, loudly enough, and the volume control
  works, but they "sound a bit weird". No amplifier, ASoC or DSP error was
  logged, so this is a sound-quality question; the owner is asked to
  describe it. Candidates: the X910's channel map not matching the S9+
  speaker positions, and no Samsung tuning or protection DSP (expected to
  sound thinner than One UI).
- **Microphone works.**
- Bluetooth A2DP streamed to the paired speaker until the speaker side
  dropped the link at 644 s (`connection terminated unexpectedly`).
- The country rule had no effect after the reboot: `iw reg get` still
  showed `global country 00`. Measured: `cfg80211: failed to load
  regulatory.db` at 3.76 s, from the initramfs (the X910 initramfs hook
  prunes the file). My understanding of cfg80211 (not verified against
  this kernel's reg.c): a failed load leaves an error in place of the
  database, and later user hints are rejected. The owner's manual `iw reg
  set` worked because installing the package had reloaded it.
  `gts9p-wifi-regdom` now runs `iw reg reload` first. The driver did set
  per-phy hints itself (`init=DRIVER alpha2=<country>`).

Owner (update `205e2cd`): `iw reg get` now shows `global country <country>: DFS-<region>`.
The `wget` test gives about 1.5 MB/s, a slight improvement, so the
reference calibration remains the limit. Speakers: `speaker-test -c 2` plays
Front Left and Front Right on the correct sides, both speakers per side.
The earlier "weird" sound did not recur. There was one burst of static on
the first sound after boot, and loud music sounded a little thin or hollow
once. Expected without Samsung's tuning and protection DSP; no change made.

## 2026-11-14: M6, battery and charging review (offline)

Stock values (live FDT of the owner's X810, against the X910 stock
overlay):

| | X810 | X910 |
|---|---|---|
| `chg_float_voltage` | 0x1130 = **4400 mV** | 0x1158 = 4440 mV |
| `max_charging_current` / `max_input_current` | 3150 / 3000 mA | 3150 / 3000 mA |
| direct-charge steps (vfloat / iout) | one: 4400 mV / 8400 mA | three: 4250/4420/4440 mV, 9000/8200/4000 mA |

What the port does, from the driver source:
- `sm5714_battery.c` changes only cable-dependent current limits (SDP
  500 mA, CDP 1.5 A, DCP up to 2.1 A input / 2.8 A fast). It never
  writes a voltage, PD/PPS or thermal setting, so the float voltage stays
  as the X810's own bootloader programs it (4400 mV). Its only fuel-gauge
  write is the SRAM read address, so the gauge keeps the S9+ battery model.
- `sm5440_direct.c` regulates the pack at a fixed **4400 mV**
  (`SM5440_VBATREG_MV`), only between 5 % and 90 % capacity, at about
  2.2 A input, and stops on die temperature, pack temperature or capacity.
  4400 mV is the X810's own limit, so no change is needed.
- `simple-battery`: 9800 mAh (the stock full capacity), 4400 mV.

Conclusion: no Ultra-specific charging value reaches the S9+ battery.
Remaining: observe real charging on the tablet (capacity readout, status,
current, and the direct-charge path with a PPS adapter).

## 2026-11-14: charging check, blinking indicator, charge limit, fast-charge switch

Owner's measurements: on battery `Discharging 31 % 3744 mV -1331 mA`; on
the charger `Charging 31 % 3863 mV +1893 mA`. Contract `9000 mV, 1660 mA`
(fixed PD, about 15 W), `USB type 6` (PD, no PPS). The battery icon blinks off
and on for about a second while charging.

Cause of the blink: every 30 s `sm5440-direct` tried a PPS start, failed
(`direct-charge start failed: -22`), and on the way switched the SM5714
path and bounced the PD contract (1700/1660 mA), re-running "enabled
charging". Fix: direct charging is now eligible only when TCPM reports
`PD_PPS` or `PD_PPS_SPR_AVS`.

Charge limit, at the owner's request (e.g. 80 %): `sm5714-battery` now
exposes the standard `charge_control_start_threshold` and
`charge_control_end_threshold` (written by UPower and GNOME's
"Preserve battery health"). At the end threshold, charging pauses
through `ENQ4FET`. That bit is Samsung's own charging switch: the stock
`sm5714_chg_set_property` calls `chg_set_enq4fet`, a read-modify-write of
register 0x13 bit 3, with the enable flag. Charging resumes once the
battery is at or below the start threshold. Every path that enables
charging (cable/TCPM, thermal transitions, Q4 recovery after shutdown)
respects the hold. The direct charger checks it through the new
`sm5714_battery_charge_allowed()`. Defaults: start 95, end 100 (no limit).
The end threshold is restricted to 50-100.

Fast-charge switch, like Samsung's "Super fast charging": the module
parameter `sm5440_direct.fast_charge` (default on), writable at runtime under
`/sys/module/sm5440_direct/parameters/fast_charge`. Off means a PPS
adapter is treated like fixed PD. With the owner's current adapter it makes
no difference: it has no PPS, and 9 V/15 W fixed PD is already its
maximum. A GNOME/app toggle can use this file.

Owner (update `bdf7500`): the long blink is gone. A short (under 0.5 s)
infrequent blink remains on the 15 W adapter, and none on the laptop
charger. GNOME Settings shows no charge-limit option (left for a Galaxy
Companion S9+ profile). The limit could not be tested: the 50 % floor I had
put on the end threshold rejected the 47 % the owner tried (`Invalid
argument`), while my instructions had suggested a value just above the
current level (44 %). My error.

Fixes:
- End threshold floor lowered to 20 %. A start at or above the end is
  rejected, and setting an end below the current start moves the start to
  end - 1.
- `sm5714_configure_charging` no longer redoes its sequence when
  ENQ4FET is closed and VBUSCNTL (7-bit field) and CHGCNTL2 already hold
  the computed values. The sequence drops the input limit to 500 mA for a
  moment, which at 9 V cannot carry the tablet. The 15 W adapter
  re-announces its contract (1700/1660 mA) without any change for the
  charger, which explains the remaining short blinks there and their
  absence on the laptop charger.

Owner (update `ff3fcc9`): **charge limit works**. With the end at 48 %:
`Not charging`, 48 %, `current_now 0`, and the kernel logs `charge limit:
holding at 48% (limit 48%)`. Removing the limit resumes charging. The
short blinks on the 15 W adapter remain; the owner deferred them because
charging itself is unaffected.

New: [hardware-status.md](hardware-status.md), the S9+ status matrix.

## 2026-11-14: M7, cameras

The owner's order of work: cameras, suspend/resume, fingerprint,
vibration, then the Galaxy Companion profile.

Stock evidence (the owner's live FDT against the X910 stock overlay):
`cam-sensor0` (rear main), `cam-sensor2` (rear ultra-wide), `cam-sensor1`
and `cam-sensor12` (front, two modes of one camera) are identical on both:
CCI controller and master, CSIPHY (1, 2, 4), MCLK, reset and LDO GPIOs,
supplies, mount roll and yaw, the AF actuator and the flash. The X910's
`cam-sensor8` (front ultra-wide on a GENI I2C) does not exist on the X810.
The stock vendor camera modules name the same sensors:
`com.samsung.sensormodule.{0_hynix_hi1337,2_hynix_hi847_uw,1_hynix_hi1337_front,12_hynix_hi1337_front_full}`.
The "rear reset moved to GPIO119" note in hardware-delta.md is not borne
out by the sensor nodes; it is corrected in the DTS comment.

Changes:
- DTS: `camss`, `cci0` and `cci1` enabled. The camss `port@5` endpoint (the
  absent front ultra-wide) is renamed `unused-endpoint`. camss registers
  sensor links only once every graph endpoint has bound, so a dangling
  endpoint would block all three real cameras; of_graph only walks nodes
  named `endpoint`. Renaming keeps the node and its phandle (0x49): all
  581 phandles keep their nodes, and only dtc's `graph_endpoint` naming
  warning appears.
- `packaging/gts9p/` (new, S9+ image only): `zz-gts9p-cameras.conf` gives
  v4l2loopback three devices, `video21`-`23`, with the X910's labels.
- The camera relays skip source 0 (front ultra-wide) on `samsung,gts9pwifi`.
  Their service now requires `/dev/video21` instead of `/dev/video20`, which
  exists on both boards.

## 2026-11-14: cameras, first test: all black

Owner (update `3997a7d`): GNOME Camera and Firefox list three cameras, all
black. `/dev/gts9u-camera/{front-main,rear-main,rear-ultrawide}` point to
video21-23.

Journal:
- `hi1337-gts9u 1-0021: rear-main model=0x1337 vendor=0x2000`: the rear
  main sensor answers.
- `hi1337-gts9u 3-0020: identity reads failed: model=-6 vendor=-6`: the
  front sensor does not ACK at 0x20. The CCI1 master-1 pins (GPIO208/209,
  `aon_cci`), MCLK4, reset 117, enable 17 and supplies all match stock.
  The probe runs at 4.05 s, long before the ADSP claims the shared DMIC
  pad, so that is not the cause. Leading hypothesis: the other HI1337
  strap address.
- `non endpoint node is used (.../port@5/unused-endpoint)` with a trace
  from `camss_parse_ports`: the rename did not hide the endpoint, because
  the disabled front ultra-wide still references it.
- `ubuntu-gts9u-camera-relays.service` failed in a loop. Its ExecStartPost
  `ubuntu-gts9u-camera-udev-refresh` exits 1 when `/dev/video20` is
  missing, so the relays were killed at every start.

Fixes:
- `camss-skip-unavailable-sensors.patch`: `camss_parse_ports` skips
  endpoints whose remote device is disabled. The DTS rename is reverted
  (endpoint and phandle as before, no dtc warning).
- `ubuntu-gts9u-camera-udev-refresh` skips absent video nodes.
- `hi1337-gts9u`: if neither identity read ACKs at 0x20 or 0x21, it tries
  the other strap once and logs `answered at 0x.., not the DT's 0x..`.
  A no-op on the X910, whose sensors answer at the first try.

Known limitation of this round: if the front answers at neither address,
camss still waits for it and the rear cameras stay black. The next round
would then disable the front.

## 2026-11-14: cameras, second test: all three live

Owner (update `a533770`): **all three cameras show a live picture**.
- Front: the first open showed a dark frozen frame; after switching away
  and back it was normal, and this did not recur. Edges are a little
  distorted, colours faded and slightly blue, with some noise.
- Rear ultra-wide: like the front, with a bit more edge distortion.
- Rear main: sharp once focused, but it keeps refocusing ("zooming in and
  out") with audible clicking. There is noise and some coloured pixels.
- Six cameras are listed; the three "(V4L2)" entries do not work.

Measured: `hi1337-gts9u 3-0020: answered at 0x21, not the DT's 0x20`, so
the S9+ front HI1337 is strapped to **0x21**. The DTS node is now
`camera@21` (`reg = <0x21>`); the phandle count is unchanged at 581.

Explained, not fixed this round:
- The clicking and breathing are the continuous contrast AF of the X910's
  patched libcamera soft ISP, which keeps "periodic local probes" after
  locking (docs/reference/camera-focus-and-enumeration.md). The clicks are the DW9808
  voice-coil motor, not OIS.
- The noise, tint, faded colour and edge distortion come from the soft ISP
  with the X910 tuning files (`hi1337-gts9u.yaml`, `hi847.yaml`) and no lens
  shading or distortion correction. The X910 lists factory calibration as
  open too.

Fixes:
- The relays use the S9+ front node name (`..._camera_21`).
- `packaging/gts9p/.../52-gts9p-cameras.conf`: names the S9+ front node and
  disables the virtual (v4l2loopback) devices in WirePlumber's V4L2 monitor.
  Those were the "(V4L2)" duplicates; WirePlumber 0.5 only reads `.conf`, and
  the X910's hiding rule exists only in the legacy Lua file.

## 2026-11-14: M8, suspend/resume: power-button wake

Scope agreed with the owner: only power-button wake reliability.
Double-tap wake and screen-off media playback are deferred. Suspend itself
works (idle timeout, power button, power menu). Volume keys and the S Pen
also wake the tablet; the S Pen wakes it fastest.

The owner's eleven trials: power-button wakes took 2 to 4.5 s, and once
needed two presses. Volume-up was near instant. In one trial the tablet woke
by itself just after suspending. The rear camera clicks on the slow wakes,
not on the instant ones.

Journal (`s9p-suspend1.txt`, 10 deep-suspend cycles, all exited cleanly):
- Kernel resume is fast: `user.slice` is thawed about 0.3 s after `suspend
  exit`. (The 2.5 to 3.4 s between `suspend entry` and `Freezing` in the
  short-monotonic view is the sleep itself; journald stamps the kernel
  lines when it reads them after resume.)
- `ubuntu-gts9u-powerkey` (inherited from the X910) swallows the wake press
  on purpose, otherwise that press would suspend again. The compositor
  therefore sees no user activity and lights the screen on its own, 2 to
  4.5 s later. A volume key is ordinary input, so the screen comes on at
  once.
- At 345.58: `new press after non-key wake (slept 10.221 s, IRQ 280)`.
  Something else woke the tablet (likely trial 10's unintended wake), the
  screen stayed dark, and the owner's press to light it was taken as a
  fresh short press and **suspended the tablet again**. That is the "two
  presses".

Fixes in `ubuntu-gts9u-powerkey` (generic, so also correct on the X910):
- A one-key uinput device sends `KEY_WAKEUP` whenever the wake press is
  swallowed. That is ordinary input, as a volume key is.
- On a short press, ask Mutter (`org.gnome.Mutter.DisplayConfig.PowerSaveMode`)
  whether the display is off. If it is, wake it instead of suspending. If the
  query fails, keep the old behaviour.
- Name the wake IRQ from `/proc/interrupts` in the log, to identify IRQ 280.

Owner (update `d6b8835`): every wake method now takes 2 to 3 s, which the owner
accepts, and the power button needs one press every time. The unintended
wake was the S Pen. New problem: after the display **blanks for
inactivity** (still awake), a power press lights it briefly and then
suspends. The stylus and volume keys do not do this.

Cause: the compositor lights the blank display on the power key's
key-down, so the release-time `PowerSaveMode` query answered "on" and the
press counted as a suspend request. Fix: `DisplayWatch` follows
`PowerSaveMode` through `gdbus monitor` on the session bus and decides at
key-down. The display counts as dark if it was off then, or came on
within 50 ms before the event was read, so the press woke it. If the
watch is unavailable, the release-time query remains the fallback. An
offline test of the parser and decision covered three cases: blank, lit by
the press, and on for a while.

Owner (update `7d16177`): **suspend/resume works**. A power press on an
idle-blanked display wakes it, a press on a lit display suspends, one press
always wakes from suspend, and the long press still asks before shutdown.
Also confirmed by the owner: flashlight and vibration work. M8 is closed;
double-tap wake and screen-off media are deferred.

## 2026-11-14: M9, fingerprint, survey and first changes

The X910's EL721 stack (docs/reference/fingerprint-reader.md): the EL721 power/reset
companion driver, the SPSS IRQ bridge `qcom_spss_irq`, QTEE with Samsung's
signed TAs (`dualfp`, `skeymast`, `hwvault`), the Android `sec_nvm` and
`spdaemon` runtime, the per-unit calibration from `sec_efs`, the patched
libfprint `el721` driver, panel HBM (`fod_mode`), FOD contact from the touch
controller, and the GNOME overlay that draws the target.

Measured on the S9+ (boot journal of the suspend test):
- `egis-el721: EGISTEC EL721 secure companion ready`.
- `ubuntu-gts9u-fingerprint-provision`: `provisioned: firmware=False
  runtime=True complete=False`. Reason not yet known (`--check` requested).
- `ubuntu-gts9u-fingerprint-secure`: `modprobe qcom_spss_irq: No such
  device`. The module accepted only `samsung,gts9uwifi`.

Stock comparison (live FDTs):
- `qsee_ipc_irq_spss`: IPCC client 0x10, signal 1, rising, identical on both.
  SPSS remoteproc, spcom and spss_utils firmware names are identical too.
- `etspi,el7xx`: the same `EL721`, `VDD_BTP_3P3` and sleep pins, but model
  `X816` (X910: `X916`), position `13.30,...` (X910: `16.70,...`, the
  sensor's distance from the edge in mm) and rb `585,-1,-1,FFFFFF` (X910:
  `634,-1,-1,D9D9D9`).
- The stock X810 NON-HLOS has `dualfp`, `skeymast` and `hwvault`
  (`.mdt` + `b00-b08`).

X910-specific constants that still need S9+ values (not done yet):
- libfprint `el721.c`: touch sysfs `13-005d` (Goodix; S9+ `9-0049`) and
  `fod_rect "854 2732 994 2872"` (X910 touch units). For the S9+, the same
  geometry rule gives a 155 px square centred at (876, 2660) in its
  1752x2800 touch frame: a 14.8 mm target, 13.3 mm from the edge, at
  2800 px / 267 mm.
- The GNOME overlay's `sensorGeometry()`: 196 mm short axis, 16.7 mm inset
  (S9+: 167 mm, 13.3 mm).
- FOD contact: the X910 gets it from Goodix sponge events through patches
  (`fod_enable`, `fod_rect`, `fod_state`). The S9+ FTS driver needs the
  same three attributes; synthesizing them from ordinary contacts inside
  `fod_rect` avoids reverse-engineering the sponge.
- The libfprint package build needs root (mmdebstrap buildroot with bind
  mounts).

Done here: `qcom_spss_irq` also accepts `samsung,gts9pwifi`. The S9+ DTS
gets the disabled `fingerprint` node with its own strings. It has no
`vdd-supply`, because this tree has no `vreg_l2b_3p3`; the driver publishes
the L2B rail itself at power-on. Phandle count unchanged (581).

## 2026-11-14: fingerprint, first S9+ boot with the groundwork

Measured (update `e266153`), from `--check` and the journal:
- Provisioning now completes the firmware (`provisioned firmware: yes`,
  this unit's own calibration, which differs from the packaged X910 one),
  and the runtime is staged. The secure side comes up as far as
  `qcom_spss_irq: IPCC 16:1 on IRQ 314`, the SPSS remoteproc, `spss_utils
  ... spss1p.mdt`, spcom and `qcomtee: QTEE version 5.2.0`.
- Secure startup then fails: `No such file or directory:
  .../fingerprint/runtime/spdaemon-cwd`. Provisioning copies spss_utils'
  `firmware_name` from the live attribute, but the attribute only exists
  once the supervisor has loaded the SPSS modules, after provisioning. The
  X910 development unit never hit this because its hand-assembled runtime
  carries the file.

Fixes:
- `ubuntu-gts9u-fingerprint-secure`: after `modprobe`, fill in the missing
  `firmware_name` from the now-present attribute, root-owned and checked
  with the same ownership rules, before starting `spdaemon`.
- `stm_fts1ba90a`: the FOD sysfs ABI of the Goodix patch (`fod_enable`,
  `fod_rect`, `fod_state`), derived from ordinary contacts. A contact that
  starts inside the rectangle sets "pressed" and stays out of the input
  stream until its release.

Second fingerprint run (update `b2176b3`):
- The touch controller is now `13-0049`, not `9-0049`: enabling the CCI
  buses renumbered the I2C adapters. My FOD test used the old path, so it
  could not run. Board configuration must resolve the touch device by
  driver name, not by a fixed adapter number.
- `spdaemon` ran this time and asked remoteproc to boot the secure
  processor: `Direct firmware load for spss1p.mdt failed with error -2`,
  then `spss crashed during device bootup`. No release carries the SPSS
  image (the X910 v2.0.0 rootfs has none either; only the development
  unit's hand-assembled setup did). The S9+'s own `apnhlos` has
  `spss1p.mdt` + `b00-b02`, a 32-bit ARM ELF.
- Fix: provisioning installs `spss1p.*` from this unit's `apnhlos` into
  `/usr/lib/firmware/updates` (the loader's local-override directory) at
  every boot. It replaces a file only when its hash differs, using an
  atomic rename. It runs before the "already provisioned" shortcut, so a One
  UI update is picked up too.

## 2026-11-14: fingerprint, the secure side is up

Measured (update `39b8ac2`):
- `installed SPSS firmware from apnhlos: spss1p.b00 spss1p.b01 spss1p.b02
  spss1p.mdt`, then `Booting fw image spss1p.mdt`, `PBL_DONE ... ok`,
  `SW_INIT_DONE ... ok` and `remote processor 188101c.remoteproc-spss is now
  up`.
- `SPSS applications ready; starting listener-first secure owner`, then
  **`Secure cache verified; fingerprint service ready`**. fprintd starts on
  demand.
- FOD from the FTS works: three attempts at the sensor reported `pressed
  819 2386`, `854 2412` and `864 2413`. The owner was unsure where the
  sensor is. x matches the predicted centre line (876); y is about 2.5 cm
  short of the 2660 predicted from etspi-position. The prediction rule
  reproduces the X910's stock-derived rectangle exactly, so it is kept,
  and the overlay will show the owner where to press. The S9+ panel data
  has no FOD-circle command (`7A`), so the DDIC circle is not used as a
  locator.

Board awareness for the user-space side:
- libfprint `el721.c`: `el721_touch()` (Goodix `13-005d` on the X910;
  `stm-fts1ba90a/*-0049` by driver on the S9+) and `el721_fod_rect()` (S9+
  `798 2583 954 2738`), chosen from the device tree. The helpers compile
  cleanly on the host and keep the X910 values elsewhere.
- Overlay `geometry.js`: per-board millimetres (`GTS9P_SENSOR` 167 / 13.3 /
  14.8). The S9+ target is x 2583-2738, y 799-954 in landscape, the same
  square as the touch rectangle. Geometry and keyboard tests pass (36 and
  75 cases).
- `ubuntu-gts9u-fingerprint-cleanup` also disarms the FTS FOD.
- `build-libfprint-el721.sh` falls back to debootstrap where mmdebstrap is
  not packaged (Arch). `build-ubuntu-bundle.sh` takes `LIBFPRINT_DEB=` and
  overlays the rebuilt `libfprint-2.so.2.0.0`.

libfprint rebuilt on the owner's CachyOS host (`build-libfprint-el721.sh`,
resolute, version `1:1.95.1+tod1-0ubuntu2+gts9u2+gts9p1`). Three host
gaps were fixed on the way:
- debootstrap's host-arch detection: CachyOS's pacman-conf lists four
  x86_64 levels, so a private `DEBOOTSTRAP_DIR` with an `arch` file is used.
- Its `--include` resolver failed on renamed and virtual dependencies, so
  the build bootstraps the base only and lets apt install the dependencies.
- No host `dpkg-source`/`dpkg-deb`: they now run inside the chroot.

The built `libfprint-2.so.2.0.0` contains `samsung,gts9pwifi`,
`/sys/bus/i2c/drivers/stm-fts1ba90a` and `798 2583 954 2738`. The update
`91a692b` overlays it together with the matching `libfprint-2-tod.so.1`.

Owner (update `91a692b`): **the fingerprint reader works**. Enrolment in
GNOME Settings completed without problems, the screen brightened under
the finger at the on-screen target, and the enrolled finger unlocks the
tablet.

## 2026-11-14: Galaxy Companion for the S9+

The owner asked for everything Galaxy Companion implements that the S9+
hardware supports, plus two pages: S Pen information, and a battery page
with all battery information, the charge limit, and the switch between
normal and fast charging. Also switching systems (dual boot).

What Galaxy Companion 1.0.0 did on the S9+ until now: it matched no
profile (only `samsung,gts9uwifi` and the S9+ phone), so it ran the
generic device: Home, Haptics and Fingerprint. The charge-limit service
exited at boot, and the S Pen pairing service logged "has no docked S Pen
to pair".

Done (details in [galaxy-companion.md](galaxy-companion.md)):
- `external/galaxy-companion` is on a new `gts9p` branch with five commits:
  - the threshold charge limit writes only on change;
  - a fast-charging switch (`battery` and `fast-charge` profile features,
    and the root helper's `fast-charge on|off`);
  - a Battery page;
  - S Pen information and a "Try the S Pen" box;
  - the `gts9pwifi` profile: dual boot on the same four partitions,
    Android device `gts9pwifi`.
- Its tests pass on this host (17 suites). Four suites fail here and
  equally on the untouched 1.0.0, because the host has no `dpkg` and the
  fprintd fixture does not start. A real-window page test confirms the
  S9+ gets Home, S Pen, Haptics, Fingerprint, Battery and Dualboot.
- `sm5440_direct` has a read-only `active` parameter.
- `build-ubuntu-bundle.sh` overlays Companion's committed `usr/` tree.
- The Dualboot Android app was built with the S9+ profile (Gradle 8.10.2
  and SDK platform 35 in `work/android-tools`; debug signed; 23 unit tests
  pass, including the parse of every profile).

Build problem found on the way: `e2fsck -fn` failed after the overlay,
with an orphan directory under `/usr/share/polkit-1`. On a clean copy of
the release image, `debugfs -w` with `mkdir` of any existing directory
(`/usr/libexec`, for example) is enough to make e2fsck fail: debugfs
1.47.4 reports "already exists" but leaves an inode and a block
allocated. `patch-release-rootfs.py` now runs `mkdir` only for directories
that `stat` cannot find.

## 2026-11-14: One UI replaced TWRP; setup wizard

Reported by the owner while getting ready to test the Galaxy Companion
update: Android was in its setup wizard and asked for Wi-Fi, and One UI had
replaced TWRP with its stock recovery. The setup wizard is expected after
the Format Data of the dual-boot install. Stock recovery coming back is the
known behaviour when One UI boots before TWRP has run (flashing.md).

The owner reflashed `twrp-gts9p-V2.tar` from Download Mode and booted
straight into TWRP, without touching vbmeta, and got through Android's
setup. Both now work, the owner reports. The procedure is now in
flashing.md.

Still pending: the owner's results for update `eb38935` (the Galaxy
Companion pages, charge limit and fast-charge switch, S Pen information,
dual-boot switching) and the Dualboot APK on Android.

New: [development-notes.md](development-notes.md), the S9+ handover notes
(environment, build commands, traps, settled conclusions). The README's
status table, plan.md and install.md were brought up to date.

## 2026-11-14: Wi-Fi, phase 1: measuring instead of `wget`

Goal set by the owner: Wi-Fi at the speed of the owner's laptop (a
Framework 16 on the 5 GHz network, which is also the iperf3 peer). One UI is
not used as a baseline: booting it risks losing TWRP again. Setup: tablet
and laptop side by side, about 1.5 m from the router, behind a wooden wall.
iperf3 runs as a server on the tablet (the laptop's firewall drops inbound
connections) and as a client on the laptop. Firmware unchanged:
HSP.1.1-03125 with the upstream reference `board-2.bin`.

Measured, laptop reference: 5 GHz channel 40, 80 MHz, −39 dBm, HE-MCS 11
NSS 2 both ways (1200 Mbit/s).

Measured, tablet on 2.4 GHz (channel 9, 20 MHz):
- Per-chain signal `[-45..-54, -4..-11] dBm`: the chains are about 40 dB
  apart, and −5 dBm through a wall is not a believable reading.
- Link rate swings from HE-MCS 11 (143 Mbit/s receive, but NSS 1 only) down to
  MCS 0 and legacy 2-5.5 Mbit/s, while the tablet sits still.
- TCP: 1.6 to 75 Mbit/s receive and 1 to 26 Mbit/s send. Per-second
  values show bursts of about 100-120 Mbit/s followed by full stalls of
  several seconds. UDP at 100 Mbit/s offered: 75 Mbit/s received with 0.4 %
  loss, 26 Mbit/s sent.
- CPU 97 % idle during a transfer. 32 MSI vectors. The host side is not the
  limit.
- PCIe: Gen2 x1. Correctable AER `Data Link Layer, Timeout` (replay timer)
  bursts during traffic. L0s ASPM is enabled although the stock DT says
  `qcom,no-l0s-supported`. Turning L0s off at runtime changed nothing (the
  errors continued, and throughput was no better), so it was turned back on.
  Not the cause, but worth matching to stock later.

Measured, tablet on 5 GHz (same channel 40/80 MHz as the laptop), via a
self-reverting `nmcli` switch: **−85 to −89 dBm on both chains**, 45-50 dB
below the laptop next to it. TCP 16-30 Mbit/s receive, 22-26 Mbit/s send,
fewer stalls than 2.4 GHz.

Reading: the radio front end is misconfigured, not the host. The receive
levels are wrong in both bands, in a way that differs per chain and band.
That is what antenna-switch / front-end settings in the board data do. The
reference `board-2.bin` entry describes Qualcomm's reference board, not
this tablet's antennas and front-end modules.

Board data, compared offline:
- Samsung's `bdwlang.elf` and the reference entry have the same container
  and template: a 32-bit ARM ELF with one `.data` segment of 0xE344 bytes,
  header `01000404`, magic `7f123456`. The checksum rule holds for both:
  the XOR of all 16-bit words is 0xFFFF, with the checksum at 0x0A.
- 21 138 of 58 180 bytes differ, in 282 regions, including header flags at
  0x10-0x1F. So HSP.1.1 rejecting Samsung's file is not a format-version
  mismatch. One field or region must be something HSP.1.1 does not accept.

Tools on the tablet for the next phase: the kernel has `cdc_ether`,
`r8152`, `ax88179` and configfs NCM gadget support, so SSH can run over
USB while Wi-Fi is taken down repeatedly. `iw phy set antenna` needs the
interface down (mac80211 refuses while running).

## 2026-11-14: Wi-Fi, phase 2 setup; one unintended reset

Wired path for experiments that take Wi-Fi down: a runtime-only configfs
NCM gadget on the tablet (`a600000.usb`, role `device`), cabled to the
laptop. SSH runs over IPv6 link-local, so the laptop needs no root and no
address setup. The laptop's ufw drops inbound traffic, so all connections
go laptop → tablet. Gone after a reboot.

Test harness (`wlt-run.sh`, kept in the session scratchpad for now): per
candidate, a firmware directory with the HSP.1.1 amss/m3/regdb and a
one-entry `board-2.bin` (this unit's board name, checksum fixed); then
`firmware_class.path` points at it, ath11k is rebound, and the result is
recorded. Candidates: c0 the reference entry repacked, c1 Samsung's
`bdwlang.elf`, c2 Samsung's payload in the reference ELF container.

**The tablet hard-reset during the run.** It was not intended, and AGENTS.md
requires asking before anything that may reboot. Evidence: the journal shows
the runner start (22:35:40) and two network changes (22:35:50, 22:36:10),
which fit c0 coming up and c1 starting. The laptop saw the USB device
disappear at 22:36:33. The persistent journal kept no kernel lines from
that window (written but not flushed), and pstore is empty. So it was not
a logged panic but a reset below the kernel.

Hypothesis, not proven: c1 crashed HSP.1.1 into RDDM, as in M4 step 4,
where the same crash did **not** reset the tablet. What is new is that the
runner unbinds and rebinds ath11k right after detecting the crash. Touching
the endpoint while its firmware is in RDDM can stall the bus, and Qualcomm
SoCs reset on an unrecoverable bus stall. The results file was in `/tmp`
and was lost.

Rules for the next runs: stream the kernel log live to the laptop over
the USB SSH link, so a reset still leaves the log; keep results in the
home directory; after a crash, let ath11k finish its own recovery before
unbinding; and treat any candidate that can crash the firmware as
reset-capable, which needs the owner's go-ahead.

Runner v2 (no unbind after a crash; results in `~/wlt`; kernel log
streamed live to the laptop):
- c0 (reference repacked): up. Scan 2.4 GHz −7 dBm, 5 GHz −75 dBm; link
  `[-78, -86]` on 5 GHz. Matches the default set, so the harness is valid.
- c2 (Samsung payload in the reference ELF container): `firmware crashed:
  MHI_CB_EE_RDDM` 0.35 s after `fw_version`, then `ignore reset dev flags
  0x8000` and, 10 s later, `failed to wait board file download request:
  -110`. ath11k does **not** recover by itself from a crash during board
  data download. So the container is not the problem; the payload content
  is.
- Deliberate test: unbinding and rebinding ath11k in that state. The
  owner reports that the tablet stayed usable, but Wi-Fi was gone (no
  adapter shown) until a reboot. My first reading, a frozen SoC, was
  wrong: the SSH-over-USB path died because NetworkManager on the laptop
  ran DHCP on the gadget link and, on timeout, deactivated it and removed
  its addresses. The laptop now has a static `tab-usb` profile (10.55.0.1/24,
  matched on the gadget's fixed MAC), and the tablet side is unmanaged
  with 10.55.0.2. The first unintended reset (USB disconnect seen on the
  laptop) is still unexplained. Rule: after a firmware crash, do not unbind;
  reboot cleanly, which the runner does itself (`REBOOT_ON_CRASH=1`).

## 2026-11-15: Wi-Fi, newer firmware takes Samsung's calibration

**Bisection abandoned.** `bisect.py` built the reference BDF with Samsung's
bytes in subsets of the 282 differing regions. Every subset crashed
HSP.1.1-03125, down to single regions: the header (0x0A, 29 bytes), one
byte at 0x3F (`21` → `2a`), one byte at 0x199, and even the last region
alone (0xE328, `000000` → `240018`). Several valid upstream BDFs carry
`240018` there and load fine. Across all 48 upstream BDFs only the u16 at
0x0A behaves like a checksum, so there is no hidden checksum: the fields
depend on each other (a flag or count plus the table it describes), and
region splicing cannot give meaningful results. Controls: c0 (reference)
still comes up in the same harness, and a whole unmodified upstream file
(Hamoa IoT EVK) comes up too.

**Upstream BDF survey** (HSP.1.1-03125, all chip-id 18 entries of
`board-2.bin` loaded under this unit's board name, one scan each):
two groups on 5 GHz, −76/−77 dBm (the reference and some others) and
−64/−65 dBm (Hamoa IoT EVK `6ef727ac`/`2d5171d6`, `af6b2792`, `b2ba9aa8`,
`48c910f8`, `6952d6d3`, `ee92b898`, `cf93b9e8`, the HP G8 Lancia entries).
`24d7ede7` crashed. 2.4 GHz is the same for all.

**Newer firmware.** linux-firmware `main` has
`ath11k/WCN6855/hw2.0/nfa765/{amss,m3}.bin`,
`WLAN.HSP.1.1-04866.5-QCAHSPSWPL_V1_V2_SILICONZ_IOE-1` (2026-02-04), used
upstream as a "usecase" firmware selected by device compatible. Loaded
through `firmware_class.path` with the HSP.1.1 regdb:
- reference BDF: up, same as on 03125.
- **Samsung `bdwlang.elf` unmodified: up.** 2.4 GHz TCP 102 Mbit/s receive,
  60 Mbit/s send (reference on the same link: 91 and 22), no stalls,
  HE-MCS 10-11 with 2 streams. 5 GHz receive −42 dBm (`[-60, -44]`), next to
  the laptop's −39; the reference gives −85 to −89.
- But 5 GHz **transmit fails**: associated, rate stuck at legacy 48 Mbit/s
  or HE-MCS 0, `tx failed` 31 of 40 then 68 of 109, so DHCP times out and
  NetworkManager falls back to 2.4 GHz. Regulatory limits are normal
  (23-24 dBm at 5.2 GHz), txpower 19 dBm. `iw phy set antenna` is not
  supported by ath11k here (EOPNOTSUPP even with the interface down).

**Samsung's variants are chain masks.** `bdwlang.elf1` and `.elf2` differ
from `bdwlang.elf` in 12 bytes: six fields (payload 0x424, 0x426,
0x4B0-0x4B6) go from `3` to `1` (chain 0 only) or `2` (chain 1 only), plus
0x20, 0x1D1, 0x77F, 0x8B1 and the checksum. `.elf10` changes only 0x1D1,
0x77F, 0x8B1. They are Samsung's own single-chain files, valid as they are.
- `.elf2` (chain 1 only): up; 2.4 GHz HE-MCS 11 NSS 1, no tx failures; 5 GHz
  scans at −41 dBm, but association to 5 GHz fails in the config stage.
- `.elf1` (chain 0 only) left the tablet offline overnight: chain 0 sees the
  2.4 GHz AP at −74 dBm (chain 1: −13), so after the 5 GHz attempt it could
  not rejoin. The owner restarted it. `to5gl.sh` now has a watchdog that
  restores the default firmware path and rebinds when the gateway does not
  answer.
- `.elf10` (both chains): same as `bdwlang.elf`; 5 GHz receive −40 dBm, sends
  mostly fail (36 of 49).
- Transmit power fixed at 8 dBm: no better.

**The 5 GHz transmit failure follows the firmware, not the BDF.**
- Hamoa IoT EVK BDF on HSP.1.1-04866.5: 5 GHz receive −41 dBm
  (`[-57, -41]`), sends fail 20 of 27.
- Control, the default set (HSP.1.1-03125 + reference) at the same spot and
  time: receive −75 dBm (`[-77, -80]`), sends fail 4 of 133.

Reading, not proven: one 5 GHz front-end control (the T/R switch or LNA/PA
enables of the external FEM) is driven differently by the two builds. Under
04866.5 the 5 GHz path behaves as if stuck in receive mode: receive gains
~35 dB, transmit hardly reaches the AP. Under 03125 it behaves as if in a
transmit or bypass state. Stock (HSP.2.0 + cnss2) gets this right, so the
setting comes from what stock provides: the BDF fields as HSP.2.0 reads
them, or something cnss2 sends over QMI/WMI that ath11k does not.
- Ruled out: the RF rails. Stock cnss DT asks for S4E 0.966 V, S4G 1.35 V,
  S6G 1.9 V (PDC "up" values) and S2G 1.012 V; on the tablet they read
  968/1352/1904/1012 mV, all in high-power mode (`opmode` fast).

Open leads: what cnss2 sends that ath11k does not (QMI host capabilities,
XO calibration, antenna/FEM GPIO config; a frequency-offset error would hurt
5 GHz transmit first and leave receive intact), and HSP.2.0 under ath11k.

**What stock cnss2 tells the firmware** (from `vendor_dlkm` modules, no
device needed):
- QMI tables in `wlan_firmware_service.ko`: host capability TLVs go up to
  0x2E (ath11k sends 0x10-0x1C); `wlan_cfg` adds 0x15-0x17. But
  `cnss_wlfw_host_cap_send_sync` only fills client count, wake MSI,
  cal_done, an IOVA range and a feature list.
- `Host BDF config: HW_XPA: %d CalDB: %d` is logged in
  `cnss_wlfw_bdf_dnld_send_sync` from the BDF download **response**, TLV
  0x10 `host_bdf_data` (u64), bit 0 = HW_XPA. The firmware reports from the
  BDF whether the board has an external PA. cnss2 only logs it.
- `ant_from_macloader`: Samsung's macloader passes an antenna setting to
  cnss2 (most likely the `.elf1/.elf2/.elf10` selection).
- Next step needs the tablet in One UI: `tools/gts9p/android-wifi-capture.sh`
  restarts Wi-Fi as root and saves cnss2's kernel and IPC logs (MACs and
  SSIDs scrubbed).

**Stock bring-up captured** (owner ran `android-wifi-capture.sh` on One UI;
logs in `device-info/info/wifi-capture/`, kept out of the repo). Wi-Fi off
gives cnss idle shutdown; on gives idle restart. The order:
1. Host capability: 1 client, wake MSI, **`Calibration done is 1`**, IOVA
   0xa0000000+0x10010000, **feature list 0x7**.
2. Target capability: chip 0x12, board 0xff, otp 0x440102, firmware
   `WLAN.HSP.2.0.c11-00358`. `Voltage for CPR: 800mV`, then an AOP message
   `{class: wlan_pdc, ss: rf, res: s2g.v, dwnval: 800}`.
3. REGDB, then an **INI download** (`wlan-connection-roaming.ini`, 664
   bytes), then the BDF (`ant_from_macloader 0`, so `bdwlang.elf`):
   **`Host BDF config: HW_XPA: 1 CalDB: 0`**.
4. M3, QDSS config (missing, ignored), FW init done, INI sync, WLAN config,
   mission mode, pin-connect result `pwr_pin 0x1 phy_io_pin 0x0 rf_io_pin 0x0`.

Stock tells the firmware that cold-boot calibration is done; it ran at
boot (that part of the log has rotated out). ath11k has cold-boot
calibration support but disables it for WCN6855 (`coldboot_cal_mm =
false`), so it sends `cal_done = 0`. That is the first lead for the 5 GHz
transmit failure: transmit-path calibration may never run. Next: ath11k
modules with `coldboot_cal_mm = true` (and firmware restart after
calibration) for WCN6855, loaded by hand on the tablet.

**Cold-boot calibration test** (ath11k built out of tree with
`coldboot_cal_mm = true` and `cbcal_restart_fw = true` for WCN6855,
stripped and signed with the build's module key, because lockdown is in
integrity mode; loaded by hand, nothing flashed):
- HSP.1.1-04866.5 + Samsung `bdwlang.elf`: the firmware boots twice
  (calibration, then mission mode), no timeout warning, up after 15 s. The 5 GHz
  per-chain receive swaps (`[-44, -67]`, before `[-60, -44]`), but sends still
  fail, 58 of 74. **Not the fix.**
- HSP.2.0.c11-00358 (stock) + Samsung: still `firmware crashed:
  MHI_CB_EE_RDDM` ~2 s after `wlp1s0` appears, after `failed to set wmm
  params: -11`. The runner rebooted cleanly. Calibration does not cure the
  HSP.2.0 crash either.

## 2026-11-15: Wi-Fi, getting Samsung's HSP.2.0 firmware to run under ath11k

Test modules: ath11k built out of tree from a copy (diff in
`docs/wip/ath11k-hsp20-experiments.patch`, not part of the build),
with `CONFIG_ATH11K_DEBUG` forced on, stripped and signed with the build key,
loaded by hand by `modtest.sh` (debug mask 0x272: WMI, MAC, boot, QMI,
regulatory). The HSP.2.0 set is the image's
`/usr/lib/firmware/gts9p-wlan-samsung` (amss/m3/regdb from the tablet +
`bdwlang.elf`).

Bisecting the crash:
- NetworkManager stopped, interface left down: **no crash** in 45 s.
- `ip link set up` alone: crash ~11 s later, after `vdev create`, vdev params
  (NSS, encap/decap, RTS), STA power-save params, slot time, preamble and
  `VDEV_SET_WMM_PARAMS`. HSP.2.0 also sends an event ath11k does not know
  (`0x38008`, WMI_GRP_PROTOTYPE).
- Module switches added to skip vdev params by id, power save or WMM:
  skipping all of them → no crash; skipping only the vdev params → crash;
  **skipping only WMM → no crash**. The trigger is `WMI_VDEV_SET_WMM_PARAMS`.
- Sending default EDCA values for not-yet-configured ACs: still crashes.
  Deferring WMM until `vdev up` (as qcacld does): HSP.2.0 scans, starts the
  vdev on 5 GHz and **associates**, then crashes on the 11ax MU-EDCA variant
  of the same command; with MU-EDCA disabled it crashes on the deferred
  legacy WMM right after `vdev up`. So it is the command itself in any
  state.
- qcacld builds the command identically (`send_process_update_edca_param_cmd_tlv`
  in `qca_cld3_qca6490.ko`: outer and inner TLV tag 0xc7, inner length 0x18,
  same field order; ath11k's `WMI_TAG_VDEV_SET_WMM_PARAMS_CMD` is also 0xc7).
  The format is not the problem; applying it faults in firmware. The dump
  names the fault each time: `ExIPC: Exception recieved tid=1a
  inst=17be7d0 cause=7003` (data TLB miss at the same instruction).
- **WMM never sent** (`gts_skip_wmm=1`): HSP.2.0 stays up, NetworkManager
  joins the 5 GHz network and gets an address, receive −40 dBm (`[-39,
  -58]`). But sends still fail (67 of 121), as on HSP.1.1-04866.5 with the
  same BDF. Stock Android sends fine with this exact firmware and BDF, so the
  5 GHz transmit problem is a host-side difference, not firmware.
- IOVA window: stock tells the firmware `iova 0xa0000000 size 0x10010000`;
  ath11k's segments sat at 0xfaffc000-0xff000000. With a DMA limit of
  0xafffffff (`gts_iova_window=1` on ath11k_pci) they move to
  0xae000000-0xae800000, but HSP.2.0 still crashes on WMM. Ruled out.
- HSP.2.0 without WMM on **2.4 GHz**: TCP 93 Mbit/s receive, 66 Mbit/s send
  (HE-MCS 11, 2 streams). Samsung's firmware works under ath11k on 2.4 GHz.
- 5 GHz with HE switched off for 5 GHz only (`gts_no_he=1`; 6 GHz needs HE
  or cfg80211 refuses to register): VHT, sends still fail (23 of 32). Not
  HE-specific. Receive −33 dBm (`[-33, -59]`).
- Per-chain picture under HSP.2.0: 5 GHz chain 0 strong (−33), chain 1
  weak; 2.4 GHz chain 1 strong (−14), chain 0 weak (−77). One good antenna
  per band.
- `btcoex_cont_config` (started by Android when the driver loads) only
  enables BT-coex contention debug info. Not relevant.
- Samsung `.elf1` (chain 0 only) on HSP.2.0 at 5 GHz: receive −37 dBm on
  the single chain, sends fail 48 of 61. Chain 1 only (`.elf2`) could not
  associate. Both 5 GHz transmit chains fail; it is not one bad path.
- **HSP.1.1-04866.5 + reference BDF at 5 GHz: sends work** (4 of 210
  failed), receive weak (−83, `[-86, -87]`). So the transmit failure follows
  the BDF, not the firmware: the reference BDF gives working transmit and
  weak receive; Samsung's and Hamoa's give strong receive and failing
  transmit. Samsung's BDF declares an external PA (`HW_XPA: 1` in stock's
  log). Reading: the external 5 GHz front-end's receive side works, its
  transmit side (XPA) is not enabled or biased under Linux, while stock
  Android enables it with the same firmware and BDF.
- No amplifier regulator or GPIO in the stock DT (only WLAN_EN on GPIO80,
  the cnss supplies the port already sets). The FEM is driven by the
  QCA6490's own pins, so what enables it must be something the host sends.
- Bluetooth soft-blocked (rfkill): no change (15 of 19 failed). Not coex
  with an active BT radio.
- Stock's `wlan-connection-roaming.ini` (sent to the firmware at start) is
  roaming and DTIM settings only.

**Stock WMI command sequence captured** (owner, One UI; qcacld's debugfs
`qca6490/WMI_SOC0_PDEV0/wmi_command_log` keeps 1024 entries but prints the
last 100, and the directory is re-created at each chip power-up, so
`tools/gts9p/android-wmi-init-capture.sh` polls it across a power-up; 1050
snapshots merged into 402 commands from `WMI_INIT` to the connected state;
raw data in `device-info/info/wmi-init/`, out of the repo). Names from
Qualcomm's `wlan-fw-api` `wmi_unified.h` (android.googlesource.com).
Commands stock sends that ath11k does not, among others:
`WMI_PDEV_FEATURESET_CMDID` (right after INIT), `PDEV_SET_PARAM` for
coex/retry/stats params (0x90-0xe4: smart/alternative chainmask scheme 0,
ABG_MODE_TX_CHAIN_NUM 0, PCIE_HW_ILP 1, ...), `TXPOWER_LIMIT2G/5G = 0x11e`,
`VENDOR_OUI_ACTION` x10, `COEX_CONFIG` x8, `PDEV_SET_MAC_CONFIG`,
`VDEV_CHAINMASK_CONFIG` (2/2/2), `VDEV_SET_GTX_PARAMS`, and
**`WMI_VDEV_SET_TPC_POWER_CMDID` right after `VDEV_START` on 5 GHz**
(vdev 0, psd 0, **eirp 30 dBm**, power type 0, plus a per-channel list).
ath11k sends TPC power only for 6 GHz. Hypothesis: Samsung's/Hamoa's BDF
leave transmit power to the host's TPC command (the reference BDF does
not), so without it 5 GHz transmit has no valid power. Test switch
`gts_tpc_5g=<dBm>` added: one non-PSD level per bandwidth (20/40/80 MHz
centres), EIRP = min(regulatory max, value).
- `gts_tpc_5g=30` on HSP.2.0 + Samsung (WMM held back): the command goes out
  after vdev start (3 levels, 80 MHz), the STA associates on 5 GHz
  (receive −37 dBm), but the 4-way handshake times out after 10 s (EAPOL
  replies never reach the AP; wpa_supplicant reports WRONG_KEY). 5 GHz
  transmit is still broken. **TPC power alone is not the fix.**
- Still unexplored from the stock sequence: `PDEV_FEATURESET`,
  `PDEV_SET_MAC_CONFIG`, `COEX_CONFIG` x8, the pdev params 0x90-0xe4,
  `VDEV_SET_GTX_PARAMS` (green TX), `VENDOR_OUI_ACTION`, and the contents of
  `WMI_INIT` itself (resource config, host capabilities), which the log
  shows only by its first words.
- Stock-settings replay (`gts_replay=1`: the 31 pdev params, 23 vdev
  params, 3 SMPS params and 8 COEX_CONFIG entries from the capture, coex
  args 3-6 unknown so sent as 0): all accepted, but the STA then never
  associates on 5 GHz and loses 2.4 GHz too (watchdog reboot). Something in
  the replay, likely a coex entry with guessed args, breaks the link. Not
  pursued further.
- **HSP.1.1-03125 + Hamoa BDF at 5 GHz:** receive −40 dBm, sends fail 40 of
  54. So with every firmware, every BDF that sets up the external
  front-end (Samsung, Hamoa) fails to transmit under ath11k, and the
  reference BDF transmits. A "-64 dBm group" upstream BDF is therefore no
  shortcut either.
- Cold-boot calibration without the firmware restart
  (`cbcal_restart_fw = false`): calibration completes ("cold boot
  calibration done"), then the firmware crashes entering mission mode. The
  restart variant was already tested (no change). Reverted to restart.
- Bluetooth NVM: Linux loads `qca/hpnv21g.bin` (no board id from the
  controller); the `hpnv21g.b9a/.b9b/.baa/.bb7/.bb9` variants belong to other
  board ids (`.bb9` differs from `.bin` in 6 bytes). No lead.
- Regulatory: `iw reg set 00` does not reach the firmware (self-managed
  regd; no `reg Country 00` event). Test invalid; result unchanged (74 of
  101 failed).
- Observation: association always succeeds (auth/assoc are management
  frames, retried up to 15 times), while data frames (EAPOL, DHCP) mostly
  fail. Consistent with a very weak 5 GHz transmit signal, not a frame
  format problem.

Status at the end of 2026-11-15: 5 GHz transmit with front-end BDFs is
still broken under ath11k. Leads left: the full `WMI_INIT` resource config
and `PDEV_FEATURESET` payload (qcacld's log shows only 4 words; needs
disassembly of qcacld's `send_init_cmd_tlv`/featureset sender), the
`PDEV_SET_MAC_CONFIG` command, and bisecting the replay set without the
guessed coex entries.

## 2026-11-15 (later): the 5 GHz front-end field in the BDF

**HSP.1.1-04866.5 accepts spliced BDFs** (the reference with Samsung's
bytes in some regions), unlike 03125. `rxbisect.py` minimised the set of
Samsung regions that gives strong 5 GHz receive (5200 MHz scan > −60 dBm;
good ≈ −37, bad ≈ −86, very clean): 16 tests, result **one region, 263:
24 bytes at payload 0xcc67**. Reference + that region: receive −35 dBm,
and 5 GHz **transmit fails** (88 of 165), exactly like Samsung's whole
file. So this field switches the 5 GHz external front-end on (LNA and PA
path together). Differing bytes (ref → Samsung): 0xcc67 00→01, 0xcc6e
10→00, 0xcc72 00→01, 0xcc74..0xcc78 `77 80 00 6f 01`→0, 0xcc7a b6→36,
0xcc7e 00→0a. Next: which of these bytes the receive gain needs, and
whether a subset gives strong receive with working transmit.
- Byte-level: of the 9 differing bytes, **0xcc77 alone** (reference 0x6f →
  0x00) gives the strong 5 GHz receive (−37 dBm); the other 8 alone do
  nothing.
- **Reference + 0xcc77=0 at 5 GHz: receive −36 dBm, link 1020/960 Mbit/s
  (HE-MCS 10/9, 2×2, 80 MHz), 2 of 131 sends failed.** 5 GHz works.
- Better for both bands, **z1** = Samsung's bdwlang.elf with the reference
  front-end field (0xcc67, 24 bytes) and 0xcc77=0: 5 GHz receive −35 dBm,
  rx HE-MCS 9 / tx HE-MCS 11 (1200 Mbit/s), 1 of 123 failed; 2.4 GHz TCP 88
  down / 60 up (Samsung-level).
- TCP to the laptop at 5 GHz: 110-270 down, 40-60 up. Latency is the limit:
  tablet → router 4 ms with power save off, but tablet ↔ laptop 27-90 ms
  with 100-250 ms spikes (power save on the tablet, and the laptop's
  MT7925 power save). To measure with the laptop's power save off.
- Packaged (`7ae2902`): `fetch-wcn6855-firmware.sh` also fetches
  `nfa765/{amss,m3}.bin` at linux-firmware `b56c03b6` (pinned hashes);
  `patch-release-rootfs.py` builds z1 (`gts9p_bdf`) from the tablet's own
  bdwlang.elf and the pinned reference entry, byte-identical to the tested
  file.

## 2026-11-15: Wi-Fi confirmed by the owner

Update `ubuntu-26.04-sm-x810-dev-update-00b6910.zip` (HSP.1.1-04866.5 +
the gts9p BDF; overlay `amss.bin` and `board-2.bin` checked byte-identical
to the hand-tested files). The owner: "it WORKS correctly, the connection is
great, its fast. and works just as well as it does on oneui."

Everything about Wi-Fi is now condensed in [wifi.md](wifi.md), and the test
tools are in `tools/gts9p/wifi/` (generalised from the session scripts:
no network names, BSSIDs, passwords or user paths; those come from the
environment).

## 2026-11-15: GTK 4 holes, Quick Settings buttons, sensors

Owner's next list: GTK 4 glitches, disappearing Quick Settings buttons,
sensors with a Galaxy Companion page; then night light, then DisplayPort,
then the "off after sleep" shutdowns.

**GTK 4 holes.** Screenshots showed tile-shaped holes in switch tracks and a
checkerboard in a translucent bar (Galaxy Companion, Settings; worst while
scrolling, not seen in Files or Firefox). GNOME's screenshot API refuses
other callers, so frames were captured through Mutter's ScreenCast API and
PipeWire (`tools/gts9p/render-test/grab.py`). A live test window of animated
libadwaita switches (`gsklive.py`) reproduces it as dashed row separators;
`holes.py` counts the broken pixel rows per frame. A single-frame
re-render through GTK's own renderer is clean, so it is the live
partial-redraw path. Results (8 frames each): default Vulkan 9, `TU_DEBUG=noubwc`
9, `GSK_DEBUG=full-redraw` 3-9, NGL + `FD_MESA_DEBUG=noubwc` 3-5,
**`TU_DEBUG=sysmem` 0**, `GSK_RENDERER=cairo` 0. So Turnip's tiled (GMEM)
rendering on the Adreno 740 (Mesa 26.0.8, GTK 4.22.4, libadwaita 1.9.1).
Fix: `usr/lib/systemd/user-environment-generators/60-gts9p-turnip-sysmem`
adds `TU_DEBUG=sysmem` to the user session on `samsung,gts9pwifi` only
(keeps an existing `TU_DEBUG`). GL apps (Firefox) are unaffected.

**Power-mode button.** In every boot GDM's request to start
power-profiles-daemon timed out, and in boots -1, -4 and -6 the user's
GNOME Shell started before the daemon (e.g. 79.6 s vs 97.4 s). Ubuntu's
unit has `After=multi-user.target`; the X910 v2.0.0 `ubuntu-gts9u-sensors-resume`
oneshot held that target 30-70 s. main already made it `Type=simple`; the
S9+ build overlays only listed files, so it is now added to `OVERLAY_FILES`.
Wider finding: comparing the repo's device package with the v2.0.0 rootfs,
about 25 later X910 fixes are not in the S9+ image (sleep mode, storage
health and failed-resume detection, RTC time, extension recovery, console
hold, ath12k sleep). To be addressed as its own change.

**Auto-rotate button.** SSC was ready before the session in every logged
boot and the recovery never failed (30 successes); no tablet-mode switch
exists (inputs: lid, pen, cover only). Not reproduced; check live next time.

**Sensors.** `ssccli`: magnetometer and compass work (and the accelerometer);
proximity and light fail with `UNKNOWN`. A preload shim that makes libssc's
board check pass shows the S9+ has the `auto_brightness` stream (CAPELLA
VEML3328 Light, on-change) and accepts the enable request, but no samples
arrived in 90 s while the owner covered and uncovered it. Needs a One UI
capture of the sensor HAL. Galaxy Companion gets a Sensors page (compass
dial, accelerometer, magnetometer, orientation, light), tested on the tablet:
live heading, 9.88 m/s² at rest. Gyroscope deferred by the owner.

### GTK 4: the second corruption (owner's test of `9126159`)

The owner: fewer glitches, but some remain on switches and text in Galaxy
Companion, Settings and the Files preferences. Checked: `TU_DEBUG=sysmem`
was in the environment of GNOME Shell and the apps. A session with
`FD_MESA_DEBUG=sysmem` added (compositor and GL apps untiled): still
glitches. Settings with `GSK_RENDERER=cairo`: clean (owner). With
`GSK_RENDERER=ngl`: glitches (owner).

A screen recording while the owner scrolled Settings showed the switch
tracks broken into exact 16×16-pixel blocks, some missing and some holding
stale content. A self-scrolling test window (`gskscroll.py`, 64 active
`Adw.SwitchRow`s) reproduces it; strips of the switch column across
frames (`strip.py`) were compared by eye, because an automatic hole count
(`switchholes.py`) misfires on switches clipped at the scroll edges.
Results: `TU_DEBUG=sysmem` broken switches in most frames; cairo clean;
`sysmem,flushall` clean (twice); `sysmem,syncdraw` clean; **`flushall`
alone clean**, and with the first test window `flushall` alone gives 0
broken separator rows (default 9). So both corruptions are stale reads
that a cache flush after every draw prevents, and the tiled-rendering
switch is not needed. The generator is now `60-gts9p-turnip-flushall`.

Mistake to avoid: the scratch directory still held the Wi-Fi era
`bisect.py` (no `__main__` guard). Python scripts run from that directory
that import `random` (numpy does) imported it as the standard `bisect`
module and ran Wi-Fi BDF tests on the tablet (one completed; each restored
the default firmware). The tablet ended on the default firmware, on
5 GHz; NetworkManager showed an "authentication required" prompt. The file
is renamed; analysis scripts now run with `python3 -I`.

### Sensors (owner's test)

Owner: compass drifts, accelerometer shows motion at rest. Measured at rest:
compass 5 Hz, ±0.05°, 0.09° change over 90 s (drift only while moving, the
owner then confirmed); accelerometer ~110 Hz, ±0.02 m/s² (Z 9.84);
magnetometer ~50 Hz, ±1.4-2.6 µT, field 100-116 µT (about twice Earth's, so
offsets are uncorrected; the fused rotation vector is the better heading
source). Galaxy Companion `f6101da` averages the last 0.5 s (headings as
angles). Light: with libssc's board check faked the owner covered and
uncovered the sensor during 90 s; no samples. Next: send One UI's
screen-state (615) and brightness (611) messages, or capture One UI.

Owner on update `798afba`: glitches gone, compass works better, sensors
fine, the power-mode and auto-rotate buttons present. Open from this list:
the ambient light sensor (no samples on the S9+).

## 2026-11-15: Night Light

Owner: Night Light does nothing. Kernel side fine: all three DPU CRTCs have
`GAMMA_LUT` and `GAMMA_LUT_SIZE` 1024 (read with libdrm via ctypes,
`drmModeGetCrtc().gamma_size` 1024 too); SM8550's DSPP declares the GC block.
Mutter's `GetCrtcGamma` returning an empty table only means no LUT was set.
With Night Light forced on (2700 K, all day), gsd-color reported
`NightLightActive` true and temperature 2700, but `GAMMA_LUT` stayed 0.
Mutter 50.1 `meta-color-device.c` `update_white_point` returns early without
an assigned colour profile, and for monitors Mutter builds that profile
from the EDID; colord logs "failed to get edid data: EDID length is too
small" for the DSI panel, and `colormgr find-device xrandr-DSI-1` showed no
profile. Assigning `/usr/share/color/icc/colord/sRGB.icc` as the default
(root, over SSH; polkit allows it for the active session) made Mutter
write the LUT immediately (`GAMMA_LUT` blob 114); the owner confirmed the
screen turned warm. Settings restored afterwards.

Fix: `usr/libexec/gts9p-panel-color-profile` (S9+ only) waits for colord's
DSI-1 device and assigns sRGB if it has no profile, run at login by
`/etc/xdg/autostart/gts9p-panel-color-profile.desktop` (no enabling needed,
unlike a user unit; the S9+ build runs no postinst). For an end-to-end test
the profile was removed again (`Device.RemoveProfile` over D-Bus; this
colormgr has no remove command), so the update must restore it at login.

Owner on `dd5c9b5`: Night Light "completely functional" (the login helper
restored the deliberately removed profile).

## 2026-11-15: USB-C DisplayPort, AUX dead after a failed early PHY init

Baseline `dd5c9b5`: with a USB-C to HDMI adapter (Identity 0bda:…, DP
VDO 0x00140045, pins C/E) and a USB-C monitor/hub (291a:8355, VDO 0x00000c05)
the tablet did **not** freeze (owner) but showed no picture. Kernel and
session logs were streamed live to the PC; TCPM's debugfs log
(`/sys/kernel/debug/usb/tcpm-8-0033/log`) showed Discover Identity/SVIDs/
Modes, Enter Mode, DP Status Update, DP Configure (ACK) and Attention.

With `drm.debug=0x104` and dynamic debug for the Type-C DP alt mode,
`msm_dp_bridge_hpd_notify status=1` arrived each time, then every DPCD read
failed: `dpu_dp_aux: 0x00102 AUX -> (ret=-110)`, "failed to read caps",
connector disconnected. Ruled out by measurement: the HPD deferral (its
suspend cycle had run at 23.9 s); orientation (owner flipped the plug, both
fail); the SBU/AUX switch (a 4 Hz root sampler of `/sys/kernel/debug/gpio`
showed GPIO183, active-low enable, going low during DP and GPIO180 following
orientation); stock DT (X810 and X910 `dp_display`, AUX pins, aux-cfg,
redriver and Type-C nodes identical apart from phandles; the X810's FSA4480
is disabled in stock too); L5B AUX pull-up rail enabled.

Cause, from this boot's log:

    [4.020748] gcc_usb3_prim_phy_aux_clk status stuck at 'off'
    [4.021226] phy phy-88e8000.phy.3: phy init failed --> -16
    [4.021498] phy phy-88e8000.phy.3: phy_power_on was called before phy_init

The fbdev's first detect calls `msm_dp_display_host_phy_init()` before the
USB side has brought the QMP combo PHY up. `msm_dp_ctrl_phy_init()` ignored
`phy_init()`'s -EBUSY and `phy_initialized` was set; the detect's
`phy_exit()` then decremented the PHY's `init_count` from 0 to -1. From then
on `phy_init()` only took it back to 0 without calling the init op (the
"called before phy_init" warning at every detect), so `qmp_combo_dp_init`/
`dp_aux_init` never ran again and AUX could not work until reboot.

Fix: `kernel/patches/msm-dp-check-phy-init.patch` (applied after the other
msm-dp patches in `build-mainline-kernel.sh`) returns `phy_init()`'s result
and sets `phy_initialized` only on success, so the next detect or HPD
retries. Kernel build log 17: config, signing certificate, Module.symvers,
release `7.2.9-dirty` and both DTBs identical to the previous build; the
update `ubuntu-26.04-sm-x810-dev-update-5014220.zip` (log 37) carries the
new kernel in `boot.img` with the appended gts9pwifi DTB. The same code path
exists on the X910, which did not report it (its early clock state may
differ); the change is harmless there. Pending: owner test of `5014220`.

Owner on `5014220`: picture on both the USB-C to HDMI adapter and the USB-C
monitor.

## 2026-11-15: suspend deaths, and the X910 fixes after v2.0.0

Journal survey on `5014220` (`boots.sh`): most boots hold exactly one
suspend, the panel recovery's `pm_test=platform` cycle; owner suspends
exited cleanly several times (boot -18: four more). Boots -14 (ended
10:34:53) and -5 (15:54:44) have no shutdown and truncated journals; the tail
saved from -5 earlier ends at `PM: suspend entry (deep)`. On the X910 that
exact signature was measured for the UFS PHY resume failure, whose evidence
is logged after the disk is gone (`docs/reference/resume-recovery.md`). Whether the S9+
deaths are the same fault is not proven: the v2.0.0 base's storage-health
hook writes no marker.

Upstream had no commits past the merge. The gap was twelve device-package
files changed after v2.0.0, the S9+ base, and never listed in the S9+
overlay. Now shipped by `812582f`: storage-health (pre-suspend marker with
the PMIC counter and charge), sleep-mode script and service (a marker left
at boot, with charge >= 20 % and < 2 days asleep, selects and remembers
s2idle), rtc-time (counter-restart fallback), console-hold, the
NetworkManager wait-online cap, the combined `org.gnome.Shell@.service.d`
extension-recovery drop-in, extension-failure, ath12k-sleep (inert on the
S9+) and gts9u-fingerprint-check. `sleep-mode` and `console-hold` are
enabled as the postinst does: `.wants` symlinks in the clean image (debugfs
`symlink`, read back as fast links) and `--enable-unit` in the update ZIP
(`ROOTFS-OVERLAY-ENABLE`). The deleted per-mode extension drop-ins are
overwritten with comments, since an overlay cannot delete files.

Tests: `test-sleep-mode.sh` 17/17 and `test-storage-health.sh` 14/14 under
dash on the tablet (this PC has no dash; run there, they failed only with
"dash: command not found"); `test-console-hold.py`, `test-rtc-time.py`,
`test-extension-recovery.py` pass. Build log 38: 349 files, read-back and
e2fsck clean; update `ubuntu-26.04-sm-x810-dev-update-812582f.zip`.
Pending: owner install, then either the next failed suspend (now recorded)
or a deliberate s2idle trial.

## 2026-11-15: adb debugging and Galaxy Companion Developer settings

Owner request: adb, off by default, Android-like approval prompt, a
Developer tab (USB debugging, revoke authorisations, wireless debugging).
Owner decisions: shell as the desktop user, plain wireless (no pairing
codes), prompts wait for the unlock.

Ubuntu resolute ships `adbd` 34.0.5-12build1 (universe). Its Debian patch
`adbd-don-t-require-authorization-on-Linux.patch` sets `auth_required =
false`, and the package enables a root `adbd.service` (USB and TCP 5555)
on installation: unusable as shipped. AOSP's authorization path is intact
underneath: adbd sends `PK<key>` over the framework socket
(`android_get_control_socket("adbd")`, which must be bound at
`/dev/socket/adbd`) and accepts exactly `OK`/`NO` (it `CHECK`s for no
payload); approved keys come from `/adb_keys` and `/data/misc/adb/adb_keys`.

Built: `scripts/build-gts9u-adbd.sh` (root, own arm64 chroot
`buildroot-adbd`) from the hash-pinned source, without that Debian patch,
plus `packaging/adbd/patches/gts9u-adbd-auth-socket-and-keys.patch`
(Linux-only `ADBD_AUTH_SOCKET` seqpacket socket 0600 and `ADBD_KEYS_FILE`).
First run failed (`No rule to make target ...adb_known_hosts.pb.cc`): the
`s/adbd` target needs `override_dh_auto_configure-arch` (protoc, output
dirs) first; fixed. Package `gts9u-adbd_34.0.5-12build1+gts9u1_arm64.deb`
(sha256 81d24a1d...fa8c), daemon only at `/usr/libexec/gts9u-adbd/adbd`,
`Conflicts: adbd`; runtime libraries are the archive's android-libbase,
-libcutils, -liblog (1:34.0.5-12build1), android-libboringssl
14.0.0+r45-3 and libprotobuf32t64 3.21.12-15ubuntu1.1, unmodified
(`gts9u-adbd.SHA256SUMS`). APT pin -1 on `adbd`/`android-tools-adbd`.

System (`packaging/gts9p`): `gts9u-adbd@<user>.service` (User=%i, state
`/var/lib/gts9u-adbd/<user>/adb_keys`, socket
`/run/gts9u-adbd/<user>/auth.sock`), root `gts9u-adbd-gadget` (configfs
gadget `gts9u-adb`, 18d1:4ee7, functionfs mounted for the user, binds the
UDC once ep1 exists) and `gts9u-adbd-run` (refuses USB-only without the
endpoint, since adbd falls back to TCP 5555 by itself). Galaxy Companion
`bd3994d`: Developer page, `galaxy-companion-adb` (pkexec, active
session, user from PKEXEC_UID), `galaxy-companion-adb-agent` (started by a
graphical-session.target drop-in). `test-adb.py` 17/17; other Companion
tests unchanged from baseline.

Measured on the tablet with the built daemon from a temporary directory as
uid 1000, TCP 15555 only, a scripted stand-in agent: first prompt answered
NO → `unauthorized`; second OK → `device`, `adb shell id` uid 1000, HOME
the user's; fingerprint matched the PC key's MD5; key in ADBD_KEYS_FILE
with no agent → connected without a prompt; emptied file, no agent →
`unauthorized`. Stopped afterwards, port closed. Update
`ubuntu-26.04-sm-x810-dev-update-15de395.zip` (log 40). Pending: owner
install; USB gadget, on-screen prompt and the Companion page.

## 2026-11-16: Auto Rotate disappears after a resume

Owner: the Auto Rotate quick-settings button vanished around 07:35, the
moment of a resume. GNOME 50 shows it while Mutter's
`PanelOrientationManaged` is true (`systemActions.js`; the Shell's own
`_sensorProxyAppeared` is no longer called). Measured: DisplayConfig
`PanelOrientationManaged` false while iio-sensor-proxy's
`HasAccelerometer` was true. With Shell unsafe mode enabled briefly by the
owner (turned off again afterwards): seat `touch_mode` true, DSI-1 builtin,
`get_orientation_manager().has_accelerometer` **false**. Ruled out: no
pointer in Mutter's seat (a stale "Keyboard K380 Keyboard" remains, type
keyboard), no RemoteDesktop/ScreenCast sessions, libinput holds only the
boot-time event nodes.

Cause: `ubuntu-gts9u-sensors-resume` restarts iio-sensor-proxy after every
resume. The proxy owns its bus name before `name_acquired_handler()`
discovers sensors, and SSC discovery spins the main context; dbus-monitor
during a restart shows Mutter's GetAll answered with
`HasAccelerometer false` and no PropertiesChanged afterwards, because
`send_dbus_event()` signals only clients that claimed a sensor and Mutter
claims only after seeing an accelerometer. At boot GNOME starts after the
proxy has finished, which is why the button is there until the first
resume. The same restart with the session running reproduces it at will.

Fix: `packaging/sensors/announce-sensors-after-ssc-discovery.patch`
broadcasts the Has* properties once discovery has opened the drivers
(after `fix-early-ssc-claim-race.patch`); iio-sensor-proxy `3.9-gts9u5`.
Compiled on the PC with `gcc -fsyntax-only -Wall` (clean); the arm64
package build and the owner's test are pending. The bundle takes the
rebuilt daemon through `ISP_DEB`.

Built `iio-sensor-proxy_3.9-gts9u5_arm64.deb` (sha256 a61b1e64...df8d3;
libssc 0.4.4-gts9u4 and hexagonrpcd 0.4.0-gts9u1 rebuilt unchanged) after
two build-host fixes: chroot commands now get Ubuntu's PATH (sudo on an
Arch-based host omits /usr/sbin, so `ldconfig` was missing), and the
`.deb` is made inside the chroot when the host has no dpkg-deb. On the
tablet, with the session still holding Mutter's stale `false`, the patched
daemon run as a transient unit in place of the service: DisplayConfig
`PanelOrientationManaged` false before, true one second after. Update
`ubuntu-26.04-sm-x810-dev-update-7adc079.zip` (log 41) carries the same
daemon (sha256 6adc5a11...4dfe). Pending: owner check that the button
survives a suspend.

## 2026-11-17: Galaxy Companion redesign (Roadmap item 1)

Owner request: a GNOME Settings layout (sidebar instead of the bottom
switcher bar, a search at the top left of the sidebar whose results show
in the sidebar), battery health and charge cycles if possible, no app
updates on Home. Tablet access from now on over adb (USB) instead of SSH.

Galaxy Companion `37cd8bb`: `navigation.py` puts the pages in an
`Adw.NavigationSplitView` (sidebar header: search button, title, About;
content header: page title; collapses below 600sp). The search walks every
visible `Adw.PreferencesGroup`/`PreferencesRow` title and subtitle on every
page when it runs and matches word prefixes ignoring case and accents
(`GLib.str_match_string`); choosing a result opens the page, scrolls to the
row and highlights it. Home's Galaxy Companion update section and the
weekly app-release check are removed (`app_update.py` kept for the
rework). Fixed on the way: the Developer page's "IP address & port" title
was parsed as markup and lost.

Tests: `test-navigation.py` 7/7 on the tablet (widget tests need a
display; 5/7 run, 2 skipped, on the PC); the narrow-window test in
`test-home-and-app-update.py` rewritten for the split view. Whole suite on
the tablet against the committed tree: same results except
home-and-app-update now passing. `test-led-and-charge-limit` reorders
and saves the session's real `led-rules`, so a second run starts from a
different order; reset to defaults afterwards (the S9+ has no LED page).
Screenshots of the working copy in the owner's session confirmed the
sidebar and search results.

Battery health and charge cycles: not possible yet. The S9+ battery driver
exposes `charge_full_design` but no `cycle_count`, `charge_full` or health,
and Samsung's downstream SM5714 fuel-gauge source, which would say whether
the chip keeps either, is not in the reference trees; on One UI these
figures are kept by Samsung's battery service rather than read from the
gauge, as far as known. The Battery page's existing Health and Charge
cycles rows stay hidden while the driver reports nothing.

## 2026-11-17: ambient light sensor and automatic brightness

Cause of "no light samples": the S9+ runs the X910's HexagonFS sensor tree
(`/usr/share/qcom/sm8550/Samsung/gts9uwifi/sensors`). Motion parts match
(LSM6DSO, AK991x); the light sensor does not (X910 Sensortek STK31610, S9+
Capella VEML3328), so the DSP started no physical light driver.
`tools/gts9p/ssc-probe.py` (a raw QRTR/QMI-400 SSC client with hand-encoded
protobuf, validated on the accelerometer: 53 samples in 2 s) showed
`ambient_light` with no SUID and `auto_brightness` (SUID
0x2b64ee57bea84411/0x4f91fe8e66f4cd22, as on the X910) silent, also after
One UI's factory messages 615 [2,1,0] / [3,1] and 611 (both answered with
715). The S9+'s own One UI `vendor/etc/sensors/config` has
`{kailua_,}veml3328_*.json` where the X910 has `stk31610`.

Fix: this unit's One UI registry, copied from `persist` mounted read-only
(`ro,noload`, unmounted at once) to the private
`device-info/info/firmware/persist-sensors.tar` (`collect-device-info.sh`
now collects it too). `scripts/gts9p/s9p-light-registry.py` takes its 19
`veml3328_*` entries (factory calibration included) and the 3 VEML3328
configs, and extends `sns_reg_config` with those configs at timestamp 0 so
the DSP does not rebuild the registry. X910 entries stay (an update cannot
delete them; their driver finds no chip). `patch-release-rootfs.py` adds
the files when `persist-sensors.tar` is present. Test:
`scripts/gts9p/test-s9p-light-registry.py` (3/3, synthetic inputs).

Measured on the tablet (staged by hand first, root-only backup of the old
tree in `/var/lib/gts9p-sensor-backup/`, sha256 96a725bf...a413; restarting
sensorspd alone did not reload the registry; owner-authorised reboot):
`ambient_light` SUID 0x6e457699657dfab2/0x8454340c315e2db2 present,
iio-sensor-proxy `HasAmbientLight` true. With the owner's laptop screen at
the sensor driven by `brightnessctl`: raw stream ~3 Hz, 16-20 lux at 100 %,
1-6 lux at 1 %, 7-11 lux at 50 %; SensorProxy `LightLevel` followed step
for step. GNOME automatic brightness (`ambient-enabled` true): backlight
628/2047 in the light, down to 20-67 in the dark within seconds, back to
628 within half a second of the light returning; no oscillation observed.
Accelerometer and magnetometer unaffected.

## 2026-11-23: suspend battery drain and the shutdowns in sleep

State found: `force-light-sleep` set on 2026-11-16 (the first recorded failed
resume), so every sleep since has been s2idle. Light sleep does not avoid
the deaths: boots -14 (2026-11-16 21:47) and -8 (2026-11-19 18:39) end at
`PM: suspend entry (s2idle)` with nothing after it. UPower history: s2idle
drains 2.7-3.4 %/h (07:42-10:41 36 -> 28 %), about 190 mA.

Measured with mainline `qcom_stats` (built out of tree against the running
kernel and loaded by hand; the image does not ship it) over RTC-woken s2idle
cycles (`Timekeeping suspended for 118.565 seconds`, wakeup IRQ 21
`pm8xxx_rtc_alarm`; note cpuidle `s2idle/time` stops with timekeeping and
reads near zero, it is not the sleep length): APSS collapsed for the whole
sleep, but AOSD, CXSD and DDR never counted, not once since boot.

Causes found, in order:

1. **`sync_state()` never ran.** rpmhpd waited on `aaf0000` (videocc), the
   DDR/LLCC NoC (`interconnect-1`) on `24091000.pmu` (llcc bwmon) and
   `1dfa000.crypto` (QCE), the gem NoC on `240b6400.pmu` (cpu bwmon), and
   `1700000` on QCE. All are `=m` but not in the image, so they never
   probe. Until then the NoCs hold INT_MAX floors (summary showed
   2147483647 on L3, QUP, `llcc_mc`, `ebi`) and every RPMh rail its
   maximum. Forcing it live (`printf 1 > .../state_synced`, interconnects
   then rpmhpd) dropped `llcc_mc`/`ebi` to the real 4.08 GB/s and the next
   s2idle **entered DDR low power for the whole 118.8 s** (2.28e9 ticks);
   a later 47-minute sleep spent ~2860 s in it. Nothing broke. Fix: the
   S9+ DTS disables those four nodes (videocc, QCE, both bwmons); only
   `iris` references videocc and it is disabled. Compiled DTB differs
   from the running one by exactly the four `status` lines, phandles
   unchanged. `gcc`/`gpu_cc` still wait on the GMU, harmless with
   `clk_ignore_unused`/`pd_ignore_unused`.
2. **UFS clock reference leak.** `gcc_ufs_phy_ahb_clk`, the UFS
   core/AXI/unipro/symbol clocks and `tcsr_ufs_pad_clkref_en` (an XO child)
   had enable counts of 368, then 522, growing ~1 per 5 s. kprobes:
   a runtime resume with the link in hibern8 enables the lane clocks from
   `ufs_qcom_setup_clocks(on, PRE_CHANGE)` and again from
   `ufs_qcom_resume()`; the runtime suspend disables them once
   (`ufs_qcom_disable_lane_clks()` is guarded by `is_lane_clks_enabled`,
   the enable was not). So the UFS clocks and their XO reference could
   never turn off, which alone keeps the SoC out of CX collapse. Fix:
   `ufs-qcom-balance-lane-clocks.patch` (upstream code, 7.2.9).
3. **Rear HI847 powered forever.** The driver powers the module at probe
   and only off at remove; its MCLK1 kept the camera clock controller
   runtime-active, holding MMCX/MXC. Unbinding it released MXC (still no
   CXSD, because of 2). Fix: `hi847-power-off-for-system-sleep.patch`
   powers it off for system sleep when no stream holds it and back on at
   resume; running behaviour is unchanged.

Ruled out as the CXSD blocker (each tested alone, still no CXSD while 2
leaked): Wi-Fi unbound (link stayed D0) and Bluetooth UART unbound.

For the deaths: the kernel already mirrors its console into Samsung's
`sec_log` RAM ring, but rewrote it from index 0 at every boot.
`sec-log-keep-previous-boot.patch` copies the 2 MiB ring at probe to debugfs
`gts9p_sec_log_previous`; `gts9p-save-boot-log.service` saves it to
`/var/log/gts9p-boot-log/` (root-only, last 20 boots) and journals the
bootloader's reset records. Tested against the live ring through
`scripts/diagnostics/sec-log-snapshot`: the ring holds XBL records of past
boots (`PM: Reset by PSHOLD`, `Reset Type: Hard Reset|Shutdown`,
`PON by PWR key DEB`), so a new death adds a new record to compare.

Side effects of the tests, not faults: unbinding/rebinding Bluetooth left
it RAW until `ubuntu-gts9u-bluetooth-address.service` ran again; sleeps
entered through `/sys/power/state` skip GNOME's lock; after an RTC wake
the tablet suspends itself again when idle.

### Update 1dfc63c boot-looped; UFS lane-clock patch withdrawn

Owner: the boot screen appeared, then the tablet reset, several times; TWRP
reachable. The journal on `linuxroot` (mounted `ro,noload` in TWRP, files
pulled and read on the PC) ends all four crashed boots at the first
`PM: suspend entry (s2idle)`: three at `ubuntu-gts9u-panel-coldboot-recover`'s
`pm_test=platform` cycle, one at a real suspend. The new
`gts9p-save-boot-log` did run on each boot and saved the rings to
`/var/log/gts9p-boot-log/`: they hold no Linux text (XBL keeps its own index
and rewrites that region, so the kernel's console mirror does not survive
there), but the XBL record of each reset is `PM: Reset Type: Hard Reset`,
`ResetReason don't define case 0x0`, ABL `BootReason: 0`: a reset below
Linux, not a panic or a reboot.

Cause, from the code: in system suspend (`spm_lvl` 5, link off)
`ufs_qcom_suspend()` disables the lane clocks, then `ufshcd_suspend()` ->
`ufshcd_setup_clocks(false)` -> `ufs_qcom_setup_clocks(PRE_CHANGE)` ->
`phy_power_off()`, where `qmp-ufs-reset-serdes-before-power-down-gts9u.patch`
read-modify-writes `RX_INTERFACE_MODE`. With the leak, the leaked references
kept those clocks on; balanced, they were really off and the access hung
the bus. The leak was masking an ordering bug. The build script now
reverses the patch if a tree carries it and does not apply it. DTS, HI847
and the boot-log changes stay (each ran in the live tests: forced
sync_state, HI847 unbound, s2idle cycles).

### 49b8876 still boot-looped: back to a known-good kernel, tests made live

Owner: same loop with 49b8876 (UFS patch out). Journal again ends each boot
at the panel-recovery `suspend entry (s2idle)`, so UFS was not (or not the
only) cause. Left in that build and new in the suspend path: the DTS change
(videocc/QCE/bwmon disabled, so sync_state() at boot) and the HI847 sleep
hook. Neither had been tested in that form (live: sync_state forced after
boot; HI847 unbound, not suspended), so the next build cannot boot-loop
and both are tested live instead: the DTS is back to the pre-change one
(decompiled DTB identical), the HI847 hook is behind
`hi847.sleep_power_off` (default off, writable at runtime), and the sec-log
copy patch is withdrawn too (no Linux text survives in that region).
`ubuntu.previous` on the tablet was the first bad build, not the good one,
and the bundle script deleted every earlier update ZIP; it now keeps the six
newest.

### 3225342 boots; both suspects tested live

3225342 booted (the installer's "needs manual repair" was my leftover
`ro,noload` mount of `linuxroot` in TWRP, not damage: e2fsck -n "clean").
Tested live, each on the boot-time `pm_test=platform` cycle and a real
RTC-woken 60 s s2idle, with idle/sleep inhibited:

- `hi847.sleep_power_off=Y`: both pass; a clk trace shows MCLK1 disabled at
  suspend and enabled at resume.
- `sync_state()` forced on interconnect-1, 24100000, 1700000 and rpmhpd 7
  minutes after boot (with the HI847 hook still on): both pass; `ebi`
  4.08 GB/s instead of INT_MAX.

So build 2's resets came from sync_state() at boot (the DTS form) or the
sec-log copy, neither shipped now. What ships is the tested form:
`gts9p-sleep-power.timer` (60 s after boot, after the panel cycle) runs
`gts9p-sleep-power`, which forces those four and sets the HI847 switch.
Installed live first. The UFS lane-clock fix is unproven either way (build
2 looped without it) and waits for a self-reverting trial boot.

### Overnight on 10f0636, and the UFS fix as a switch

Owner put it to sleep at 21:28 (71 %, s2idle, unplugged) and woke it at
10:17 (~52 %): one unbroken 12.8 h sleep, DDR low power for 46195 s of it
(886.9e9 ticks, the whole sleep), CXSD and AOSD 0. About 1.5 %/h, half the
2.7-3.4 %/h before. No wakeups besides the owner's.

The UFS lane-clock fix comes back default-off: `ufs_qcom.balance_lane_clocks`
(0644) and `ufs_qcom.lane_clock_leaks` (0444, count). Off, the leak goes on
as before but is counted; on, the next lane-clock enable releases every
counted reference and no new one is taken. Second look at the 1dfc63c
theory: the runtime path also disables the lane clocks in
`ufs_qcom_suspend()` before `phy_power_off()` in `ufshcd_setup_clocks()`,
so if that order were fatal the leak-free kernel would have reset on the
first UFS runtime suspend, not at the first system suspend; and 49b8876
reset without the patch. The theory is probably wrong; the switch tests it
live.

### d190d1b: the UFS switch tested live

Booted fine. `lane_clock_leaks` was 10 at one minute after boot
(`gcc_ufs_phy_ahb_clk` at 13). Switched on: "releasing 12 leaked lane clock
references", leaks stayed 0, and with UFS runtime-suspended
`gcc_ufs_phy_ahb_clk`, `gcc_ufs_phy_axi_clk` and `tcsr_ufs_pad_clkref_en`
read 0 for the first time; a minute of runtime cycles, then the
`pm_test=platform` cycle and a 60 s s2idle all passed. So the 1dfc63c reset
was not the UFS order. `gts9p-sleep-power` now turns the switch on.

CXSD still 0 with it on. Clocks still enabled at s2idle entry (trace
replay): PCIe0 (Wi-Fi stays in D0, link up; `tcsr_pcie_0_clkref_en` is an
XO child), USB (`gcc_usb30_prim_master_clk_src`,
`gcc_usb3_prim_phy_aux_clk_src`, so gpll0), QUP wrap1 s7 / wrap2 s6 (debug
console, BT UART), LPASS.

## 2026-11-24: PCIe (Wi-Fi) and CXSD, first steps

With the UFS switch on, CXSD still 0; at s2idle entry PCIe0 (Wi-Fi in D0,
link up, `tcsr_pcie_0_clkref_en` an XO child), USB clocks
(`gcc_usb30_prim_master_clk_src`, `gcc_usb3_prim_phy_aux_clk_src` on gpll0)
and two QUP serial engines stay on. Owner chose to work on PCIe first, then
deep sleep, resets accepted.

- Wi-Fi unbound and removed from the bus, then a real 60 s s2idle: the SoC
  reset (log stops at the sleep).
- Also powered off (`pci-pwrctrl-pwrseq` unbound), Bluetooth and USB
  unbound: reset again; the root port still read 2.5 GT/s.
- Wi-Fi removed, `pm_test=platform` (no sleep): the screen came back, then
  the system froze; owner forced a restart. So the fault is in the
  suspend/resume path with the endpoint gone, not in sleep itself. The
  panel recovery cycle only unbinds (device stays on the bus) and is fine.

No Linux text survives these resets in Samsung's ring (searched every saved
copy for mainline-format lines: none), so the S9+ DTS now turns
`sec-pmsg@880900000` (2 MiB, Samsung's Android pstore area, unreferenced)
into a `ramoops` node: 1 MiB console, 256 KiB records. Kernel image
unchanged (98c7c388).

### PCIe D3cold: the root port is a "hot-plug slot"; CXSD still out of reach

`ramoops` in `sec-pmsg` registered but kept nothing across a test panic or
a clean reboot: the bootloader clears that region too (6c009c9's DTS change
is useless; to be reverted). An on-screen log instead (VT3, console
loglevel 8, `printk.console_suspend=N`) made the frozen case pass: timing.

Probes (kprobes with `pahole` offsets; lockdown forbids dynamic debug, BTF
args are unavailable):

- `dw_pcie_suspend_noirq` never took the D3cold path:
  `pci_host_common_d3cold_possible()` returned 0 at the root port (D0).
  Wi-Fi does go to D3hot (`pci_set_low_power_state(..., 3)` = 0).
- The root port is never prepared for sleep: `bridge_d3=0` because it is
  `is_hotplug_bridge=1 is_pciehp=1`. SLTCAP reads `0x0006007f` (HotPlug+
  Surprise+, PowerLimit 0 W): the controller's reset default, which the
  1_9_0 init path never writes. `pci_bridge_d3_possible()` refuses native
  hot-plug ports, so D3cold (and the XO-derived PCIe reference) can never
  go on any SM8550 using this path.
- Userspace config writes are blocked by lockdown (`setpci`), so
  `scripts/diagnostics/pcie-nohp` (test module) sets the DBI RO write
  enable, clears HPC|HPS (`0x0006001f`), restores it, and re-enumerates the
  root port: `hotplug=0 pciehp=0 bridge_d3=1`, Wi-Fi back in 10 s.
- After that, `pm_test=platform`, a real 60 s s2idle and a 60 s deep sleep
  all take D3cold (`ret=1`, both devices D3hot, `Timeout waiting for L2
  entry! LTSSM: 0x11/0x12`, non-fatal), the link retrains at resume
  (`PCIe Gen.2 x1 link up`), ath11k reloads its firmware and Wi-Fi is
  connected on return. No freeze, no reset.

CXSD still 0, in s2idle and in deep sleep, even with every Linux holder
removed in one test: PCIe in D3cold, USB and Bluetooth unbound, the debug
console UART unbound and its orphaned `se` clock reference dropped
(`scripts/diagnostics/console-clkdrop`; the console port keeps its clock
for good otherwise), SPSS stopped (separately: the ADSP). At s2idle entry
the APSS votes CX, MMCX and MXC 0 (kprobe on `rpmhpd_aggregate_corner`),
no clock under `xo-board` is on (trace of 0/1 transitions), and the cluster
enters its deepest state S1 each time. DDR low power is entered every
sleep. So what still keeps CX up is outside Linux's votes (another DRV or
an AOP/TZ condition). Next step to settle whether CXSD is reachable at all:
One UI's `/sys/power/rpmh_stats/master_stats` (per-master sleep) in
Android.

### One UI reaches CXSD; it runs the CDSP and the modem

One UI (root via Magisk, adb), 1048 s screen-off unplugged, downstream
`qcom_sleep_stats` in debugfs: **CXSD +737 s (3305 entries), AOSD +722 s,
DDR +742 s**. Remote processors running: SPSS, ADSP, **CDSP, MSS (modem)**,
even with `ro.radio.noril=yes`; CDSP and modem sleep the whole time. Ubuntu
runs only SPSS and the ADSP.

- CDSP under Ubuntu: `gts9u_cdsp` (X910 module, machine check changed to
  `samsung,gts9pwifi`; same regions 0x9c900000/32 MiB, 0x9e900000/512 KiB)
  boots `qcom/sm8550/cdsp.mdt` and the CDSP then sleeps continuously.
  CXSD still 0 with it, with D3cold, and with every Linux holder removed.
- Modem: firmware from the `modem` partition (vfat, mounted read-only and
  unmounted again), EFS (`modemst1/2`, `fsg`, `fsc`) as read-only `dd`
  copies served by an unpacked `rmtfs -s -o <dir>` (the packaged service
  would use the real partitions; nothing installed). `scripts/diagnostics`
  test module enables `remoteproc@4080000`; the firmware loads, then
  `glink-edge: failed to acquire IPC channel` (-EBUSY): IPCC sizes its
  channel table from the nodes enabled at boot, and the X910's 48-channel
  reserve is `samsung,gts9uwifi` only. The cleanup then oopsed in
  `qcom_glink_smem_unregister()` (an ERR_PTR left in `glink->edge`).
  Fixes: `ipcc-reserve-gts9p-runtime-channels.patch`,
  `qcom-glink-subdev-no-err-ptr-edge.patch`. The ramoops DTS is reverted.

Also found: the X910 notes (`docs/reference/npu-status.md`) describe a validated
deep-sleep UFS fix ("QMP stop-and-reset through `phy_reset()`, only from
the `UFS_SYSTEM_PM` suspend path", boot 2c802a54), but no such code is in
this repo or any branch; and the X910 UFS experiments in the tree are
`samsung,gts9uwifi`-only. Lead for the deep-sleep deaths.

### 792ea6c: the modem runs; CXSD still 0 with every processor up

Modem under Ubuntu: on the fixed kernel the firmware boots ("remote
processor modem is now up"), then the watchdog fired (`DOG detects stalled
initialization`): `rmtfs -s` had exited before the remoteproc existed, and
without `-s` it needs `/dev/qcom_rmtfs_mem1` (`CONFIG_QCOM_RMTFS_MEM=m`, not
shipped; built out of tree and loaded). Then the modem stays up and sleeps
(count 43 and rising), `tqftpserv` serving its config requests. With SPSS,
ADSP, modem and CDSP all running and sleeping as in One UI, PCIe in D3cold,
and USB, Bluetooth and the console off: CXSD still 0; DDR uses the same LPM
(0xd4) as One UI.

Other SM8550 projects (ROCKNIX PR 3636, retroforge-linux os-build issue 46,
same SoC in handhelds) list the CXSD holders they fixed: the PCIe root port
in D0 (theirs: `pcie_port_pm=force` + a PCIe0 GDSC change, "without it, a
suspend that takes the PCIe link down resets the SoC on wake"), the QCE
node holding interconnect sync_state, the UFS lane-clock leak (upstream
f07317a8d57f, same as ours), a stale GPU RPMh vote (upstream d9108bfdb746;
already in this tree) and the LPASS LPI pin controller holding
`LPASS_HW_MACRO`/`LPASS_HW_DCODEC` through system sleep (posted fix,
pm_runtime_force_suspend/resume as system sleep callbacks; their result:
collapse in 15 of 15 suspends). Those two LPASS clocks are on at s2idle
entry here too, and the pin controller reads runtime PM disabled
("unsupported"). `lpass-lpi-release-votes-in-sleep.patch` adds the fix
behind `pinctrl_sm8550_lpass_lpi.release_votes_in_sleep` (default off).

### a6bfab6: LPI switch works; the VA macro holds the same votes from probe

First boot of a6bfab6 reset once at the boot-time panel `pm_test` cycle,
then booted. Its only change from 792ea6c is the LPI patch, which returns at
once while its switch is off; not yet explained (watch for repeats: the
1dfc63c/49b8876 loops died at the same point, older journals show none).

`release_votes_in_sleep=Y` on the LPI pin controller: `pm_test=platform`
and a 60 s s2idle pass, audio still present (3 cards), and the controller
reads runtime "active" afterwards where it read "unsupported" before (its
runtime PM was left disabled). LPASS_HW_MACRO/DCODEC stay at 2: the other
holder is `va_macro` (6d44000), which enables both at probe and drops them
only at remove. `lpass-va-macro-release-votes-in-sleep.patch` drops them
for system sleep behind `snd_soc_lpass_va_macro.release_votes_in_sleep`
(default off).

### 7073898: CX collapse reached; the blockers were open GENI UARTs

7073898 booted without a reset. Both LPASS switches on: LPASS_HW_MACRO and
LPASS_HW_DCODEC now traced dropping to 0 for the sleep and coming back at
resume; `pm_test=platform` and s2idle pass, audio intact. CXSD and AOSD
still 0, also with D3cold, all four remoteprocs (ADSP, CDSP, MSS, SPSS)
running and sleeping the whole time, and the charger unplugged.

The `rpmh:rpmh_send_msg` tracepoint shows what the APSS DRV asks for in
sleep: the flush writes only BCM (interconnect) sleep/wake pairs. Every
other resource keeps its last active vote, because rpmh skips cache entries
whose sleep and wake values match. `xo.lvl` (0x300c0) was never written
across the sleep, so the `bi_tcxo` vote (clk-rpmh votes on prepare, sleep
set included) stayed on. Clock prepare/unprepare kprobes (tracefs,
`n=+0(+0(+0(%x0))):string dev=+0(+16(%x0)):string con=+0(+24(%x0)):string`)
replayed against a `clk_summary` snapshot leave three `bi_tcxo` children
prepared at the sleep flush:

- `gcc_qupv3_wrap2_s6_clk`: `898000.serial`, the Bluetooth HCI UART;
- `gcc_qupv3_wrap1_s7_clk`: `a9c000.serial`, the console (open by getty);
- `disp_cc_mdss_ahb_clk`: the DSI PHY `ae95000.phy`, which manages it with
  `pm_clk_add()`, and `pm_clk_acquire()` prepares a clock for good.

Why the UARTs stay on: `uart_suspend_port()` powers an open port off with
`pm(OFF)`, which in qcom_geni_serial is `pm_runtime_put_sync()`. During
system sleep that cannot suspend, because `device_prepare()` holds a runtime
PM reference on every device. A closed port was runtime suspended already,
so only open ports leak, and in normal use both are open.

Test modules (`scripts/diagnostics/geni-uart-sleep`: a dummy device
registered last, whose `suspend_late` force-suspends both UARTs after their
own `.suspend` has suspended the console and whose `resume_early`
force-resumes them; `scripts/diagnostics/dsi-phy-pmclk`: drops the PHY's
pm_clk entry). 60 s RTC-woken s2idle, two cycles each:

| set | AOSD | CXSD |
| --- | --- | --- |
| both modules | 60 s, 60 s | 60 s, 60 s |
| DSI PHY only | 0, 0 | 0, 0 |
| UARTs only | 60 s, 60 s | 60 s, 60 s |
| neither | 0, 0 | 0, 0 |
| UARTs, VA switch off | 0 | 0 |
| UARTs, both LPASS switches off | 0 | 0 |
| UARTs, LPI switch off | 0 | 0 |

So the DSI PHY's prepared clock does not matter, and CX collapse needs the
UART fix and both LPASS switches. After a clean reboot (no CDSP, no modem,
no D3cold, only what the image runs): LPASS switches alone 0 s; LPASS
switches + UARTs 58 s and 60 s of 60; adding D3cold 60 s and 60 s. Neither
D3cold nor the extra remoteprocs are needed. Bluetooth works after the
forced suspend (powered, a scan finds 13 devices), and the console getty
stays active.

Unrelated, older: `geni_i2c a90000.i2c: error turning SE resources:-13` in
bursts during sleeps (2920 in the previous boot), the touchscreen IRQ
(`fts1ba9`) firing while its I2C controller is suspended.

`geni-serial-release-in-sleep.patch` does the same in the driver behind
`qcom_geni_serial.release_in_sleep` (default off): after
`uart_suspend_port()` really powered the port down (`uport->suspended`, so
not for a wakeup-capable port or a console under `no_console_suspend`) it
calls `pm_runtime_force_suspend()`, and `pm_runtime_force_resume()` before
`uart_resume_port()`. The sleep-power timer now turns both LPASS switches
on; the UART switch stays off until tested live on that kernel.

### 62107b1: the UART switch tested live, then on by default

62107b1 booted once, no reset. The timer turned both LPASS switches on.
`qcom_geni_serial.release_in_sleep`, 60 s s2idle, Bluetooth on and the
console getty running: off 0 s AOSD/CXSD; on, after a `pm_test=platform`
cycle, 61/61, 60/60 and 61/61 s, no warnings, Bluetooth powered and
scanning, getty active. The sleep-power timer now turns it on too
(installed live on the tablet as well).

### Overnight: CXSD all night, still ~1.7 %/h

Overnight on 62107b1 (30 % at 21:30, 13 % at 07:45): CXSD accumulated
36 860 s of a ~36 900 s sleep, so the SoC side is done, yet the battery
still fell ~1.7 %/h (~165 mA of a 9800 mAh pack). What remains is off-SoC.

The driver exposes whole percent only and `current_avg` is a short window
that says nothing about sleep. A test module read the sm5714 gauge's raw
SOC instead (register 0x00 through the 0x8c/0x8d SRAM window, I2C bus 7,
address 0x71), which counts in 1/256 % (~0.38 mAh). That module is a
diagnostic and is not in the image.

15-minute s2idle, CXSD the full time in every run, raw SOC drop and the
implied current:

| run | drop | ~mA |
|---|---|---|
| baseline | 162 | 246 |
| touchscreen unbound | 88 | 134 |
| Wacom unbound | 62 | 94 |
| both unbound | 75 | 114 |
| baseline again | 150 | 228 |

So touch and Wacom each hold ~100 mA in sleep; the runs are too noisy to
say whether that adds. Rails still on at `machine_suspend` besides theirs:
speaker_vdd (four cs35l45), l10b (VA micbias), the WCN6855 PMU rails with
Bluetooth on, and l1b/l16b (always-on, no consumer).

`stm_fts1ba90a.sleep_power_off` (default off, uncommitted) releases all
contacts, disables the IRQ and both supplies in system suspend, and
powers back up from a work item on resume. Tested as a renamed module:
the regulator trace shows l12b and l14b disabled in `dpm_suspend` and
re-enabled on resume, the controller re-reads its chip id, and no
`error turning SE resources` bursts. But the 15-minute run read ~322 mA,
taken at ~10 % SOC, where the gauge's estimate is least trustworthy.
Needs repeating at a higher charge, against a baseline taken the same
hour.

Samsung's driver (Note 10 source, `wacom_select_survey_mode`) does not
leave the digitiser scanning with the screen off: it sends
`COM_SURVEY_TARGET_GARAGEONLY` (0x3b) and leaves with `COM_SURVEYEXIT`
(0x2d). Whether the folio lid report still arrives in that mode is
untested.

### The gauge cannot measure sleep; awake A/B instead

Repeating the matrix at 60 % (right after a charge) read 15338 at the
start and end of every one of five 15-minute sleeps: the sm5714 held its
estimate flat for ~78 minutes after the charger went away, sleeping or
awake. Its SOC is a model, and over a quarter hour it tells nothing; the
"~100 mA each" for touch and Wacom above, and the ~322 mA for the touch
switch, are that model and not the hardware.

Measured instead awake, screen on, mean of 40 `current_now` samples per
state, three alternating rounds (mA drawn from the battery):

| state | 1 | 2 | 3 |
|---|---|---|---|
| baseline | 708 | 700 | 706 |
| S Pen dock charging off (0xed) | 665 | 671 | 677 |
| Wacom survey, garage only (0x3b) | 712 | 715 | 714 |
| touchscreen unbound | 696 | 700 | 697 |
| Wacom unbound | 722 | 696 | 711 |
| Bluetooth on / rfkill blocked | 696/693 | 719/704 | 713/702 |

Only the pen charging is clearly above the noise: ~30 mA, and the driver
keeps it on all night since nothing here hears the pen's battery level
over BLE. `samsung_wacom_w90xx.sleep_charge_off` (c95de37, default off)
pauses it for system sleep; `stm_fts1ba90a.sleep_power_off` (aa4289d,
default off) is kept for the I2C error bursts, not for power. Both were
tested as renamed modules on the running kernel; they need the post-flash
live test before the sleep-power timer turns them on. That leaves most of
the ~165 mA overnight figure unexplained.

### 8be297b: light sleep only, deep sleep behind a Developer switch

Stress test, two runs (marker synced to disk before every cycle):

- **Run 1**, interleaved s2idle/deep/`pm_test=platform`: cycle 7, the 4th
  deep sleep, never resumed. It did not reboot by itself; it looked off until
  a forced restart. The journal of that boot ended 3 minutes before the
  marker did, because journald had not flushed. So a journal that "ends at
  suspend entry" does not say which sleep died.
- **Run 2**, light sleep only: 60 of 60 (48 real 30 s sleeps, 12 platform
  cycles). Three warnings: the S Pen charge work talking to a suspended I2C
  controller (fixed in 5f96387, freezable workqueue) and one `-EBUSY` from
  the dw9808 focus motor's resume.

Since the SoC reaches CX collapse in s2idle, deep sleep saves nothing here.
`ubuntu-gts9u-sleep-mode` therefore selects s2idle on every S9+ boot and
deep sleep only when `/var/lib/ubuntu-gts9u/allow-deep-sleep` exists. Galaxy
Companion's new Developer → Sleep switch creates and removes that file.

On 8be297b: `light sleep selected` at boot. `sleep_charge_off` and
`sleep_power_off` were turned on live and tested with a 20 s s2idle: touch
re-read its chip id and charging restarted, with no errors. The owner then
checked touch, the S Pen (hover and drawing) and the Developer page. The
sleep-power timer now turns both switches on (installed live).

### SMPS forced PWM in sleep: no saving; drain now ~0.9 %/h

All four SMPS that device tree puts in HPM (e4, g2, g4, g6) stay in PWM
through sleep, because mainline votes modes in the active-only set. The
diagnostic module `gts9p_vrmmode` voted AUTO for them in the sleep set only.
The test ran four 90-minute s2idle sleeps in turn, A (as shipped) and B (sleep
set AUTO), measured from the gauge's raw SOC (1/256 %, ≈0.383 mAh):

| Phase | SOC units | Drain | CXSD |
|---|---|---|---|
| A1 | −325 | ~82 mA | 5400 / 5407 s |
| B1 | −338 | ~86 mA | 5400 / 5407 s |
| A2 | −350 | ~89 mA | 5400 / 5407 s |
| B2 | −400 | ~101 mA | 5400 / 5407 s |

B is no better; the drift upward over the evening is in both. The switch stays
in the kernel, off (`qcom_rpmh_regulator.sleep_auto`, e1ea617).

The useful number is A: ~85 mA, about 0.9 %/h, half the 1.7 %/h of the night
before. That night ran without `sleep_charge_off` and `sleep_power_off`. Every
sleep resumed; no hang in 6 h.

### Radios in sleep: no saving; the gauge disagrees between nights

Overnight 2026-11-29/30, a fresh boot, six 75-minute s2idle sleeps in turn:
A (as shipped, Wi-Fi associated, Bluetooth on) and R (Wi-Fi and Bluetooth
soft-blocked). Every sleep resumed by RTC only, with 4500 of 4507 s in CXSD.

| Pair | A | R |
|---|---|---|
| 1 | ~168 mA | ~133 mA |
| 2 | ~122 mA | ~122 mA |
| 3 | ~129 mA | ~149 mA |

No difference between A and R, so the radios are not the remaining drain.

The level is not the evening's ~85 mA, though: raw SOC 40.0 % → 29.3 % in
7 h 33 min, ~1.4 %/h, at the same settings. Nothing woke the SoC more, so
either something outside the SoC differs from boot to boot, or the gauge's SOC
slope changes with charge level (40 % here, 47 % that evening). One number per
whole night, from charge to charge, is needed before chasing it.

## 2026-12-01: Fedora 45 phase 1 on the tablet

The phase 1 image (`fedora-45-sm-x810-090af83.zip`, built from `ad5a0a2`)
replaced Ubuntu in `linuxroot` by sideload. Android's boot set could not be
saved by the installer (the boot partitions held Ubuntu), so the owner's copy
(identical to the 13 November one) was put in
`/var/lib/gts9u-boot-sets/android` from TWRP, checksums verified.

**First boot: black screen.** `systemd-firstboot` prompted for a timezone and
root password on the text console before `sysinit.target`; nothing else
started. The boot journal (read from TWRP) also showed most `ubuntu-gts9u-*`
helpers failing with *Permission denied*: git stores them 0644 and the Debian
build had set their modes. Fixed on the tablet from TWRP (mask, `/etc/localtime`,
chmod) and in the build: `364673a` (timezone, mask), `8974567` (modes, plus a
postinst check).

**Second boot: GNOME Initial Setup, then:**

- Bluetooth: firmware loads, controller stuck at `00:00:00:00:5A:AD`. The
  address helper needs `hciconfig` (Fedora: `bluez-deprecated`); it then set
  `BC:32:…` but BlueZ 5.88 kept the null-address controller until restarted.
  Fixed: `b532be5`, `d4b1468`. Owner: pairing works.
- Galaxy Companion: `ModuleNotFoundError: markdown_it`, then *Settings schema
  … is not installed* (the port's trees are copied after the packages compiled
  the schema cache; the S9+ GSettings overrides were inactive for the same
  reason). Fixed: `b532be5`, `89473b5`. Owner: opens.
- Camera relays restarted every 2 s (no `v4l2-relayd` on Fedora), 224 times,
  each time rerunning the account service and two daemon-reloads. Now
  conditional on `/usr/bin/v4l2-relayd` (`b532be5`).
- S Pen libwacom file rejected by libwacom 2.19 (`i2c:056a:0000`); now
  `i2c|056a|0000`, size in mm, S9+ name (`b532be5`).
- Night Light did nothing; Mutter 51 logged `Page flip failed:
  drmModeAtomicCommit: Invalid argument` in bursts (140 at 21:45), and
  gnome-shell crashed once (SIGSEGV in `meta_onscreen_native_get_buffer_age`)
  after such a burst. With `drm.debug=0x1e` while toggling Night Light, every
  one of 124 failures logged `[CRTC:106:crtc-0] requires full modeset`:
  `msm-dpu-reassign-resources-with-encoder.patch` forces a modeset when CTM or
  GAMMA_LUT first needs DSPPs, and Mutter 51 sends colour-only commits without
  ALLOW_MODESET. On Ubuntu, Mutter 46 happened to set the first LUT in a
  modeset. `msm-dpu-reserve-free-dspps.patch` (`b8f09a5`) reserves free DSPPs
  at every modeset, falling back to none when another CRTC holds them.

Kernel build 32 (`out/kernel-s9p-dspp`): config, release (`7.2.9-dirty`),
signing key (`7C:3A:63:…:DC:B7`) and DTB (`20f79913…`) unchanged. Only
`boot.img` changed: `f09a4e94…` → `aafdc153…`. Written to `boot` with the
owner's authorization, read back identical, Ubuntu's saved boot set updated;
the previous image is in `/root/boot-backups/` on the tablet. After reboot
`crtc-0` holds `dspp[0]`/`dspp[1]`, and the boot had no rejected commits.
Owner confirmed Night Light, dark mode / Appearance, Bluetooth pairing and
Galaxy Companion. Earlier, two sessions had ended in resets when opening
Appearance or choosing dark mode (no pstore record); not seen since.

Performance mode appeared: Fedora ships `tuned-ppd`, not
power-profiles-daemon. Whether Power Saver still turns CPU boost off is not
checked. Still waiting for phase 3: sensors (auto-rotate), cameras,
fingerprint, adbd.

## 2026-12-01: Fedora phase 2, the device and kernel RPMs

`gts9p-device` (noarch) packs the device trees as `stage-device-tree.sh`
stages them: the Debian build's modes, the systemd presets (moved from
`rootfs/mkosi.extra`) and dnf's exclusions as a dnf5 drop-in
(`/usr/share/dnf5/libdnf.conf.d/80-gts9p.conf`, checked on the tablet to merge
with `dnf.conf`). None of its 236 files is owned by a Fedora package.
ModemManager is disabled by the preset (Wi-Fi-only tablet).

`gts9p-kernel` packs a kernel build's modules unmodified (no strip) and the
boot set in `/usr/lib/modules/KVER/android`, built by
`scripts/gts9p/build-boot-set.sh` with init_boot from Fedora's busybox RPM
(busybox-1.38.0-1.fc45, giving the same init_boot as phase 1). Its
`%posttrans` runs `gts9p-kernel-install`: only on an SM-X810 outside a chroot or
container; checks SHA256SUMS, partition sizes and headers; saves every
partition it will change to `/var/lib/gts9p-kernel/previous` before the first
write; writes with fsync and reads back from storage, restoring on mismatch;
updates `/var/lib/gts9u-boot-sets/ubuntu`. Never vbmeta or Android's set.

The image is now built from both (`ff0368b`), and the ZIP's boot set is
extracted from the kernel package inside it. Build: `fedora-45-sm-x810-ff0368b.zip`
(`b370b4a5…`), rootfs `f1662fdd…`; boot set identical to the tablet's
(`aafdc153…`, `ac0be069…`, `8bed35c9…`, `dcec1ada…`).

Installed on the tablet with the owner's authorization. The first
`gts9p-kernel` (677) refused before writing: `dtbo.img has the wrong magic`;
the port's dtbo has a zero header on purpose (appended-DTB route). Fixed in
`3e649b1`; `dnf upgrade` to 679 printed `boot partitions already hold
7.2.9-dirty`, the four partitions and the saved set kept their hashes, and
`rpm -V` is clean for both packages. A kernel that changes the boot set has
not been installed this way yet.

## 2026-12-02: Fedora phase 3, patched userspace (owner away)

All RPMs build in `scripts/build-rpms.sh` (rootless podman, Fedora 45 arm64),
which now offers the local repository to later builds. Fedora's rpmbuild
applies patches at fuzz 0; six Ubuntu-port patches needed fuzz or
`git apply --recount` and were regenerated to the same resulting trees.

**Sensors** (`libssc` 0.4.4, `hexagonrpc` 0.4.0, `iio-sensor-proxy` 1:3.9
with SSC). The DSP sensor registry tree (`usr/share/qcom/sm8550/Samsung/
gts9uwifi`) was missing from the phase 1 firmware tree;
`scripts/gts9p/extract-firmware-tree.sh` now makes the tree from the last
S9+ Ubuntu image (firmware byte-identical to phase 1, plus 29 MB of
registry). Started live two hours into a boot, SSC did not appear (`SSC QMI
Service not found`, as the X910 log records for late starts). After a
reboot: SSC service 400 at boot, `SSC ready after attempt 1`,
`HasAccelerometer=true` (orientation `normal`), udev mount matrix applied.
The proxy also reports `HasAmbientLight=true` at 104–105 lux, which Ubuntu
never had; whether it follows real light is for the owner to check.
Rotation direction not yet checked by the owner.

**Fingerprint** (`gts9p-qtee-static`, `libfprint` 1:1.94.100 with EL721,
`fprintd` 1:1.94.5, `gts9p-fingerprint`). The core patch was ported to
1.94.100's `drivers_info` build table; `%check` runs the driver's ten offline
tests (all pass). After a reboot: provisioning from the tablet's partitions,
`SPSS applications ready`, `Secure cache verified; fingerprint service
ready`, and `fprintd` lists the reader. Enrolment and unlock need the owner.

**Extensions.** All six port extensions were `OUT OF DATE` on GNOME 51.
The device ones declare 51 now. The fingerprint overlay needed three GNOME 51
changes (ShellUserVerifier moved to `gdm/userVerifier.js` and lost
`answerQuery`; `KeyboardManager.maybeHandleEvent` and
`Clutter.get_default_backend()` removed) and `gts9p-presented-bridge`
(Gts9uPresented for Mutter 51); it now loads in the GDM greeter without
errors. Galaxy Companion's own extensions are phase 4 (`spen-dock` uses the
removed `vertical` property).

**Cameras** (`libcamera` 1:0.7.2^53.g62d4bfc with its seven patches and the
tuning files, the PipeWire 1.6.12 libcamera plugin built alone, `v4l2-relayd`
0.1.2). After a reboot: `cam -l` lists all three cameras, the relays service
is active with `/dev/video21`–`23`, and `cam -c 1` captured the front camera
at 30 fps (35 MB frames through the GPU software ISP). Picture quality and the
two rear cameras in GNOME Camera are for the owner. `geoclue` timed out at
boot once (new; not looked at).

**Deferred:** the gnome-settings-daemon ambient-brightness patches (one needs
porting to 51.1) and the Mutter CRTC plane patch (external display layout
changes; needs porting and the longest build) until they are shown to be
needed on Fedora; `adbd`, whose Debian build needs Android libraries Fedora
does not package (libbase, libcutils, liblog, BoringSSL); fastfetch (Fedora's
is fine).

The tablet was kept awake with a temporary `systemd-inhibit` unit
(`claude-keep-awake`, at most 8 h) while the owner was away.

## 2026-12-02: Fedora phases 4–6, Wi-Fi address, SELinux kernel prepared

**Phase 4.** `packages/galaxy-companion` packs the submodule's committed tree
(Debian version 1:1.0.1, Debian build's modes); the image installs it. The
submodule moved to `04796fd` (GNOME 51 in all four extensions' metadata;
`spen-dock` sets `orientation` where St.BoxLayout has it). Installed on the
tablet, `rpm -V` clean, units enabled. On Fedora the dual-boot sets are
already named from os-release ("Fedora Linux 45 (Forty Five)"), and the
weekly update check returns at once (the S9+ profile has no port updates).
A headless GNOME Shell test of the user extensions was inconclusive (the
shell's names were taken on the session bus); they need the owner's session.

**Phase 6.** Installing Fedora over Ubuntu had lost Android's boot set.
`carry_android_set` (in the X910 source installer, so both S9+ ZIPs get it)
copies a complete saved set from the old root filesystem, read-only, to the
recovery's RAM before the new image is written, and `seed_boot_sets`
restores it. `scripts/test-carry-android-set.sh` covers it without a tablet
(three cases pass under sh; no mksh on the build host).

**Full image** `fedora-45-sm-x810-a2fa98b.zip` (`4e323e81…`), rootfs
`e36a6294…`: every phase 2–4 package, sensor registry tree, and the expected
units enabled. Built before the installer change and the Wi-Fi fix; not
installed.

**Wi-Fi address.** The tablet used a generated MAC: the helper's plain
`[connection]` section is read last by NetworkManager, after Fedora's
`[connection.22-wifi-mac-addr]` (`stable-ssid`). A named, device-matched
section (`c2bc58a`) fixed it after a reboot; the DHCP lease moved to
192.168.50.211 (the Ubuntu-era address), host key verified identical to the
one seen at .248 before updating known_hosts.

**CPU boost.** `ubuntu-gts9u-cpu-boost` returns at once on the S9+ (it acts
only on `samsung,gts9uwifi`), and the S9+ kernel has no boost frequencies:
Power Saver never changed boost on this tablet, on Ubuntu either.

**SELinux (phase 5, prepared).** `kernel/config/config-ubuntu-desktop.fragment`
lists selinux instead of apparmor in CONFIG_LSM (AppArmor stays built,
inactive). Kernel build 33 (`out/kernel-s9p-selinux`): config differs from
build 32 only in CONFIG_LSM and DEFAULT_SECURITY; release, DTB and signing key
unchanged. Packaged as `gts9p-kernel-7.2.9-703.gitc2bc58a.k1dd84195`
(`0bac619d…`), only `boot.img` changes (`12aa8060…`), kept in
`work/build/out/gts9p-rpms-pending` so no image picks it up untested. The
image now sets SELINUX=permissive; Fedora's selinux-autorelabel-mark flags
non-SELinux boots, so the first boot with this kernel relabels and reboots
once. Installing it needs the owner's approval (it rewrites boot).

## 2026-12-02: SELinux permissive, owner's parity tests

**SELinux.** With the owner's approval gts9p-kernel 703 was installed (boot
written and read back, previous images in /var/lib/gts9p-kernel/previous).
The running system still said `SELINUX=disabled` (installed from an image
before that change), so it was set to permissive and `/.autorelabel`
created. The relabel took 20 s and rebooted once; `getenforce` says
Permissive. Denials so far are few: journald `sendto` from nsresourced,
oomd and iio-sensor-proxy; NetworkManager reading
`/run/NetworkManager/conf.d/90-ubuntu-gts9u-wifi-address.conf`
(`var_run_t`); iio-sensor-proxy reading `/etc/passwd`. A policy module waits
for denials from fingerprint, cameras and suspend. `var-lib-nfs-rpc_pipefs.mount`
fails on every boot, also before this kernel.

**Sensors after the relabel boot.** hexagonrpcd exited at once with
`Could not find local interface sns_registry`: the DSP's registry load was
failing again. `akmlib.magcal.volatile` (magnetometer calibration, rewritten
by the DSP with fopen "w") was empty: the relabel reboot came while it was
being rewritten. Restored from the firmware tree; after a reboot the sensors
were back. `ubuntu-gts9u-sensor-registry` now keeps the last non-empty copy
of each registry file in `/var/lib/gts9u-sensor-registry` and restores a
file found empty (tested on a scratch tree; seeded on the tablet, 154 files).

**Owner's tests.** Rotation follows the tablet; the light sensor follows the
room; the Galaxy Companion extensions work; the cameras look as on Ubuntu.
The GTK 4 squares were back: `60-gts9p-turnip-flushall` was installed 0644,
because `stage-device-tree.sh` resets modes and only re-adds the bit for
libexec, system-sleep and `gts9u-*`. It now keeps every execute bit git
records; gts9p-device 706 has it 0755 and the session has
`TU_DEBUG=flushall`. Owner to confirm.

**Fingerprint enrolment fails.** The owner got one good read in 20. fprintd's
records: every contact inside the S9+ rectangle (x 858–892, y 2647–2685),
`touch-to-light settled; capturing` each time, then `sample result=39
coverage=2 accepted=1 steps=4:0,5:0,87:0,0:39`, and after about 20 contacts
`63:0 -> result 70` and `EL721 capture/final returned 70/0`. That is the
X910's old pattern (fingerprint-reader.md, "30 returned quality result 39,
one reached 2% coverage") when the capture did not see a lit finger.
`fod_mode` writes succeed (no driver error) and el721.c is unchanged since
the Ubuntu build that enrolled at once. Open question for the owner: did the
target turn bright while the finger was on it? The GDM greeter's overlay logs
"already disposed" errors at login (its 50 ms poll outlives the greeter);
harmless, to be cleaned up.

**Owner, later the same day.** The GTK 4 squares are gone. Fingerprint
enrolment now works and the finger unlocks, "still a bit overly picky":
this boot's records show 17 `sample result=0` against 25 `result=39` and one
`verify result=0` match. Nothing in the fingerprint stack changed between
the failed and the working attempt, only reboots (and the restored sensor
registry, the Turnip variable); the earlier failure stays unexplained.
Enrolling under permissive SELinux logged the denials the policy module
needs for fprintd (`fprintd_t`): `/run/gts9u-fingerprint*` (`var_run_t`,
create/rename/unlink, ~500 dir writes), `/var/lib/gts9u-fingerprint`
(`var_lib_t`), sysfs writes (`fod_mode`, `fod_rect`) and a `device_t`
character device (`/dev/tee0` or `/dev/k250a`).

## 2026-12-03: SELinux policy module

The owner exercised the tablet under permissive SELinux (cameras, suspend,
Bluetooth audio, Wi-Fi, Galaxy Companion, fingerprint, S Pen, rotation,
light). The audit log held denials for only four confined domains; the
port's own services (hexagonrpcd, pd-mapper, v4l2-relayd, the gts9u
helpers) run as `unconfined_service_t`, WirePlumber as `unconfined_t`,
bluetoothd confined but without denials:

- `fprintd_t`: `/run/gts9u-fingerprint` (lease/light files, ~800 dir writes),
  `/run/gts9u-fingerprint-ui/ready`, `/var/lib/gts9u-fingerprint`, the
  provisioned firmware in `/var/lib/ubuntu-gts9u/fingerprint`, `/dev/tee0`
  (`device_t`), and sysfs (`fod_rect` on 13-0049, `sensor_power` on
  egis-el721; checked as create because of O_CREAT).
- `iiosensorproxy_t`: `/etc/passwd`, `dac_read_search`, journal.
- `NetworkManager_t`: the Wi-Fi drop-in was `var_run_t`, because the helper
  creates `/run/NetworkManager` before NetworkManager does.
- `systemd_nsresourced_t`, `systemd_oomd_t`: journal `sendto` (Fedora's
  policy).

`gts9p-selinux` (packaging/selinux, packages/gts9p-selinux) adds types for
the fingerprint runtime and state directories and the secure devices
(`/dev/tee*`, `/dev/k250a`), the fprintd rules, read and watch for the
greeter's Shell (`xdm_t`, which runs the overlay), and the small allows
above. `ubuntu-gts9u-wifi-address` now runs `restorecon` on what it creates.
Installed with gts9p-device 713 and rebooted (still permissive): labels as
intended (`/run/NetworkManager` and the drop-in `NetworkManager_var_run_t`),
no denials since boot. Next: fingerprint at the greeter, lock screen and
sudo, then enforcing.

**Greeter fingerprint.** The owner: fingerprint works on the lock screen but
not at the login screen, on Fedora from the start. GNOME Shell 51
(`js/gdm/authServicesLegacy.js`) connects the fingerprint manager only when
`_reauthOnly`: fingerprint is offered for unlocking, not for the first login
(which also has to unlock the keyring). Upstream behaviour; left as is.
Lock-screen unlock under the new labels: `pam_fprintd` granted, no denials.

**Enforcing.** `SELINUX=enforcing` and a reboot: every port service active,
Wi-Fi on the EFS address, audio, sensors, fingerprint broker; no denials.
Images: `mkosi.postinst.chroot` keeps permissive, creates `/.autorelabel`
and `/var/lib/gts9p-selinux/enforce-after-relabel`, and
`gts9p-selinux-enforce.service` (in gts9p-selinux, preset-enabled) switches
to enforcing on the boot after the relabel. gts9p-device requires
gts9p-selinux. Both 715 installed on the tablet.

**S Pen Bluetooth.** Soon after the enforcing boot the owner saw the S Pen
not connecting. bluetoothd did not answer two `Connect` calls
(`S Pen connect failed: org.freedesktop.DBus.Error.NoReply`, 18:00 and 18:01);
galaxy-companion-spen-pairing then removed the bond and re-paired, and the
pen has been connected since. With `semodule -DB` (dontaudit off) there was no
denial for bluetooth_t or the helper, so SELinux is not the cause. Separately,
the helper fails once on every boot with `org.bluez.Error.Failed: Invalid
Index` (adapter not ready yet), and systemd restarts it. Both to look at with
the S Pen.

## 2026-12-03: reinstall, Galaxy Companion, reboot modes, splash, adbd

**Reinstall.** The owner installed `fedora-45-sm-x810-c08b91a.zip` (wiping
`linuxroot`). The first boot relabelled and `gts9p-selinux-enforce` switched
to enforcing as designed; the image already carried gts9p-selinux, gts9p-device
715 and fingerprint login. From now on changes reach the tablet as packages
(`dnf`), not reinstalls.

**Owner's parity tests** are in hardware-status (buttons, power off, suspend,
S Pen, dual boot with the Magisk module keeping TWRP, charge limit, audio, USB,
display, flashlight, vibration). Charging at 25 W with one charger only, as on
Ubuntu. Apple Magic Keyboard still fails (later).

**Galaxy Companion** (submodule `gts9p`, 31349a5..7af1120):
- Dualboot: every other system offers *Restart now* and *On next restart*
  (writes the set without rebooting); the running system then says which
  system starts next and offers *Keep this system*. `boot-status` reports
  `running` beside `current`.
- *Restart into* Recovery / Download mode, through
  `galaxy-companion-reboot-mode` (its own polkit action, no password). Shown
  only for modes some driver lists in `/sys/class/reboot-mode/*/reboot_modes`.
- Ubuntu wording removed (fingerprint page in six languages, system summary);
  the Updates page and the weekly checks only on apt-based systems.
- A Flashlight page (writes the LED, announces to the tiles' settings) and a
  GNOME page, shown only where gnome-shell is installed: Shell extension
  switches (Dual boot, Flashlight, S Pen dock tiles) and the on-screen
  keyboard haptics. Checked with captures of every page on the tablet.

**Reboot modes.** Samsung's `qpnp-power-on.h` (public kernel sources):
`PON_RESTART_REASON_RECOVERY = 0x01`, `PON_RESTART_REASON_DOWNLOAD = 0x15`;
`sec_debug.c` maps the "download" command to the PON reason only. The stock DT
keeps that reason in PMK8550 SDAM 2 (`0x7100`) byte `0x48`, bits 1-7, which is
exactly mainline's `nvmem-reboot-mode` cell in pmk8550.dtsi (recovery 0x01,
bootloader 0x02). Added `mode-download = <0x15>` in the S9+ DTS and built
`NVMEM_SPMI_SDAM` and `NVMEM_REBOOT_MODE` in (they were =m, and this port ships
no such modules). Kernel build 35, gts9p-kernel 724 (owner approved): the
`nvmem-reboot-mode` driver lists `recovery bootloader download`. Not yet
exercised: leaving recovery or Download mode needs the owner.

**Boot splash.** A Plymouth debug log showed `serial consoles detected,
managing them with details forced`: `console=ttyMSM0` made Plymouth use its
text details plugin on every display. `configs/vendor_boot/cmdline.txt` now
has `plymouth.ignore-serial-consoles` (in gts9p-kernel 724). The panel is dark
until the cold-boot recovery at about 29 s and GDM starts at about 32 s, so
the splash can only show briefly.

**adb.** `gts9p-adbd` repackages the adbd built by `build-gts9u-adbd.sh`
(Ubuntu's android-platform-tools with authorization kept) with the five Ubuntu
libraries Fedora lacks (Android libbase/libcutils/liblog, BoringSSL, protobuf
3.21) in `/usr/libexec/gts9u-adbd/lib` (RUNPATH `$ORIGIN`, kept out of RPM's
provides). The service and gadget scripts were already in gts9p-device. Test:
`galaxy-companion-adb set 0 1` started `gts9u-adbd@novawolf`, adbd listened on
5555, and `adb connect` from the PC was refused as `unauthorized` pending the
on-tablet approval; switched off again. Added to the image.

**Fingerprint unlock bug** (owner: a successful scan sometimes hides the
fingerprint and password prompts without unlocking): the reinstall removed
the earlier journals; needs a reproduction with a time.

**Owner, evening.** The splash shows. *Restart into* failed with "too many
arguments": systemd 262 dropped `systemctl reboot ARG`; the helper uses
`--reboot-argument=` now (galaxy-companion 120). Fingerprint: "failed to claim
fingerprint device". fprintd logged `no provisioned calibration` and fell back
to the development unit's: on the fresh install provisioning had written
`/var/lib/ubuntu-gts9u/fingerprint` after the first-boot relabel, as
`var_lib_t`, and enforcing SELinux denied fprintd `getattr` on `calib.dat`
(the old install ran permissive then). `restorecon` fixed it; the provision
unit now relabels after writing (gts9p-device 728). USB adb showed no prompt:
when the laptop was plugged in (20:46:55) the tablet took the host role (OTG
boost, xHCI started) although the connector has `try-power-role = "sink"`,
so the adb gadget never attached. To be looked at with the cable plugged in.

**Fingerprint unlock that hid the prompts.** Reproduced by the owner at
21:39:39: the scan matched and PAM succeeded (`grantors=pam_fprintd`), then
GNOME Shell logged `Exception in callback for signal: Unlock: TypeError:
verifier.finishMessageQueue is not a function` from the overlay's
`authParallel.js` (`finishPasswordImmediately`, wrapping the unlock dialog's
`finish`). GNOME 51 renamed the method `_finishMessageQueue`; the path runs only
while a password conversation and fingerprint messages are both pending, hence
"sometimes". The wrapper now uses whichever name exists and always runs GNOME's
own finish; the node test covers both (gts9p-device 731).

The owner confirmed fingerprint enrolment, Recovery/Download restarts and adb
over USB and wireless. The D-Bus API draft is
`external/galaxy-companion/docs/dbus-api.md`.

## 2026-12-03/04: Galaxy Companion D-Bus API (version 1)

Built while the owner was away, as agreed in docs/desktop-independent.md;
reference: `external/galaxy-companion/docs/dbus-api.md`.

- `api.py` adds versioned interfaces beside the old `Hardware` one on the
  session service: `Device1`, `Flashlight1`, `Battery1` (charge limit and
  fast charge through the polkit helper), `Pen1` (silo, tip direction, charge,
  `DockChanged`, `Button` for every S Pen gesture), `Haptics1`, `DualBoot1`
  (systems, running/next, reboot modes, switch) and `FingerprintTarget1`.
  `scripts/test-dbus-api.py` runs them on a private bus (9 tests).
- On the tablet: every interface reads correctly; `Haptics1.KeyPress`
  vibrated; a polkit-gated `SetFastCharge` from the user service was allowed
  (polkit treats the user manager as the active session when there is one).
  At the greeter the session-only reads (`DualBoot1`) are refused, so the
  service retries every 30 s until the owner logs in.
- GNOME: the S Pen dock popup reads `Pen1`; the flashlight tile is Galaxy
  Companion's, driving `Flashlight1` (the port's own `flashlight@ubuntu-gts9u`
  is no longer staged, and the user's list was switched by the login step).
  The fingerprint overlay claims `FingerprintTarget1` (re-claiming when the
  service restarts) and still talks to the broker itself; not at the greeter.
- `galaxy-companion-fingerprint-overlay`: the generic layer-shell target for
  desktops without an integration, started by the service when the target is
  needed, unclaimed and allowed (Fingerprint page: "Show the target on other
  desktops"); relaunches at most every 10 s. Geometry and the presentation
  handshake are unit-tested; it has not run on a layer-shell desktop yet.
- Galaxy Companion no longer requires gnome-shell (recommends it, with
  gtk4-layer-shell and python3-cairo).

The owner confirmed after login: the flashlight tile, the S Pen popup,
fingerprint unlock and `DualBoot1.Systems` listing both systems.

Follow-up (galaxy-companion 129-130):
- The Galaxy Companion window is an API client: the Flashlight page and the
  charge-limit and fast-charging switches go through `Flashlight1` and
  `Battery1` and follow changes made elsewhere (own modules without the
  service); its S Pen readings come from `Pen1` and vibration from
  `Haptics1`. The Dualboot page still reads the status itself (it shows
  storage and the password setting, which `DualBoot1` does not).
- The GNOME dual-boot tile reads and switches through `DualBoot1`. The owner
  switched to One UI with it: switching through the service works.
- The original `Hardware` interface lost its S Pen properties and `Vibrate`
  and is now the window's private interface (button actions, LED, keyboard
  diagnostics, pairing).
- The charge limit asks for no password (polkit allows the active session);
  that is intended.

## 2026-12-04: charging screen for the charger boot (Roadmap item 6)

Owner request: when the tablet is off and plugged in, show the battery
instead of booting: a rounded bar at the bottom filled green to the charge,
with the percentage; the screen off after two minutes; a press of the power
button turns it back on; holding it starts the system. Later: the charge
limit and the fast-charging choice must hold in this mode.

Detection: Samsung's bootloader appends `sec_pon_alarm.lpcharge=0`,
`pdic_notifier_module.pdic_param_lpcharge=0` and other `*_lpcharge=0`
parameters to every boot's command line (seen in /proc/cmdline); on a
charger boot they are expected to be `=1`. **Not yet seen on a real charger
boot.** `androidboot.mode=charger` is accepted too.

New package `gts9p-charger` (packaging/charger, packages/gts9p-charger):
- `gts9p-charger-generator` links `default.target` to
  `gts9p-charger.target` in the early generator directory and masks
  `plymouth-start.service` when the command line says charger boot.
- `gts9p-charger.target` pulls in the panel cold-boot recovery, the battery
  scale, `galaxy-companion-charge-limit` (charge limit and fast charging,
  applied at about 5 s, before the screen at about 22 s), and the audio DSP
  boot and pd-mapper.
- `gts9p-charger` (C, libdrm and cairo) draws on a DRM dumb buffer on the DSI
  connector, grabs `pmic_pwrkey`, turns the panel off with DPMS after 120 s,
  toggles it on a short press, continues to `graphical.target` (isolate, no
  reboot) after 1.2 s held, and powers off 5 s after the charger is removed.
  If it fails, `OnFailure=` isolates `graphical.target`.
- The panel's mode is 2800x1752 (landscape), so the default rotation is 0
  (`/etc/gts9p/charger.conf`).
- `/etc/gts9p/charger-test-next-boot` makes the next boot a test charger
  boot that continues to the desktop by itself after 1-2 minutes and keeps
  its frame in `/run/gts9p-charger/frame.png`.
- gts9p-device now requires gts9p-charger; the image installs it.

Tests:
- Run by hand with GDM stopped and a uinput power key: DPMS read back On →
  Off after the 8 s test timeout, then On/Off/On on short presses, and the
  long press started the system (`--test`).
- Test charger boots: the screen drew and the owner saw it. Without the audio
  DSP the tablet **reset by itself about 85-90 s into the boot, twice**,
  with nothing in the journal (even with SyncIntervalSec=2s) and no watchdog
  device. With `ubuntu-gts9u-adsp-boot` and pd-mapper in the target, two test
  boots ran on and continued to the desktop. Cause of the reset not known
  beyond that.

Pending with the owner: a real charger boot (power off, plug in): the
`lpcharge=1` detection, the bar, the power button, unplugging powering off,
and whether the picture is the right way up (ROTATION=180 flips it).

## 2026-12-04: firmware tree without the Ubuntu build; the S9+'s own sensor registry

The build guide's firmware step used to build the whole Ubuntu bundle and
extract the tree from its root filesystem. `scripts/gts9p/make-firmware-tree.py`
now builds it directly from the collected archives (device-info), the X910
v2.0.0 release (compute DSP tree, sensor DSP libraries, socinfo, topology)
and linux-firmware. Inventory of the old tree: 384 files, 253 from this
tablet, 119 only in the X910 release, 12 generated or downloaded. Every
X910-only file the S9+ uses is on the S9+'s own partitions (`dsp`,
`apnhlos`); the 27 DSP libraries are byte-identical.

Sensor tree: the old one was the X910's registry with the S9+ light entries
added, so the S9+ ran with the X910's motion calibration and placement. The
new one is One UI's registry from this unit's `persist` and the configs
from `vendor`. Installed on the tablet (old tree saved root-only in
`/var/lib/gts9p-firmware/ultra-based-sensors-backup.tar`):

1. No sensors: the index records the config files' One UI mtime
   (1640995200) while `ubuntu-gts9u-sensor-registry` sets the tree to 0, so
   the DSP started a registry rebuild that hexagonrpcd cannot complete.
   Fixed by writing 0 into the index entries (and the `sensors_registry`
   marker).
2. Owner: screen always upside down with auto-rotate. The 180° override
   `62-gts9p-sensor-mount-matrix.rules` had compensated the X910 placement;
   without it (the X910 matrix) the owner confirmed rotation and automatic
   brightness. gts9p-device 750 no longer installs the override; the Ubuntu
   build keeps it.

`make-firmware-tree.py` output against the tablet: 373 of 382 files
identical; the 9 others are calibration the DSP rewrites while running.
Left out: the X910's ath12k and WCN7850 Bluetooth firmware, its topology
under its own name and its fingerprint TAs (a fallback the S9+ never uses).
The image itself was not rebuilt.

`scripts/gts9p/gts9p-firmware-provision` reads the same files from the
partitions on the tablet (tested into a scratch root: identical outside
the sensor tree). Not packaged; see docs/public-build-notes.md.

## 2026-12-04: charging with three adapters; safety limits (kernel 36)

Owner's report: all three adapters charge a laptop at over 60 W, but the
tablet fast-charges (25 W) only on one; the others give about 10 W; and under
Ubuntu, nothing charged during sleep on the Framework adapter.

Measured (logger of the supplies every 2 s, TCPM log per plug):

| Adapter | Source capabilities | Before |
|---|---|---|
| Framework 240 W | 5/9/15 V 3 A, 20 V 5 A, **SPR AVS** 9-15 V 3 A / 15-20 V 5 A | fixed 9 V / 1.66 A; no PPS, and AVS starts at 9 V in 100 mV steps, which the 2:1 pump cannot follow |
| Anker GaN wall charger | 5/9/15/20 V 3 A, **PPS 3.3-11 V 3 A** | `direct-charge start failed: -22` every 30 s: the request was 3400 mA and TCPM refuses more than the APDO offers |
| Anker 20K 87 W power bank | 5/9/12/15 V 3 A, 20 V 3.25 A, **PPS 3.3-11 V 5 A** | direct charge, pack +5.6 A at 4.3 V (about 24 W), pump die 35 -> 52 C over ten minutes, pack 27-29 C |

The switching charger (SM5714) caps the pack at 2.8 A (3.15 A hardware), so
without PPS about 11-12 W is the most the pack can take; at 9 V / 1.66 A
with the screen on, about 10 W.

Sleep, 5 min each with an RTC wake: power bank 78 -> 81 % (the pump hands
back to the switching charger on suspend and restarts 30 s after resume);
Framework 86 -> 89 %. The Ubuntu-era failure does not reproduce. (The owner
had switched the 85 % limit off for the tests.)

Kernel build 36, gts9p-kernel 753 (owner approved):
- sm5440: the PPS request is clamped to the APDO's maximum current and
  voltage (TCPM reports them once PPS is active); below 2 A the pump stays
  off. Die stop 90 C (was 110) with a five-minute cool-down after any
  temperature stop; stop below 5 C pack; fuel-gauge cell voltage checked
  against 4.40 V.
- sm5714: no charging below 0 C (resume above 3 C), 1 A from 0 to 10 C (13 C
  rising); three unreadable temperatures stop charging, and with the pack
  thermistor fitted a failed reading no longer falls back to the fuel
  gauge's die temperature; the pump only runs in the normal band.
- Fixed PD asks for 9 V / 2.22 A (20 W; sink PDO and input limit), within the
  SM5714's 3 A input rating; battery current unchanged at 2.8 A.

Checked: kernel config identical to build 35; DTB sink PDO 9000 mV / 2220 mA,
op-sink 20 W; the thermal-band function run off-device through a rising and
falling path (all transitions as intended). After reboot the Framework
adapter negotiated 9 V / 2220 mA (pack at 94 %, so tapering). Previous boot
set saved in /var/lib/gts9p-kernel/previous.

Owner, the same evening: the wall charger now fast-charges, and the
Framework adapter reaches about 2.9 A to the pack. Still pending: long runs
on each adapter until the temperatures level off.

## 2026-12-04: power modes (tuned profiles)

Fedora's GNOME power-mode switch goes to tuned through tuned-ppd
(power-saver -> powersave, balanced -> balanced or balanced-battery,
performance -> throughput-performance). Measured on the tablet: the stock
profiles only touch laptop hardware (Intel/ACPI preferences, Radeon, SATA),
so Power Saver and Balanced were identical, and Performance set
governor=performance, holding every core at maximum. The X910's CPU boost
service exits on the S9+ (no 3.36 GHz prime OPP in the S9+ DT).

gts9p-device now ships `/etc/tuned/profiles/{powersave,balanced,
balanced-battery,throughput-performance}`, each including the stock profile
of the same name (tuned skips a file already loaded, so the include resolves
to /usr/lib/tuned/profiles):

- Power Saver: big cores max 1.92 GHz, prime 1.98 GHz, GPU 475 MHz; the stock
  Wi-Fi power save and audio power-down stay; no panel dimming (owner).
- Balanced and Balanced on battery: the stock behaviour, schedutil over the
  full range.
- Performance: schedutil kept, rate_limit_us 1000 -> 500, minimums little
  0.79, big 1.17, prime 1.36 GHz, GPU 401 MHz.

Tested live through GNOME's D-Bus switch: each mode sets these values and
switching away restores them. Prime-core SHA-256 loop: Power Saver 0.24 s,
Balanced and Performance 0.19 s. Not yet measured: battery life per mode.

## 2026-12-04: prime core 3.36 GHz (kernel 37)

Kernel build 37 (gts9p-kernel 757, owner approved; same Image.gz as 36, DTB
only) adds the SM8550-AC 3.36 GHz OPP to `cpu7_opp_table`, with the 2.96 GHz
entry's bandwidth votes as the X910's `gts9u-performance.dtso`. qcom_stats is
now in the kernel package and loads by itself.

Result: qcom-cpufreq-hw lists `3360000` in `scaling_boost_frequencies`, so the
hardware LUT has it. tuned's `boost=1` does not reach the generic
`cpufreq/boost` switch here; written by hand, `cpuinfo_max_freq` becomes
3360000, and after also raising `scaling_max_freq` (tuned's rollback from
Power Saver leaves an explicit 2956800) the requested frequency reads
3360000. **The hardware does not follow:** `cpuinfo_cur_freq` stays at
2956800 under a single-threaded load on CPU 7, the request falls back to
2956800, a CPU-bound loop takes the same time (1.87 s) at both maxima, and
the LMh/DCVSH interrupts do not fire (not thermal; 36-50 C). The X910's
notes show only the policy values, never the hardware frequency, so the
X910 may be in the same state. How Samsung's firmware path grants the top
entry is not known; the OPP stays (harmless), and Performance mode is
otherwise as before. Restored: Power Saver, boost 0.

## 2026-12-05: Fedora sleep baseline

18 h 39 min in one s2idle sleep (21:49 -> 16:29, kernel 37, Power Saver,
Wi-Fi and Bluetooth as used, S Pen docked, charger out): raw SOC 18738 ->
14325 (-17.2 %, 73 -> 56 %), **0.92 %/h, about 90 mA**. qcom_stats: CXSD,
AOSD and DDR self-refresh one entry each, 67 153 s of 67 156 s; ADSP asleep
67 682 s since boot (island 67 161 s); APSS 67 206 s. Wake IRQ 22 (the power
button); no other wakeup. The SoC, the DSPs and DDR slept the whole time, so
the drain is outside the SoC, as on Ubuntu (docs/sleep.md). Next: One UI on
the same tablet for the target, then the rails one night at a time.

## 2026-12-05: speaker protection, first steps

Owner asked for the CS35L45 speaker protection as safely as possible. Done
without changing anything persistent:

- Factory calibration found read-only (debugfs) on `sec_efs:/cirrus`, written
  at the factory: `temp_cal`; `rdc_cal`, `rdc_cal_b`, `_r`, `_br` (ReDC codes,
  the four within 2 % of each other); `vsc_cal`/`isc_cal` per amp (signed
  24-bit offsets). Per-unit values: kept in device-info, not here. One UI's
  audioserver writes them into `/sys/class/cirrus/cirrus_cal/*`
  (init.audio.samsung.rc); Samsung's snd-soc-cirrus-amp / cs35l45 modules then
  fill the firmware controls (strings: cal_vsc_lb/ub, cal_isc_lb/ub,
  perform_vimon_cal, efs_cache_*).
- Amp <-> suffix from the stock DT (`cirrus,mfd-suffix`): 0x30 Rear Left "",
  0x31 Front Left `_b`, 0x32 Rear Right `_r`, 0x33 Front Right `_br`.
- Mainline loads the firmware: `Rear Left DSP1 Preload Switch` on -> wmfw v0.56.0
  with the S9+ tuning (`TabS9\TabS9P\...`), HALO_STATE 9, controls CAL_R,
  CAL_AMBIENT, CAL_STATUS, CAL_CHECKSUM, CAL_SET_STATUS, CAL_R_SELECTED,
  CSPL_TEMPERATURE, BDLOG_*, and VIMON (alg f204: VIMON_CAL_STATE, VSC, ISC).
  One control fails to register (`f206 _NUM_SAMPLES: -16`, name clash).
- Samsung's routing (mixer_paths.xml): DACPCM <- DSP_TX1, DSP_RX1/2 <- ASP_RX1,
  RX5 VDD_BATTMON, RX6 VDD_BSTMON, RX7 CLASSH_TGT, RX8 VDD_BATTMON; also BBPE
  on, AMP PCM Gain 10 dB, Digital PCM Volume 817 in its scale.
- Rear Left only, at 20 % volume, routed through the DSP with soft noise:
  firmware running (heartbeat), CSPL_TEMPERATURE 0x058000 (22 C in Q.14),
  ATTENUATION unity. The calibration (factory ambient and ReDC, status 1,
  checksum CAL_R + 1 as mainline's cs-amp-lib writes it) was **rejected**:
  CAL_SET_STATUS 1 (= DEFAULT in mainline's cs35l56 enum; 2 = SET), CAL_R,
  status and checksum cleared, CAL_R_SELECTED the firmware's default,
  whether written before or during playback. VIMON stayed idle (state 3).
  Cirrus's vendor tree (v6.12-cs35l45) writes calR raw, so the missing step
  is firmware-side (range check against the tuning, or a re-init command:
  Samsung has CAL_R_INIT/reinit).
- Rear Left put back on the bypass routing, DSP stopped. Nothing persistent.

Next: on One UI (root), read what Samsung's driver leaves in the same firmware
controls and in /sys/class/cirrus while audio plays.

One UI, the same evening (scripts/gts9p/capture-oneui-speaker-protection.sh
steps, static tinymix pushed and removed again; output in
device-info/oneui-speaker-protection, private):

- `/sys/class/cirrus/cirrus_cal`: rdc, checksum (= rdc + 1) and temp equal to
  the `efs` values, `set_status` 2 on all four amps.
- Firmware controls on each amp: CAL_R = the raw factory ReDC, CAL_AMBIENT =
  the factory temperature, CAL_STATUS 1, CAL_CHECKSUM = CAL_R + 1,
  **CAL_SET_STATUS 2, CAL_R_SELECTED = CAL_R**; and **VIMON_CAL_STATE 2, VSC
  and ISC = the factory vsc_cal/isc_cal** (24-bit two's complement, as the
  decimal files hold them). On Fedora VIMON was state 3 with zeros: the
  difference. The amp <-> suffix mapping is confirmed by the values.
- Also set by One UI: DSP1 Boot Switch on (Samsung's driver), BBPE on, AMP PCM
  Gain 10 dB, Digital PCM Volume 0 of 0-913 at idle (817 in the speaker
  paths, mixer_paths.xml).
- Samsung's logger (`/sys/class/cirrus/cirrus_bd`): maximum coil temperatures
  28-32 C, no over-temperature or over-excursion events.

Next on Fedora: write VIMON (state 2, VSC, ISC) before the ReDC calibration,
on one amp, and check CAL_SET_STATUS.

Fedora, after the One UI capture: **the calibration is accepted when it is
in place before the firmware initialises.** Mainline runs the firmware as soon
as `DSP1 Preload Switch` loads it, and stream start/stop only send the CSPL
mailbox RESUME/PAUSE; the firmware reads its calibration at initialisation
(Samsung's driver reaches that with the mailbox STOP_PRE_REINIT -> write ->
REINIT; `CSPL_COMMAND` is not that mailbox, which is the VIRT1_MBOX_1
register). With the DSP stopped (Preload off), writes to the `cd` controls are
cached by cs_dsp and synced before the core starts, so: Preload off -> write
CAL_AMBIENT, CAL_R, CAL_STATUS 1, CAL_CHECKSUM CAL_R + 1 -> Preload on ->
CAL_SET_STATUS 2, CAL_R_SELECTED = CAL_R. The VIMON controls (alg f204) do not
take writes while the DSP is stopped; written after the boot (state 2, factory
VSC/ISC) they hold.

Rear Left, calibrated, Samsung's routing, soft noise at 50 % (owner's OK):
CSPL_TEMPERATURE 26.4-28.8 C (the 22.0 C seen at a whisper is the firmware's
starting value), BDLOG_MAX_TEMP 28.8 C, excursion logged, ATTENUATION 1.000,
CAL_SET_STATUS 2 throughout. Put back on the bypass routing afterwards.

Next: the same check on the other three amps, then a boot service that reads
sec_efs read-only, checks the values (range, the four close together, VIMON
bounds), applies them in this order and falls back to bypass when anything is
missing or the firmware does not report 2.

All four amplifiers, then packaged (gts9p-device 765, Galaxy Companion 131):

- Per amp, Samsung's DSP routing with the amp's own slot (left ASP_RX1, right
  ASP_RX2; Samsung uses ASP_RX1 everywhere because its amps pick their own TDM
  slot), soft noise at 20 % and 50 %: all four CAL_SET_STATUS 2 with their own
  ReDC, VIMON 2, 26-31 C at 50 %, attenuation 1.000. (A first run copied Rear
  Left's routing back onto the right amps, so they played the left channel
  until put back on ASP_RX2; the test then restored each amp's own slot.)
- `gts9p-speaker-protection` (gts9p-device): reads sec_efs:/cirrus read-only
  (debugfs), checks it (ReDC codes 5000-12000 and within 10 % of their median,
  calibration temperature 5-45 C, |VSC|, |ISC| <= 0x8000), loads the four amps
  in parallel in the working order, sets the DSP inputs, writes
  /run/gts9p-speaker-protection/status.json and, only after all four,
  .../active. Control names are resolved by their tail (ALSA cuts them to 44
  characters, differently per amp). `resume` rewrites VIMON after sleep if
  lost (it was not: a 30 s suspend kept everything).
- UCM (GTS9P/HiFi.conf, Syntax 6): the speaker EnableSequence plays DSP_TX1
  only while .../active exists (Condition Type Path), otherwise ASP_RX1/2 as
  before; a stopped DSP would output silence.
- Boot order: the card registers about 30 s into a boot (after GDM) and
  PipeWire reads the profile when it takes the card, which a udev change event
  does not repeat. The service starts early and creates .../pending;
  79-gts9p-speaker-protection.rules withholds SOUND_INITIALIZED from the card
  while pending exists and done does not; the service always ends with done and
  a change event (ExecStopPost too, on a crash). From a reboot: finished at
  about 40 s, speakers through their DSPs with CAL_SET_STATUS 2 on all four.
  The speaker sink appears about 10 s later than before.
- Galaxy Companion -> Developer -> Speaker protection: working / loaded
  (confirmed after the first sound) / default calibration / not found / not
  plausible / not running, and each amp's live state; read-only, no D-Bus.
- Tests: scripts/test-speaker-protection.py (decisions, names),
  external/galaxy-companion/scripts/test-speaker-protection-status.py.

Still to do: BBPE and Samsung's gain settings (One UI: BBPE on, AMP PCM Gain
10 dB), then lifting the volume cap in steps while watching the firmware's
estimates.

Gain and brownout protection, the same day. The mainline controls and
Samsung's have the same steps (Analog PCM Volume / AMP PCM Gain 10-19 dB in
3 dB; Digital PCM Volume 0.25 dB per step from -102.25 dB in mainline's
0-457, Samsung's 0-913 the same range at half steps): One UI plays the
speakers at 10 dB (10 dB analog, digital 817 = 0 dB), Fedora at 16.75 dB
(19 dB analog, 400 = -2.25 dB). So the earlier "14 dB cap" was a misreading of
457 as 0 dB (it is +12 dB): Fedora already drives the amplifiers 6.75 dB
harder than One UI, and One UI's loudness comes from its own processing.
The owner chose to keep 16.75 dB with the protection running; the UCM
comments say so now. BBPE (brownout prevention, on in One UI): mainline's
cs35l45 has no support (no controls, registers or binding); it would need the
register map from Samsung's module. The protection firmware does get the
battery and boost voltages on its inputs (DSP_RX5/6/8), as in One UI.

## 2026-12-05: speaker tuning

Measured with the owner's phone in the same spot, playing the same test
signal (1 kHz tone, 20 Hz-20 kHz sweep, pink noise) in One UI and Fedora,
pink noise in third-octave bands, normalised at 500-2000 Hz. One UI minus
Fedora: +17 to +23 dB at 80-250 Hz (+15 at 315, +9 at 400), -1 to -3.5 dB at
500-1000 Hz, +2.5 to +3 dB at 1.25-2 kHz, -3 dB at 3.15 kHz, +7 to +14 dB at
5-12.5 kHz; overall level the same. One UI's bass comes from Samsung's own
processing (its amplifier gain is 6.75 dB lower than Fedora's).

Both speakers of a side together play in phase (the tablet's microphones,
each amp alone and in pairs: +2 to +3 dB over the power sum at 250-800 Hz),
so the bass deficit is not a polarity problem.

- `/usr/share/gts9p-audio/speakers.conf`: the filter graph. bankstown
  (psychoacoustic bass), a 120 Hz high-pass, about half of One UI's bass
  lift (+7 dB at 160 Hz, +4 dB at 280 Hz), -3 dB at 700 Hz, +2 dB at 1.5 kHz,
  -2 dB at 3.15 kHz, a +6 dB shelf above 5 kHz, then an LSP multiband
  compressor on the band below 250 Hz and an LSP limiter at -1 dBFS.
  Measured at the tablet's microphones against plain playback: bass +11 to
  +14 dB at 160-250 Hz, midrange unchanged, +5 to +7 dB above 6 kHz.
- `53-gts9p-speakers.conf` (WirePlumber software DSP): creates the graph as
  the "Speakers" sink when the speaker sink appears and hides the raw sink
  from applications; `gts9p-speaker-volume.lua` (after asahi-audio's) keeps
  the raw sink's route at 100 %. With two volumes in a row, the first test
  ran with one of them left at 40 %: the owner heard it "way quieter" and
  the phone measured 25 dB less.
- Loud input does not duck the voices: a full-scale test track through a
  copy of the graph into a null sink kept the 500-2000 Hz band within 0.1 dB
  of the input at 90 % volume; the bass compressor holds the boosted bass
  back before the limiter.
- The graph never sends more than full scale, so peak excursion stays within
  what plain playback at 100 % could already send; the protection firmware
  runs behind it.
- WirePlumber reads `filter-path` as one object: the file must start with
  `{`, comments inside. Otherwise it logs "Unable to load filter graph" and
  the raw sink is still hidden (no speakers at all); the package requires
  the LV2 plugins it uses for the same reason.
- gts9p-device requires pipewire-module-filter-chain-lv2, lsp-plugins-lv2
  and lv2-bankstown.

Second phone recording with the graph (same spot, "Speakers" at 50 %),
normalised as above, One UI minus Fedora: within 1 dB at 500-2000 Hz; 6-8 dB
less bass at 125-400 Hz (half of One UI's lift, as intended); 4-6 dB more at
3-4 kHz; within about 2 dB above 8 kHz except 12.5 kHz. The owner: louder,
and bass, voices and treble "all good". Kept as Balanced.

Equalizer, the same day (owner's request, presets as in One UI):

- The graph has eight user bands `u1`-`u8` (peaking, Q 1.41, 125 Hz to
  16 kHz), flat unless set, placed before the 120 Hz high-pass so that no
  setting brings back sub-bass; the bass compressor and limiter follow.
- Galaxy Companion -> Sound: Balanced (the tuning above), Bass boost, Smooth,
  Dynamic, Clear, Treble boost, Custom; eight sliders, -10..+6 dB; moving one
  switches to Custom from what was playing. It saves
  `~/.config/gts9p-audio/equalizer.json` and sets the running sink with
  `pw-cli set-param gts9p-speakers Props` (no privileges: the user's own
  PipeWire). Shown only where `/usr/share/gts9p-audio/speakers.conf` exists.
- `gts9p-speaker-eq.lua` (WirePlumber) applies the file's `gains` whenever
  the sink appears, clamped to the same range. Checked: a preset set from the
  app's code is live at once and still applied after a WirePlumber restart.
- Tests: external/galaxy-companion/scripts/test-equalizer.py (the page test
  needs GALAXY_COMPANION_GTK_TEST=1 in a session; passed on the tablet).

## 2026-12-05: speaker brownout protection (kernel 772)

Samsung's S9+ device tree configures brownout prevention on all four
CS35L45s, identically: battery BPE (`cirrus,bpe-inst-config`,
`bpe-misc-config`: four levels of attenuation as VBAT drops) and boost BPE
(`bst-bpe-inst-config`, `bst-bpe-misc-config`, `bst-bpe-il-lim-config`: boost
current limits). One UI runs with "ABPE Enable" and "BBPE Enable" on and
Samsung's own "Boost BPE Output Mode" = "Voltage based BBPE"; read from
the stock snd-soc-cs35l45-i2c.ko, that control is a value enum on 0x3C20
bits 13:12 with values {0, 1}. Mainline's cs35l45 has none of it. The
register map (addresses, fields, reset values) is from Cirrus's public
downstream driver, CirrusLogic/linux-drivers branch v5.15-cs35l45, which
reads the same device-tree nodes.

- `kernel/patches/cs35l45-brownout.patch`: the BPE registers in the regmap
  (defaults, readable), a table-driven parser for Samsung's nodes (64 values
  per amp), and a per-amp "Brownout Protection Switch", off by default: on
  writes the values, the voltage-based boost mode and BLOCK_ENABLES2 bits 12
  (ABPE) and 13 (BBPE); off restores the reset values.
- `kernel/dts/sm8550-samsung-gts9pwifi.dts`: Samsung's nodes in each amp
  (one macro, `GTS9P_CS35L45_BPE`).
- Kernel build `out/kernel-s9p-brownout` (config identical to build 37,
  `7.2.9-dirty`), gts9p-kernel 772, installed with the owner's OK; previous
  set in `/var/lib/gts9p-kernel/previous`.
- Tested off-by-default first: switch on for Rear Left only, then all four.
  Read back over I2C (`i2ctransfer`, regmap debugfs only shows the cache)
  during playback on all four: 0x201C 0x08003010, 0x3C00 0x5A46281E,
  0x3C20 0x00001600, 0x3C24 0x0000102C, 0x6064 0x5A46281E, 0x6068
  0x060C060A, as derived from the device tree. 0x6090 reads 0x00000600, not
  the cached 0x00008600: bit 15 of the downstream reset value does not stay
  set (outside every field written; harmless). Calibration stays at
  CAL_SET_STATUS 2 on all four with it on. Owner: the sound is unchanged.
  An actual brownout was not provoked.
- On by default since gts9p-device 774: `gts9p-speaker-protection` turns
  the four switches on at boot, once alsa-state has restored the mixer (and
  whether or not the calibration applies); amps without the control (older
  kernel) are skipped. Not UCM: the BootSequence runs only without saved
  mixer state, and a FixedBootSequence runs before alsactl puts the saved
  state back, so a switch saved as off stayed off (tested both). Checked:
  all four saved off, reboot, all four on, calibration at 2.
- The patch now keeps the regmap defaults in address order (kernel 772
  logged "Unsorted reg_defaults, sorting the copy"; no functional change),
  built in `out/kernel-s9p-brownout2`, not yet installed.

Found on the first boot of kernel 772: all four amplifiers reported the
default calibration (CAL_SET_STATUS 1, CAL_R_SELECTED 7370), Rear Right 0,
independent of brownout; re-running the service fixed it, the next boot was
fine. Cause: Fedora restores the mixer with `alsa-state.service` (alsactl
rdaemon; `alsa-restore` is skipped), which udev starts only once the card
appears, so the unit's `After=` does nothing. On the bad boot alsactl started
at 39.35 s, during the calibration writes (done 39.36 s), and put back the
saved controls; on the good one at 35.4 s. `gts9p-speaker-protection` now
waits, after the card appears, for alsa-state to be active plus 3 s. Next
boot: alsa-state 36.5 s, calibration applied 45.1 s, all four at 2.

## 2026-12-06: camera picture quality (libcamera gts9p3)

Goal agreed with the owner: good enough, not One UI's quality. Test scene
from the owner: a checkerboard, marker colour patches and Lego, daylight
indoors, one setup for the rear cameras and one for the front.

What was wrong (all three cameras): no tone curve beyond gamma 2.2, so
shadows looked grey and the picture flat; an identity colour matrix, so
colours were faded; corners at 30-40 % of the centre's brightness on flat
white paper, with red falling off faster (cyan corners); and the rear AF
re-checking nearby positions every 45 statistics (~1.5 s) after it locked.
The black level (64 at 10 bits from the sensor helper) was not the cause:
the black marker measured 1/30 of the paper in linear terms, and higher
black levels in the tuning file changed nothing visible.

One UI's colour data: `/vendor/lib64/camera/com.samsung.tuned.*.bin`
(chromatix) hold `cc13_ife_v2` matrices behind colour-temperature
triggers 2500 / 2650-3100 / 3300-4500 / 4700-5500 / 5900-9500 K. Found by
scanning for nine float32 values whose rows sum to 1. Three of the five
are the same in every module's file (defaults); the 2650-3100 and
5900-9500 K ones differ per module. The soft ISP's grey-world AWB gives no
calibrated colour temperature, so only the daylight matrix is used.

libcamera patches (packaging/libcamera/patches):
- 0008: Adjust reads `gamma`, `contrast` and `saturation` defaults from the
  tuning file (controls still override them). The GPU shaders apply the
  contrast S-curve after gamma, so it centres on displayed mid-grey (it was
  applied to linear values). A new `LensShading` algorithm passes a per
  channel radial gain 1 + k1 r^2 + k2 r^4 (r = 1 in the corners) to both
  GPU shaders; the CPU debayer ignores it.
- 0009: after AF locks, focus holds until the focus score changes by over
  30 % for 10 statistics (was 25 % for 3), and the periodic nearby probe
  is gone.
- 0010: `redGainRange` / `blueGainRange` bound the grey-world gains. The
  front camera, facing a mostly red cushion, had red gain 1.0 (clamped)
  against 1.41 for the rear in the same light, and the picture was cyan.
- `packages/libcamera/prepare` copied only `000*.patch`; it now copies
  every numbered patch.

Tuning (packaging/libcamera/tuning): One UI's daylight matrix per sensor
(rear HI1337 for both HI1337 cameras, which share a tuning file; HI847 for
the ultra-wide), contrast 1.25, saturation 1.15, partial shading
correction (HI1337 k1 0.90/0.75/0.75, k2 0.80/0.65/0.65; HI847 k2
1.45/1.30/1.30), and gain ranges red 1.25-2.30 / blue 1.50-3.00 (HI847
1.20-2.30 / 1.50-3.10) around the measured 1.41/2.26 (rear) and
1.36/2.65 (ultra-wide) in the test room. Parameters were chosen on the
captured frames with an offline model of the shader, then checked live.

Left: noise (no denoise in the soft ISP), lens distortion, and warm light
may stay slightly warm because of the red gain floor. The focus change
needs the owner to confirm the breathing and clicking are gone.

## 2026-12-06: cameras good enough (libcamera gts9p4 to gts9p6, GTS9P names)

The owner listed what was left after gts9p3: grain in dim light, curved
lines at the edges (front and ultra-wide), a green tint around bright lights
in a dark room, slow adjustment between dark and bright rooms, stuck
coloured pixels and slow or failed focus on the rear main camera, and the
"GTS9U" names.  All are fixed or good enough by the owner's checks.

- **Lens distortion (0011).**  Checkerboard photos from GNOME Camera: OpenCV
  found the inner corners, a fitted radial model grew the grid to the
  edges, and a plumb-line fit made every row and column straight.  Front
  k1 -0.254 k2 0.056, ultra-wide k1 0.084 k2 -0.172 (r = 1 at the half
  diagonal; the rear main needs none).  The GPU debayer remaps each output
  pixel and zooms just enough to fill the frame.  Every camera has one
  sensor mode, so the model holds at every output size.  The front HI1337
  shares the rear's sensor model, so front-facing sensors now look for
  `<model>-front.yaml` first.
- **Noise and stuck pixels (0014).**  Each output pixel averages the two
  by two Bayer quads around it without each colour's highest and lowest
  sample (`Denoise: strength` in the tuning files).
- **Green highlights (0014).**  Where the sensor clips, green stops first;
  those highlights now fade to white.
- **Exposure (0013).**  The AGC solves for the exposure that centres the
  histogram and moves 70 % of the way (in log terms) per update; it was at
  most 15 % per frame.
- **Focus (0012, 0015, 0016).**  The scan stops once past the peak and
  fits a parabola to three fine positions.  Statistics run every other
  frame instead of every fourth, focus waits for a steady exposure, and the
  focus metric keeps fractional precision: in a dark room (gain 16) the
  8-bit rounding had hidden the contrast between lens positions, and scans
  failed two times in three.  After: focused 4 of 4, in about 32 frames.
- **Names.**  PipeWire nodes, v4l2loopback labels and the udev aliases are
  GTS9P (`/dev/gts9p-camera/*`).  The sensor driver stays `hi1337-gts9u`.
- **Freeze.**  The owner traced the frozen frames to GNOME Camera itself.
- **Login screen.**  While nobody is logged in, GDM's own WirePlumber holds
  the cameras; they are free once the owner logs in.

## 2026-12-07: S Pen re-pairing, keyboard cover (untested), rails in sleep

**S Pen.** Symptom (owner): several attempts to connect, and Galaxy
Companion stuck on "Preparing remote features" with air actions dead. A
btmon capture showed the cause: each LE connection reached encryption and
the pen answered `PIN or Key Missing`; BlueZ disconnected with reason
Authentication and, the pen being trusted, reconnected 8–10 s later, the same
way, 21 times in 3.5 minutes.  The pen had lost this host's key, as it does
after One UI pairs it on the same Bluetooth address.  The pairing helper only
repaired after two of its own Connect calls timed out, which BlueZ's
automatic reconnects never were.  Galaxy Companion 5212f4a listens for
`Device1.Disconnected`: an authentication reason on the paired pen replaces
the bond at once when docked, and drops it when undocked so the loop stops
and the next dock pairs.  On the tablet: "Recovering S Pen key the pen no
longer has", bond removed, dock pairing window, then 56 GATT objects and
GestureAvailable true.  Separately, at boot the helper's first Connect can
time out while `bluetoothd` restarts after the address service sets
Samsung's address; the dock retry covers that.

**Keyboard cover.** From the x810-fedroid Fedora port (MIT), whose owner
reports an EF-DX815 working: its controller-recovery patch, written for the
original port's driver, applied to ours unchanged; by hand, the S9+
compatible `samsung,gts9pwifi-stm32-pogo` with the MAX77816 booster optional
(Samsung's X810 tree has none) and the EF-DX815 protocol model 0xfb. The DTS
enables keyboard@2a on i2c15 with that compatible.  The cover firmware blob
on the S9+ is byte-identical to the X910's, so the X910's unattended V37
restore would pass its hash pin here: a gts9p-device drop-in sets
`GTS9U_ALLOW_POGO_FLASH=NO`.  Galaxy Companion's S9+ profile lists the four
covers.  Nothing is physically tested: the owner has no cover.

**Rails in sleep.** Kernel 794 adds `qcom_rpmh_regulator.sleep_off`
(docs/sleep.md): l1b must stay on (the audio DSP's VA path fails to resume),
l13b off breaks the Wacom's dock and charging controller (727 dock events on
one boot against 1–2 before), l16b resumes cleanly; tonight is a whole night
with l16b off.  `publish-packages.py --skip` keeps a test kernel out of the
repository.

**Kernel 800 and a boot race.** Kernel 800 (keyboard) installed with the
owner's OK.  Without a cover the driver probes quietly: no booster, STM32
bootloader reachable (product 0x460, application V37), "controller ready
(connected=0)", and the firmware unit skips writing.  But on three boots the
panel cold-boot recovery failed: the unit now started before ath11k had
finished booting its firmware, so its unbind failed, the platform suspend
cycle ran with Wi-Fi attached and ath11k and hci_uart_qca timed out (-110).
A latent race, exposed by the new boot timing.  gts9p-device 802 waits for
the wiphy before unbinding and retries; two reboots: Wi-Fi detached, cycle
done, panel ID 80 00 05, no failed suspend.  Published (gts9p-kernel 800,
gts9p-device 802, galaxy-companion 138) with the owner's go-ahead.

**Subsystems, factory reset, double tap, 3.36 GHz (2026-12-07).**
Galaxy Companion gained a Subsystems page.  x86: Fedora's FEX-Emu through
dnf, its global `Config.json` (the root filesystem it needs, memory
ordering, graphics thunks) and QEMU's x86 binfmt entries masked while FEX is
on.  Android: Droidloom, whose aarch64 packages exist only for Arch Linux
ARM; `scripts/build-droidloom-rpms.sh` converts them to RPMs the way
Droidloom makes its own x86_64 ones.  Its GPU detection accepted only the
combined `msm`/`msm_dpu` device, not the render-only `adreno` one that
`msm.separate_gpu_kms=1` gives, so the programs that detect it are rebuilt
from the same release with a one-line patch (`packaging/droidloom`).  With
it Android 17 boots on the Adreno under enforcing SELinux and the doctor's
14 checks pass; the kernel now has binderfs for Droidloom's private Binder.
Factory reset (Dualboot page): a marker and a boot-time service before GDM;
container-tested only.

Double tap to wake: the stock module's sponge write (`AA 00 00 20`, notify
`C0 00 00`), low-power opmode (`31 01`) and gesture event (eid 2, type 1,
id 1).  The first try woke the tablet right after every suspend.  With a
debug parameter logging every event: entering low-power mode with the
display already off queues an `f3 c2` error (Android enters it before the
panel turns off), and the clear-all-events command queues an echo; either
keeps the level IRQ asserted, which wakes at once once armed.  Draining the
queue with the IRQ off before arming fixed it (three 40 s timed sleeps, all
woken by the RTC); owner confirmed the gesture works.  A fingerprint glitch
in that session was the power key suspending mid-verify during the wake
loop.

3.36 GHz: tuned allows boost only in Performance.  Reading the prime
domain's EPSS registers: the LUT's entries 20 and up are 3.36 GHz single-core
turbo (lval 175, `core_count` 1), and writing perf index 20 or 21 directly
is accepted (`perf_state` reads it back) but the domain stays at lval 154
(2.96 GHz) with no DCVSH throttling interrupt.  Something outside Linux
(the firmware's turbo/power limits) holds it; unresolved.

## 2026-12-13/14: fast wake, idle holds, USB wake, buttons, MTP, boot logo

Kernels 823-838, gts9p-device 832-840, Galaxy Companion 144-147,
umtprd 1.8.1, gnome-shell-extension-touchup 1.7.2.  Details in
[sleep.md](sleep.md) ("Awake deep idle and fast wake").

USB after sleep: the dwc3 core is powered off in suspend but the xHCI was
restored, not reset (SMMU fault, Host System Error); `dwc3-reset-xhci-after-
power-loss.patch`.  USB keyboard wake: `wakeup-source` on usb_1 and
`gts9p-usb-wakeup` (wakeup only with a keyboard attached); the first try
woke but lost the keyboard because usb30_prim_gdsc and usb3_phy_gdsc were
OFF_ON, so `gcc-sm8550-usb-gdsc-retention.patch` sets RET_ON as SM8650 has.
Owner-confirmed.  Sleep power with a keyboard attached not measured.

Idle releases (hi847 power-off, va_macro votes, DP HPD block, DSI PHY iface
clock, dw9808 powered with the rear sensor) on by default after owner tests
of both cameras, audio and an external display; the UART console removed
from the cmdline.  ath11k: WoW suspend crashed the firmware on the second
try (off); the firmware now boots in the background after resume (8 sleep
cycles, early resume 1.18 s -> 8 ms).  Wakeups: the fingerprint overlay's
poll stops with the display off (owner-tested unlock), Companion's per-second
dconf writes removed.  TouchUp claims the accelerometer for its floating
rotate button (left as is, owner's choice).

Boot splash: the bootloader's images are in `imagefv` (LZMA FV, signed:
the warning screens stay) and `abl`'s LZMA section; `gts9p-boot-logo` reads
the SAMSUNG and Galaxy wordmarks from `abl` read-only into
`/var/lib/plymouth`, linked as the bgrt theme's fallback, at
`plymouth.force-scale=1`.  Volume up = Escape on the console (boot log).
One boot hung in the panel cold-boot suspend cycle (1 of 40; no log).

Buttons: power (ubuntu-gts9u-powerkey, via Companion's TriggerMapping and a
published state file) and volume (Companion grabs the key only while an
action is set) double press and hold.  USB: `gts9p-usb-gadget` owns one
composite gadget (adb + MTP) and the USB data switch.  First version rebound
every 2 s (computer saw constant reconnects, adb offline); fixed, and bound
only with a Type-C partner in device role (the UDC refuses with nothing
attached).  umtprd needed its IPC queue within the unprivileged limit and
the tablet must reconnect after Allow (KDE's kmtpd reads storages at
connect only).  Owner-tested with KDE on Linux: files, adb and both prompts.

## 2026-12-15: proximity, charge voltage, HID drivers, S Pen tilt (kernel 851)

Proximity: libssc's registry lookup answers "No 'proximity' sensor
available": the S9+ has none (new mark ➖).  Charge voltage: the stock
sm5714-charger.ko's chg_set_batreg writes register 0x1A bits 5:0 (above
4050 mV: (mV - 4050) / 10 + 6); it reads 0x67 = 4380 mV on Fedora, the same
as One UI's capture, and Linux never writes it.  HID: hid-apple was =m and
no module tree is shipped; the common keyboard/mouse/touchpad HID drivers
are now built in (config-gts9uwifi.fragment).

S Pen tilt: left/right was right, top/bottom an offset value stuck at 0.
getevent on Samsung's driver in One UI (root over adb) while leaning the
pen each way: tilts signed +/-63 (0 upright), distance 0-100.  Our byte 7
behaved as that distance and byte 9 as tilt X: offsets corrected, and tilt
now goes through the same invert/swap as the position, at 57 units per
radian.  Fedora capture after: right +49, left -60, top -60, bottom +55.
Galaxy Companion's S Pen test printed GTK's normalised tilt (-1..1) as
degrees; now x90.

## 2026-12-15: GPS works (kernel 865, gts9p-gnss 1.0-868)

Root cause of the missing location service: the modem's location task
(`loc_task.c`) first connects to QRTR service 5013, One UI's `ssgtzd`, a
MINK gateway into QTEE, and logs "check if ssgtzd is running" until it
can.  Found with linux-msm's `diag-router` and the modem's own QShrink
database.  Fix: `QCOMTEE=y` (QTEE 5.2.0, `/dev/tee0`) and `gts9p-minkgw`, a
gateway built from Qualcomm's open-source minkipc and quic-teec.  LOC then
registers; clients must register as Qualcomm's HAL does (clientStrId
"MHAL", type 1; read from One UI's libloc_api_v02).  25 fixes in 60 s,
3.5 m, 13-39 satellites.  `gts9p-gnssd` turns position reports into NMEA
for GeoClue (`nmea-socket`, SELinux type added).  Packaged as gts9p-gnss
with modem firmware provisioned read-only from the modem partition;
cold-boot tested (LOC at 12 s, first fix about 25 s later).  Pending: the
owner's check in an application and a sleep power comparison.  Details:
docs/gps.md.

## 2026-12-15: Bluetooth address race (gts9p-device 1.0-870)

One boot after the GPS update came up with Bluetooth off: hci0 kept the
NVM's null address (unconfigured, BlueZ "Invalid Index").  The address
helper ran at 4.96 s while hci_qca was still loading the controller's
firmware (done at 6.09 s); the address it set was lost and it never tried
again ("the address did not take").  The three boots before applied it after
1-2 s; not related to GPS.  The helper now sets it up to three times, 10 s
each (stub-tested: first try, retry, never).  Reboot after installing:
applied after 1 s, Bluetooth on, GPS's LOC up.

## 2026-12-15: cameras and GPS for Droidloom (gts9p-device 1.0-873, gts9p-gnss 1.0-872)

Droidloom's device broker takes cameras from braun's `org.braun.Camera1`
and positions from dmail's `org.dmail.Location1` on the system bus
(Phonewave services); without them Android hears there is no camera and no
GNSS.  Both are now served on Fedora:

- `gts9p-gnssd` serves Location1 next to the NMEA socket, for the new
  `dmail` group (the desktop user; others get "Access denied").  As root:
  searching, then fixed at 3.5 m with 35 satellites on four systems, off
  again after Stop (docs/gps.md).
- `gts9p-braun` (gts9p-device) serves Camera1 from the PipeWire cameras as
  the desktop user, like the camera relays: 3200x2400 BGRA per camera,
  1600x1200 previews in memfd slots, JPEGs from the full frame (quality 85:
  92 came within 2% of Droidloom's width x height JPEG buffer).  A test
  client on all three cameras: open 0.15 s, first preview 0.6-0.9 s, 30 fps,
  3200x2400 JPEG 5.1-5.3 MB in 0.2 s, 1920x1080 crop in 0.1 s.
- First boot with the packages: braun started before WirePlumber listed the
  cameras and kept none; it now looks again every 5 s for two minutes.
- After a restart of Droidloom its broker asked braun for the camera list.
  Still to check: a photo and a location fix inside an Android app (no
  camera or map app installed).

## 2026-12-15: Droidloom camera release, vibration, App size (gts9p-device 1.0-875, galaxy-companion 1.0.1-150)

Owner's test: camera and GPS work in Android apps; the camera stayed in use
after the camera app closed, Android drew everything too large, and
vibration was missing.

- Camera: when Android closed its braun session the read failed
  (ECONNRESET) and gts9p-braun's handler raised on an unset variable; the
  exception dropped the socket watch without closing the camera, so PipeWire
  kept the camera node running.  It now ends the session.  Checked with a
  client that disconnects without Close: "closed", nodes back to idle.
- Vibration: Droidloom plays Android's patterns through Phonewave's hapticd
  (`org.hapticd.Haptics1` on the system bus).  `gts9p-hapticd` serves it as
  timed pulses through Galaxy Companion's `Haptics1.Vibrate` (session bus,
  1-1000 ms, the only user of the gpio-vibrator); on/off motor, so no
  intensity.  Runs as the desktop user like gts9p-braun; callers in group
  `input`.  Bus test: device listed, a three-step pattern played, a 3 s
  pattern cancelled after 0.5 s.  After a Droidloom restart the broker no
  longer reports "no vibrator".
- Size: Droidloom lays windows out at 230 dpi per unit of display scale
  (sized for phones), 460 dpi at GNOME's scale 2.  Galaxy Companion's
  Subsystems page has App size (112-230; "Same as the desktop" is 160),
  written to `~/.config/droidloom/density-v1.json`, which Droidloom applies
  to open windows at once (scripts/test-android-density.py).  Set to 160
  on the owner's tablet.
- Still to check by the owner: the camera light/usage after closing the app,
  vibration felt in an Android app, the new size and the setting.

## 2026-12-15: fingerprint lost after wake-then-sleep (fprintd 1:1.94.5-6.gts9p2); a shutdown in sleep

Fingerprint: after a power-key wake the lock screen armed EL721 verify;
1 s later another press put the tablet back to sleep. fprintd suspended the
device on logind's PrepareForSleep (the EL721 driver has no suspend handler,
so libfprint cancels the verify and marks the device suspended); the lock
screen's worker then vanished and fprintd's close failed, "The device is
still busy": libfprint refuses to close a suspended device. fprintd dropped
the session with the device still open, so after the wake every Claim
failed to open it until fprintd exited idle (90 s later). Sources read:
fprintd 1.94.5 `device.c` (client vanished, Claim), libfprint 1.94.100
`fp_device_close` / `fpi_device_suspend_complete`. A plain client kill
during verify, and a verify ended by touch mode off, both closed cleanly.
Fix (packaging/fprintd/0003): close a device left open over suspend after
resume, and before opening it for a Claim. Installed; owner's check (wake,
press power again at once, wake, fingerprint) pending.

Shutdown in sleep at 15:49 (journal ends at "Performing sleep operation
'suspend'", empty pstore; it stayed off until the owner powered it on):
first real suspend of that boot, Droidloom running, charging at about
2.9 A (direct charger) at 38 %. Earlier sleeps today with the modem up were
fine (3 h, 6.5 min, 1 s). ramoops cannot help here (the bootloader clears
`sec-pmsg`, 2026-11-25) and lockdown forbids /dev/mem, so the bootloader's
own reset log is out of reach. Test: 10 RTC sleep/wake cycles on battery
with Droidloom running: 10/10. Next: the same on the charger.

Follow-up (2026-12-16): fprintd 1:1.94.5-6.gts9p2 owner-tested (wake, sleep at
once, wake: the fingerprint unlocks). Sleep on the charger (9 V PD, about
2.96 A into the battery, Droidloom running): 15 cycles of 60 s, 15/15; a
90-minute charging sleep from 87 % (owner-finished): fine. The shutdown is
not reproduced; listed in README's known issues.

## 2026-12-16: Wi-Fi connected while asleep, step 1 (kernels 881-882); adbd offline after reconnect

WoW suspend (`ath11k.wow_suspend`), measured with RTC sleeps:

- Interface down before sleep (as on 12-13), no WoWLAN triggers: 10/10,
  firmware kept running (no firmware boot at resume), full AOSD each sleep.
- Interface kept up (sleep hook skipped), NetworkManager
  `wifi.wake-on-wlan disconnect,magic`: NetworkManager keeps wlp1s0 activated
  into sleep. At every wake the AP deauthenticates the tablet (reason 7,
  class 3 frame from a non-associated station): the association is lost
  during sleep. Then NetworkManager's wake handling takes the device
  unmanaged and reconnects anyway.
- A magic packet 30 s into a 120 s sleep did not wake the tablet; at the RTC
  wake: MHI in M3, "SYS ERROR Detect", RDDM, recovery failed, Wi-Fi dead
  until reboot. Reproduces 12-13's crash.
- WAKE# (GPIO 96, PDC 109; One UI's `wake-gpio`) was requested by nothing.
  Kernel 881: `pcie-qcom-wake-irq.patch`, a dedicated wakeup IRQ, off until
  the controller's power/wakeup is enabled. It woke the tablet once at the
  start of a sleep, but the magic packet still crashed the firmware without
  asserting it.
- Kernel 882: `pcie_qcom.keep_votes_in_suspend` (off) keeps the PCIe
  interconnect/OPP votes through sleep: CXSD 0 in sleep, and the magic packet
  no longer crashes the firmware, but it still does not wake the host: the
  root port's PME interrupt (wake enabled) counted 0 and WAKE# did not fire.
  The AP still dropped the tablet (reason 7).
- ath11k configures a "WAKE" MSI user for the firmware but never requests
  it: upstream relies on the laptop platform for the host wake.

Reading so far: with the link idle in L1ss and XO stopped, the firmware
cannot reach the host (crash); with the votes kept it survives but its wake
indication goes nowhere. Android (cnss2 + msm PCIe) appears to take the
link down (L2) in system suspend with the firmware running and wake the host
through WAKE#; to be checked in Qualcomm's msm PCIe and cnss2 sources before
choosing between that and the WAKE MSI. Tablet restored to defaults (both
switches off, wakeups disabled, hook and connection as packaged).

adbd offline after a reconnect: the UsbFfs monitor thread's StopWorker()
waits for pthread_kill(worker, 0) to return ESRCH, which glibc does not for
an exited, unjoined thread; after any gadget rebind (unplug, MTP added, the
reconnect after Allow) the monitor slept forever, the connection was never
destroyed and adbd never reopened ep0 (thread stacks: monitor in nanosleep,
open and main threads on futexes). Patch `gts9u-adbd-stopworker-glibc.patch`
(gts9p-adbd 2.gts9p); build pending (needs root on the build host).

Wi-Fi in sleep, step 2 (kernel 885, `pcie_qcom.l23_in_suspend`, off by
default). Android: cnss2 (LineageOS sm8550 mirror of Qualcomm's source)
suspends the link with MSM_PCIE_DRV_SUSPEND when DRV is connected and
rejects system suspend without it on DRV platforms; without DRV it puts the
WLAN in D3hot and MSM_PCIE_SUSPEND takes the link to L2/L3 (PME_Turn_Off,
L23 ready, PERST# asserted, PHY, clocks and supplies off) with the firmware
running, and the endpoint's WAKE# brings it back (MSM_PCIE_EVENT_WAKEUP).
Mainline's dw_pcie_suspend_noirq implements the same L2/L3 entry but never
took it: pci_host_common_d3cold_possible() also requires the root port to
be in D3hot. With the switch the endpoints alone decide.

Test (WoW suspend, WAKE# wakeup enabled, Wi-Fi left up with WoWLAN
disconnect+magic): "link in L2/L3 for system sleep, endpoint kept powered";
the tablet woke within about a second through WAKE# (before the magic
packet), the link trained again, MHI resumed, no firmware crash, Wi-Fi
reassociated. Three more 60 s sleeps: the first two woke at once the same
way; the third ended in a hard reset with no log (journal stops before its
sleep). So the wake path works, but WAKE# fires right after L2 entry every
time, and the sequence is not safe yet. Switches off, hook and connection
restored. adbd fix (gts9p-adbd 2.gts9p): three gadget rebinds from the
tablet side all reconnected and re-authorised within ~0.2 s.

## 2026-12-18: sensors and GPS down after a charger boot (to fix)

Kernel/device 890 (`5400085`). The tablet was switched off overnight
(clean shutdown 23:03) and powered on by the charger: cmdline
`lpcharge=1`, default target `gts9p-charger.target`, charging screen at
22 s (battery 20 %). About 7 minutes later (436 s) the owner started the
desktop. Evidence: `work/logs/sensors-fail-20261218-1037.txt`.

- Modem/GPS: rmtfs (started by udev at 23.6 s, modem up at 25.4 s) was
  stopped by the switch to the desktop at 437 s, "stopped remote processor
  modem", and nothing starts it again. Likely the isolate from the charger
  target stops it; rmtfs and its gts9p-gnss companions need to survive the
  switch (IgnoreOnIsolate=, or be started again by the desktop path).
- Sensors: the ADSP (and the SSC in it) booted at 22 s during the charging
  screen, but hexagonrpcd-adsp-sensorspd and ubuntu-gts9u-sensor-registry
  only started after the switch (439 s). The SSC never became ready:
  ubuntu-gts9u-sensors-resume restarted sensorspd twice, then "SSC did not
  become ready; rotation will not work this boot"; iio-sensor-proxy found no
  sensors. On a normal boot the sensor PD's file daemon starts right after
  the ADSP. Either start the sensor stack in the charger target too, or
  restart the ADSP (or the sensor PD) when the desktop starts after a
  charger boot.
- Also seen: gts9p-minkgw skipped at boot, "ConditionPathExists=/dev/tee0"
  not met yet at 21 s (it is checked before /dev/tee0 appears; on a normal
  boot rmtfs pulls it later). Needs an ordering on the tee device instead of
  a condition.

Fixed (gts9p-charger 1.0-892, gts9p-gnss 1.0-893): the charger target also
starts gts9p-sensor-registry-provision, ubuntu-gts9u-sensor-registry and
hexagonrpcd-adsp-sensorspd; rmtfs and gts9p-minkgw have
IgnoreOnIsolate=yes; gts9p-minkgw waits for dev-tee0.device (udev rule
70-gts9p-tee.rules) instead of a one-off ConditionPathExists. Two test
charger boots (/etc/gts9p/charger-test-next-boot, continuing to the desktop
on its own): sensorspd up at 6.9 s under the charging screen, "SSC ready
after attempt 1" after the switch, SensorProxy HasAccelerometer true; the
first test still lost the gateway (pulled in by rmtfs only), the second
kept rmtfs, the modem, the gateway and LOC (16) through the switch.

## 2026-12-18: Wi-Fi connected while asleep, step 3 (kernels 895-898)

- 895, `pcie-qcom-qactive-override.patch` (Qualcomm's fal10_veto override in
  PARF_CFG_BITS_3 across the L2/L3 path): the hard resets are gone. WoW off,
  `l23_in_suspend`: 6/6 sleeps, CXSD on every one (~25 s of each 30 s);
  WoW on: 4/4 sleeps, no reset, no firmware crash, Wi-Fi back each time.
- But with WoW on, WAKE# fires 1-2 ms after L2/L3 entry on every sleep.
  Endpoint wakeup off (so no PME_En) is not a way out: the controller then
  cuts the endpoint's power under a WoW firmware (MHI "Resuming from non M3
  state (RESET)", then a kernel oops in mac80211 reconfig, reboot; log in
  `work/logs/l23-oops-20261218-2008.txt`). WoW and endpoint wakeup must stay
  together.
- 896, `pcie-dwc-l23-pme-off.patch` (`pcie_qcom.l23_pme_off`, clears PME_En
  and PME_Status before L2/L3, as Android leaves it): PMCSR was 0x810b, PME
  already pending in D3hot; WAKE# still fires.
- 897, `ath11k-log-wow-wake-reason.patch`: the firmware's reason is
  **WOW_REASON_PAGE_FAULT (58)** on every sleep, the same with only the magic
  trigger and while not associated.
- 898, `ath11k-wow-system-suspend-flag.patch` (`ath11k.wow_enable_flags`,
  0x20 = WMI_WOW_FLAG_SYSTEM_SUSPEND_WOW from Qualcomm's fw-api; mainline
  sends 0, which the header defines as runtime PM with DRV): PME no longer
  pending at entry (PMCSR 0x010b), but the page fault and WAKE# follow as
  soon as the link is in L2/L3.

Reading: this firmware (WLAN.HSP.1.1-04866.5, the Android build) keeps part
of itself paged in host memory and needs the link to reach it while in WoW.
That matches cnss2 rejecting system suspend without DRV on DRV platforms
("Firmware does not support non-DRV suspend, reject"). The L2/L3 + WAKE#
route therefore cannot keep Wi-Fi connected through sleep here; the link must
stay usable (DRV, or the votes kept, which costs CXSD). Tablet restored to
defaults (switches off, hook and connection as packaged).

NetworkManager (1.58.1, also main): on wake it takes down every wake-on-WLAN
device on purpose ("Belatedly take down Wake-on-LAN devices") and reconnects,
which would drop a connection kept through sleep. A small patch (keep an
activated Wi-Fi device, renew DHCP) is drafted, not applied.

Cleanup: the L2/L3-route patches are removed (`pcie-qcom-keep-votes-in-suspend`,
`pcie-dwc-l23-endpoints-only`, `pcie-qcom-qactive-override`,
`pcie-dwc-l23-pme-off`; in git history if ever needed). Kept for the DRV
work: `ath11k-wow-suspend-switch`, `pcie-qcom-wake-irq`,
`ath11k-log-wow-wake-reason`, and `ath11k-wow-enable-flags`
(`ath11k.wow_enable_flags`, now default 0 as mainline). DRV continues in the
`gts9p-drv` branch.

## 2026-12-18/19: Wi-Fi DRV (gts9p-drv branch), first steps (kernels 901-905)

Qualcomm DRV keeps the Wi-Fi PCIe link serviceable while the SoC sleeps:
the ADSP holds the link's votes and runs its L1ss sleep. The protocol is in
Qualcomm's pci-msm (glink channel `pcie_drv`: a 24-byte header and four
dwords per command, acknowledged by sequence number). The ADSP offers
`pcie_drv` and `mhi_sat` under Fedora. Stock DT: RC 0 (`cell-index 0`),
`qcom,drv-name = "lpass"`, L1ss timeout 5 ms, L1.2 threshold scale 2 value
150, `no-l0s-supported`, aux clock 20 MHz.

Kernel pieces (all off by default): `mhi-fast-suspend` (host-only M3, after
Qualcomm's MHI), `ath11k-drv-suspend` (`ath11k_pci.drv_suspend`: fast
suspend, chip kept in D0), `pcie-qcom-drv` (`pcie_qcom.drv_in_suspend`: the
`pcie_drv` client, host votes dropped by `drv_release`, CLKREQ override
cleared at resume, `drv_debug_cmd` to send one command and dump PARF
state). rpmsg char devices built in.

Results:
- Awake, the ADSP acknowledges every command (enable, L1ss sleep on/off,
  disable) with status 0.
- First real sleep (WoW, fast suspend, D0): the DRV enable sent from
  suspend_noirq crashed the ADSP: `pciedrv.c:240 Invalid device id
  devid:0` (it recovered; the sensors needed a reboot). The same command
  awake is accepted: the ADSP only looks the device up once it really
  takes the link.
- Awake with L1ss sleep on and Wi-Fi idle, the link goes down within
  seconds (LTSSM 0x5, CLKREQ override 0x20 -> 0x10) and does not come back
  after L1ss sleep off, override clear and DRV disable; same with L0s off.
  Once (with PARF_SYS_CTRL bit 3 also cleared) the tablet hard-reset and
  the WCN6855 stayed wedged until a clean reboot.

Reading: the firmware must take part. Qualcomm's WoW flag 0x10 is "Enable
L1SS sleep for PCIE DRV case", cnss2 announces DRV in the QMI host
capabilities (CNSS_DRV_SUPPORT), and the ADSP and the Wi-Fi firmware talk
over the MHI satellite (`mhi_sat`; MHI channels 50, 51, 70, 71, "ADSP_0-3",
event ring 3, offloaded to the ADSP). The "Invalid device id" fits a device
the ADSP never had registered through the satellite. Next: MHI satellite
support, the QMI DRV bit and WoW flags 0x30, then the sleep test again.
Awake L1ss tests cannot work without the firmware in WoW.

Later the same night (kernels 905-907):
- `ath11k-qcom-host-cap` (`ath11k.qcom_host_cap`, off): host capabilities
  as One UI's cnss2: no `nm_modem` bits (mainline tells the firmware it is a
  non-Qualcomm host with internal sleep clock, PCIe global reset and PME in
  D3cold) and the feature list TLV 0x27 with CNSS_DRV_SUPPORT. The firmware
  boots and associates normally with it, and the WoW page fault is gone.
- DRV sleep with it and WoW flags 0x30: the ADSP still dies on the enable
  (`watchdog received: pciedrv.c:240 Invalid device id devid:0`) within
  0.25 ms; the same with MHI's normal M3 instead of fast suspend, and after
  a hand-sent MHI satellite hello (accepted silently, no commands back).
- ADSP image strings (`adsp.b08`): pciedrv has an APPS channel and "remote
  IPC" channels for satellite clients ("SAT IPC Channel to client id",
  "Vote On cmd was received for device %d from %d", "Client %d is down,
  releasing any votes"), per-device init at boot, and the device-id check
  in its message processor ahead of the enable handler.

Not reached yet: a DRV handoff the ADSP accepts in suspend. Candidates: the
full MHI satellite (the Wi-Fi side as a pciedrv client with its own votes),
or a precondition visible only in the ADSP's own log. Tablet restored to
defaults (switches off, no modprobe option, hook and connection as packaged).

## 2026-12-22: Wi-Fi DRV: the ADSP takes the link in sleep (kernels 908-909)

The "Invalid device id devid:0" crash was ours. An ADSP coredump
(`remoteproc1/coredump` enabled, copied out of devcoredump before its
5-minute expiry) gave no readable ulog, so the pciedrv code was read
instead: the split `adsp.mdt`/`adsp.bNN` image squashed into one ELF and
disassembled with `llvm-objdump --triple=hexagon` (strings in the segment
at 0xf0107000). `pciedrv_proc_enable_cmd` reads the device index from the
second payload dword and `ERR_FATAL`s at line 240 when it is above 1; the
fatal message does not carry the value, so it always prints 0. The sleep
path sent `bridge->domain_nr`, which stays `PCI_DOMAIN_NR_NOT_SET` (-1)
without `linux,pci-domain`; the awake debug knob sent 0 explicitly. Fixed
(the bus's PCI domain).

Also from the disassembly: `pciedrv_core_drvenable` only warns when APPS
has not voted against ADSP power collapse (cnss2 sends 0xc0000007 after MHI
power-on and 0xc0000008 at power-off); a failure to turn the link's
resources on is fatal (line 248).

Results on 908 (`ath11k.qcom_host_cap=1`, WoW flags 0x30, fast suspend,
`drv_in_suspend`, power-collapse vote sent by hand):
- 40 s and 120 s sleeps: "link handed to the ADSP for sleep (release 0xb,
  L1ss sleep on)", the whole sleep, then "link back from the ADSP, link
  up"; no ADSP crash, Wi-Fi associated after the wake (NetworkManager still
  deauthenticates and reconnects on wake). CXSD cannot be read with USB
  connected (adb).
- Magic packet 40 s into a 120 s sleep: the firmware matched it (wake
  reason 10 RECV_MAGIC_PATTERN, read at resume) but the tablet slept on to
  the RTC alarm. With the link up the chip signals by MSI, not WAKE#
  (GPIO 96 fired once in all runs), and the MSIs are GIC ITS LPIs that
  suspend_device_irqs() masks; `enable_irq_wake()` on them fails with
  -ENXIO (no `irq_set_wake`, no `IRQCHIP_SKIP_SET_WAKE`).
- 909: `irqchip-its-msi-wake` (ITS PCI MSI chips accept wake; drivers opt
  in per vector) and ath11k arming its MSI vectors for wakeup in the DRV
  sleep. Still no wake: the firmware has its own wake vector (cnss2's MSI
  user "WAKE", vector 13 in the same 32-vector layout ath11k uses), which
  cnss2 gives it in the QMI host capabilities (`wake_msi`, TLV 0x11) and
  ath11k neither sends nor requests.
- 909 rebuilt (same version): `ath11k.qcom_host_cap` also sends `wake_msi`
  ("wake msi 13" in the log) and the DRV sleep requests vector 13
  (`ath11k_wake`) and arms it. The firmware then raises the wake MSI on the
  magic packet, but it is delivered only when the RTC alarm wakes the
  SoC. With every CPU held at WFI (cpuidle state1 disabled) the magic
  packet wakes the tablet within ~2 s (wake IRQ = `ath11k_wake`); with only
  cpu0 at WFI (CPUs 1-7 power-collapsing, so the cluster and APSS cannot
  go down) it also wakes. So CPU power collapse is fine; an LPI cannot wake
  the SoC from the cluster/APSS-off domain states (`cluster-sleep-0` L3
  off 0x41000044, `cluster-sleep-1` APSS/LLCC off 0x4100c344; stock DT has
  the same two). The PCIe SPIs (140-148) are not in the PDC map either.
  The ADSP's CLKREQ# handler only brings the link up (no message to APPS).
  Open: how One UI gets an MSI through APSS off (Android uses the same
  states and the same ITS `msi-map`).
- Never send the power-collapse vote (0xc0000007) twice: the second one is
  fatal to the ADSP ("pciedrv_core.c:1656 DRVSS PC Already disabled"). DRV
  works without the vote.
- CXSD with DRV is still unmeasured: USB (adb) blocks it on its own.

Tablet restored to defaults afterwards (switches off, no modprobe option,
hook and connection as packaged).

Later the same day (909, switches on by hand; `claude-drv-arm` and
`work/drv/drv-magic-test.sh` drive the tests):
- With USB connected, every magic packet woke the tablet within ~1 s
  (wake IRQ `ath11k_wake`), for `drv_release` 0, 0x1, 0x2, 0x8 and 0xb,
  with and without the power-collapse vote, and at 20/40/60/90 s into the
  sleep (8 of 8). The earlier miss did not come back; the "APSS-off blocks
  the LPI" reading above was wrong.
- Without USB (tests over ssh, Wi-Fi stays associated through the sleep):
  - 300 s DRV sleep, no packet: CXSD ~300 s and AOSD ~299 s of it (2 CXSD
    entries, 40 APSS sleeps); link handed back up, no ADSP crash.
  - Magic packet 150 s into a 300 s DRV sleep: woke ~3 s after the packet,
    out of CXSD (wake IRQ `ath11k_wake`, reason 10 RECV_MAGIC_PATTERN).
  - 600 s each: DRV sleep CXSD 601 s, AOSD 598 s; plain sleep (Wi-Fi down,
    as packaged) CXSD 600 s, AOSD 0 s. The gauge has no charge counter and
    `current_avg` read at resume is dominated by the resume, so the battery
    cost needs a long (overnight) capacity comparison.

## 2026-12-22: Wi-Fi in sleep becomes an option (kernels 914-919, gts9p-device 917, galaxy-companion 151)

- One switch: `ath11k.drv_sleep` (patch `ath11k-drv-sleep`, replacing
  `ath11k-drv-suspend`, `ath11k-qcom-host-cap` and `ath11k-wow-enable-flags`)
  and `pcie_qcom.drv_in_suspend`; pcie-qcom's releases, L1ss timeout and aux
  clock fixed as tested, debug knob gone.
- `gts9p-wifi-sleep` + udev rule (gts9p-device), Galaxy Companion switch
  (`wifi-in-sleep` branch), `NetworkManager` 2:1.58.1-4.gts9p1 (Fedora's
  package with the WoWLAN-at-wake patch; Epoch 2 holds back Fedora's NM
  updates until it is rebased).
- Found while testing: (1) turned on at run time, the firmware had not got
  the host capabilities; mac80211 still put it into WoW while ath11k
  powered the chip down, it page-faulted and its PME woke the tablet; the
  link was also handed to the ADSP. Fixed: the helper restarts ath11k when
  turned on, and the link is handed over only with an endpoint in D0.
  (2) the wake MSI handler leaked across a driver unbind and the vector
  could not be armed after a rebind (no wake): now requested per sleep.
  (3) QRTR reset/prepared its MHI channels across the fast suspend and
  failed both ways: MHI marks `fast_suspended` and QRTR skips them.
- Tested on 919 without USB: magic packet wakes from CXSD (1-3 s), after
  off/on, after an ADSP stop/start, with the radio off; CXSD/AOSD ~100 % of
  a 600 s sleep.
- The RPM builds under qemu exhausted the build host's 16 GB (NM's
  `-flto=auto` ran ~80 lto1): NM now builds with 4 jobs and -flto=4.
- `ubuntu-gts9u-panel-coldboot-recover` fails intermittently (its boot-time
  suspend cycle is refused with EBUSY, Wi-Fi detached), also on boots before
  this work: not investigated.
- NetworkManager 2:1.58.1-4.gts9p1 installed (built without LTO under
  qemu; its tests: 83 pass, 3 fail as in any rootless container:
  platform-general, netns, shared-general). Magic-packet wake from a DRV
  sleep: no deauthentication, the connection stays, DHCP renewed with the
  same address 25 ms after the wake. Mode turned off again afterwards and
  the test tools removed from the tablet (the claude-sleep-log hook stays
  for the battery comparison).

## 2026-12-22: boot failures, egoptbds.dat, split super, CDSP (kernel 931, gts9p-device 935)

- `ubuntu-gts9u-audio-session` failed on most boots: the S9+ speaker tuning
  hides the card's sink (WirePlumber `hide-parent`), so no sink of the card
  was ever visible. A stream routed to one of its ALSA sinks now counts; a
  card not yet listed and a missing output get 20 s before a WirePlumber
  rebuild. Now one rebuild at most (the late-UCM case), ready ~2 s later.
- `var-lib-nfs-rpc_pipefs.mount` failed at every boot: gts9p-kernel ships
  no NFS modules. A drop-in skips it unless sunrpc exists.
- `ubuntu-gts9u-panel-coldboot-recover` failed on about half the boots, the
  panel then dark until the next sleep: the boot-time platform cycle got
  -EBUSY (a wake event in the device suspend step, or a refusal before any
  step). Every -EBUSY is retried (up to 5). Three boots: recovered each time,
  twice after retries.
- `gts9p-fingerprint` ships this tablet's One UI `egoptbds.dat` as the
  provisioner's fallback (model data; the X910's works here too).
- From PR #2 only the split-`super` fix: partitions in several extents are
  mapped read-only through device-mapper. Its egoptbds.dat import is not
  needed.
- PR #6 merged (CDSP node, started on demand). A running CDSP failed ~15 s
  after every wake (`sleep_statsi.c:532`): the sensor recovery replaces the
  proxy's QMI client, and the light sensor stream's teardown makes the CDSP
  firmware fail, with or without a sleep (`ssccli --sensor light`, a proxy
  stop; 2 of 5 light teardowns, none for the other sensors or for D-Bus
  claims). `gts9p-cdsp` stops a running CDSP before sleep and
  `gts9p-cdsp-resume` starts it after the sensor recovery: two clean cycles.

## 2026-12-23: awake battery: display idle, display-off drains (kernels 941-943, touchup 1.7.2-2)

Measured on battery with `scripts/gts9p/measure-power.py` (median of 1 Hz
fuel-gauge samples). Display off means Mutter `PowerSaveMode=3` with only a
logind sleep inhibitor: `gnome-session-inhibit --inhibit idle` turns the
display back on and invalidated earlier "display off" numbers.

- Display on, idle (brightness 20): ~2630 mW. `msm.dpu_idle_release`
  (default off): once a command-mode CRTC's last frame is done, its
  bandwidth vote goes to 0 and the DPU core clock to its lowest OPP
  (514 → 200 MHz); the next commit raises both before the kickoff. Mainline's
  `enable_bw_release` never fires on a desktop: `bandwidth_ref` is taken by
  every atomic check, test-only ones included. First version (941) left the
  3 GB/s vote: the aggregate reads each CRTC's committed `new_perf`, not
  `cur_perf`; 943 votes only the other CRTCs. 50-90 mW less, no glitches
  over the night's tests. DDR still follows the CPU votes.
- Display off, awake: 622-647 mW at the start, 551 mW after the fixes:
  - adbd looped every second with no cable: Android's adbd expects an
    always-bound gadget, and the controller refuses one with nothing
    attached, so it gave up waiting for FUNCTIONFS_BIND and started over:
    ~7 journal lines a second (with the kernel's FunctionFS warnings), all
    day. `gts9p-usb-gadget` now freezes the adbd unit (cgroup freezer) once
    its descriptors are written and nothing is attached, and thaws it before
    binding. UFS runtime-suspended 66 % of the time, from 37 %. To test:
    adb after plugging in.
  - TouchUp's floating rotate button claims the accelerometer at login
    (orientation lock on) and never released it: ~33 glink interrupts a
    second from the ADSP's sensor stream, and as many wakeups of
    iio-sensor-proxy, dbus-broker and gnome-shell. Patched (touchup
    1.7.2-2): released while the display is off and claimed again when it is
    on. The claim is per D-Bus connection and the Shell's is the same, so the
    Shell's auto-rotate claim follows too.
  - After a sleep with double tap to wake, the touch controller returned to
    full scanning with the display still off (6-7 interrupts a second,
    keeping its I2C controller on). `stm_fts1ba90a.display_lowpower`
    (default off) follows the panel (`drm_panel_follower`, `panel =` in the
    DT): low-power mode with the double tap armed before the panel is
    disabled, as Android does, kept through system sleep, normal again once
    the panel is enabled. 66 → 0 interrupts in 10 s after a wake.
  - The USB controller never runtime-suspended (`power/control` = on): with
    `auto` and no cable all USB clocks and the USB clkrefs go. Only a test
    udev rule on the tablet so far (`/etc/udev/rules.d/90-claude-usb-autosuspend.rules`);
    plug-in behaviour untested.
  - Remaining with the display off: the Wi-Fi PCIe link (pipe, aux, axi,
    clkref, gpll0: always), UFS (part-time), and the Bluetooth UART while the
    S Pen's BLE link is up (~25 interrupts a second). CPU cluster: its
    deepest state (S1) is entered while awake, so it does not hold XO. CX
    voters: `ufs_phy_gdsc`, `pcie_0_gdsc`, `898000.serial`. CXSD/AOSD count
    0 while awake.
  - `clk_summary` fails (EACCES) once `va_macro`'s `fsgen` clock cannot be
    runtime-resumed (`release_votes_when_idle`): read
    `/sys/kernel/debug/clk/*/clk_enable_count` instead. To fix.
  - The fingerprint overlay never stopped its poll with the display off: it
    read `MetaMonitorManager.power_save_mode`, which is not introspectable
    (undefined, so "on"); now asked over D-Bus (`PowerSaveMode`). It also
    leaked poll sources since e9e2607 (the immediate tick on display-on could
    install a second timeout that `_stopPanelPoll` could not remove); each
    tick now schedules the next, one source at a time. Pulses with the
    display off: 20 → 0 in 10 s (~12 system-bus messages a second less).
    Display off then 543 mW, 469 interrupts a second.

Wi-Fi DRV while awake (kernel 945, experiment: `pcie-qcom-drv-idle`
exports `qcom_pcie_drv_idle()`, `ath11k-drv-idle-test` adds a root-only
`drv_idle_test` attribute on the ath11k PCI device that masks the device's
interrupts, data, CE and MHI, and hands the link over; not used by anything):
- The ADSP takes the link with the system awake, and gives it back; Wi-Fi
  reconnects and pings afterwards, no ADSP or SMMU errors.
- Interface down, display off: the host PCIe clocks go (pipe, aux, axi → 0),
  DDR starts entering its low-power state (2128 entries in 90 s, 0 before),
  557 → 524 mW. CXSD still 0 (UFS, Bluetooth UART).
- Interface up and connected: worse, 556 → 675 mW and only 71 DDR entries:
  the firmware, not told, keeps receiving and DMAing frames into rings nobody
  services, and the link never idles. A connected idle link needs the
  firmware in WoW with MHI in M3 (the system-sleep DRV state) while awake,
  which mac80211 has no driver-initiated way to do: every driver call would
  have to resume first, and with the display off NetworkManager dumps the
  station every 2 s, wpa_supplicant scans every 1-2 min (with a survey dump)
  and background traffic sends ~50 frames a minute. Not pursued: at most
  ~30 mW. With the display off for long, sleeping with Wi-Fi kept (DRV,
  CXSD ~100 %) is the deep-idle path.

## 2026-12-23: two fixes, and Wi-Fi after a DRV sleep that loses the link (kernel 947)

- `clk_summary` unreadable (EACCES) after any system sleep: `va_macro`'s
  system suspend force-suspended it (runtime PM off) but, when the votes had
  already been dropped by the runtime suspend, its resume returned without
  `pm_runtime_force_resume()`: runtime PM stayed disabled until reboot (also
  no VA capture). `lpass-va-macro-sleep-runtime-pm`. Tested: readable after
  a sleep.
- `qcom-apm ... CMD timeout for [1001021]` on every boot: the ADSP never
  answers `APM_CMD_GET_SPF_STATE`, and q6apm's probe waited 5 s for it with
  the sound card waiting behind. The result was only kept for
  `q6apm_is_adsp_ready()`, which asks again itself.
  `q6apm-no-probe-state-query`: first card control 20.6 → 15.0 s after boot.
- USB autosuspend rule packaged (`80-gts9p-usb-autosuspend.rules`); adb and
  MTP tested by the owner with it, also a non-PD connection.
- A DRV sleep (07:40, kernel 945) came back with the link down ("DRV: link
  back from the ADSP, link DOWN"): the chip stayed in D3cold, mac80211's
  resume failed and Wi-Fi was dead until reboot (USB failed in the same state
  too). 1 of 26 DRV sleeps in the journal; the others all came back up.
  - `pcie-qcom-drv-relink`: a link given back down is trained again as a
    resume without DRV does (PERST, PHY, link), which restarts the chip;
    `pcie_qcom.drv_relinks` counts it, `drv_test_relink` (test, off) forces
    it.
  - First tried ath11k's crash recovery (reset_work) after the failed WoW
    resume: the firmware reloaded but it deadlocked on the RTNL lock with
    mac80211's failed reconfiguration (screen froze; hard restart). Dropped.
  - `gts9p-wifi-recover` (system-sleep hook): when `drv_relinks` grew in a
    sleep, a transient unit rebinds ath11k 5 s after the wake (a fresh probe,
    as at boot). Tested with `drv_test_relink`: by hand, then automatic:
    rebinding 5 s after the wake, associated 74 s after it (the unbind waits
    out ~58 s of timeouts on the dead firmware).

## 2026-12-23: Wi-Fi wake on connections; panel refresh rate for real (kernels 948-960)

- Wake on an incoming connection (`gts9p-wifi-sleep`): four WoWLAN patterns
  from the Ethertype (IPv4/IPv6 TCP SYN, plain and ECN), besides the magic
  packet. `gts9p-wifi-wake` turns off the display GNOME turns on at the
  resume, stays awake while a connection to a listening port is open, and
  sleeps again 30 s after the last one. Tested: ssh to a sleeping tablet
  connects in ~10 s, sleeps 45 s after the session, and wakes again.
- DRV sleep on the current setup (S Pen BLE, USB autosuspend): CXSD 120.4 s
  of a 123 s sleep.
- Refresh rate. Our driver never sent the panel's VRR commands: every mode
  ran the DDIC at 120 Hz. From Samsung's panel data
  (`GTS9P_ANA38407_AMSA24VU05.dat`):
  - VRR_SETTING: 0x60 picks the drive (0x00 120 Hz, 0x10 60 Hz), DD how
    often each frame repeats, B9 80 00 00 00 / AA AA AA AA.
  - Modes: one timing at 120/60/30/24/10 Hz (vtotal x 1/2/4/5/12), so the
    DSI clock and the tear check's vsync count stay the same.
  - `drm-panel-switch-mode` + `msm-dpu-seamless-refresh`
    (`msm.seamless_refresh`): a mode change that differs only in vertical
    blanking skips the mode-set; the panel is told in the CRTC flush. Found
    on the way: the tear check must be rewritten (with the 120 Hz window the
    host wrote while the panel read: flickering patches); the kickoff waits
    must scale with the frame (84 ms < a 10 Hz frame: kickoff timeout, the
    display stalled); the panel commands must come after the perf update
    (with `dpu_idle_release` the bandwidth vote is 0 between frames: DSI
    errors, a garbled screen).
  - Tested: no black flash at any switch, 10 Hz visibly choppy, no freeze
    over 3 minutes at 10 Hz.
  - Power, static screen: frame repeat (the "PHS" modes) saves nothing
    (2535-2574 mW at every rate); the real 60 Hz drive does: at brightness
    442, 2847 → 2262 mW at 60 Hz, 2299 mW at 30 Hz (-20 %); at 20, 2566 →
    2080/1991 mW.
  - The 60 Hz drive tints the picture cyan at low brightness (WRDISBV 20 to
    160). Samsung's GLUT offsets (converted into
    `/usr/lib/firmware/samsung/ana38407-amsa24vu05-glut60.bin` by
    `scripts/gts9p/make-panel-glut.py`) change nothing visible: the level's
    row, none and the full-brightness row looked the same (`ns_glut` test
    switch); possibly `93 20` ("120 GLUT Set") selects the 120 Hz table.
    So the 60 Hz drive is used from 320 up, frame repeat below 280; crossing
    switches the drive without a visible change. 24/10 Hz stay frame repeat.
- `dpu_idle_release` was broken under touch (a garbled, then black screen):
  the previous frame's done work released the votes after the next commit's
  flush had raised them but before its kickoff counted. The tests the night
  before were static only. `msm-dpu-idle-release-race`: a per-CRTC lock and
  a commit-in-flight flag. Tested: 4 minutes of scrolling and dragging, then
  6 minutes together with idle refresh switching: no display errors.
- Galaxy Companion GNOME page: "Lower the refresh rate when idle"
  (`galaxy-companion-idle-refresh`): 30 Hz after 5 s without input, back at
  the first touch; not while idle is inhibited (video); insensitive when the
  chosen rate is 30 Hz or lower. Tested: 10 switches in 6 minutes, nothing
  visible to the owner.
- Bluetooth stayed off for a boot (first time in 30): the address helper's
  re-initialisation overlapped the Wi-Fi firmware boot on the WCN6855 and
  the controller stopped answering (`0x1003 tx timeout`). The helper now
  finds the controller by driver and re-probes it when the address does not
  take.
- `va_macro` runtime PM stayed disabled after a sleep (clk_summary EACCES, no
  VA capture): fixed. q6apm's probe no longer waits 5 s for a state the ADSP
  never reports: the sound card is up 5.5 s sooner.
- Wi-Fi after a DRV sleep whose link came back down (1 of 26): pcie-qcom
  trains it again and `gts9p-wifi-recover` rebinds ath11k (74 s to
  reconnected). ath11k's crash recovery tried first deadlocked on RTNL.

## 2026-12-23: thermal throttling under sustained load (kernel 931)

`thermal-test.sh` (kept outside the repository): 60 s idle, 900 s of load,
180 s idle; every ~2 s the hottest CPU, GPU and memory zones, the battery,
each cluster's `cpuinfo_avg_freq` (the little cluster has none: its
`scaling_cur_freq`), the prime core's requested frequency, the GPU
frequency, the cooling devices and the `dcvsh-irq` counts. Load: one
Python sha512/zlib loop per CPU plus `glxgears -fullscreen` with vsync off.
Balanced power mode, on the charger at 100 %, room temperature.

| Minutes of load | CPU °C | GPU °C | mem °C | battery °C | little / middle / prime MHz | GPU MHz |
| --------------- | ------ | ------ | ------ | ---------- | --------------------------- | ------- |
| 0–1             | 92.6   | 59.8   | 65.4   | 22.9       | 2016 / 2241 / 2622          | 628     |
| 4–5             | 94.6   | 70.8   | 74.9   | 23.4       | 2016 / 1905 / 2253          | 655     |
| 9–10            | 94.8   | 72.4   | 76.2   | 23.9       | 2016 / 1815 / 2123          | 673     |
| 14–15           | 94.7   | 72.9   | 76.5   | 24.4       | 2016 / 1797 / 2106          | 641     |

The CPU reaches 94 °C about 4 s into the load and then stays flat: over the
15 minutes the hottest CPU sensor read 94.0–95.2 °C in 9 of 10 samples and
96.4 °C at most (9 of 434 samples at 96 °C or more). That is the firmware's
LMh: the prime cluster's `dcvsh-irq-7` count went from 96 to 294, and the
prime core averaged 2.1–2.6 GHz a minute while `scaling_cur_freq` kept
reporting the requested 2956800. The kernel's own CPU trips (passive at 90
and 95 °C) have no cooling device, as in mainline's sm8550 tree, and every
cooling device stayed at state 0. The GPU never reached its 85 °C passive
trip (peak 74 °C), so its devfreq cooling was not exercised and it ran near
its 680 MHz maximum throughout; a heavier GPU load is needed to test it. No
thermal, throttling, GPU hang or fault messages in the kernel log. Not
measured: skin temperature; there is no skin limit like Android's thermal
service.

## 2026-12-23: gyroscope on Galaxy Companion's Sensors page (galaxy-companion 78eda81)

`ssccli --sensor gyroscope` (libssc 0.4.4) streams about 25 readings/s;
at rest X −0.03, Y −0.01, Z −0.01. ssccli prints "m/s"
(`libssc-cli.c`: `X=%f Y=%f Z=%f m/s`), but the values are the SSC's
angular velocity in rad/s. The Sensors page now runs a gyroscope stream
with the others and lists X/Y/Z and the rotation speed in °/s (0.5 s mean).
`scripts/test-sensors.py`: 12/12. The page's stream code against the live
sensor: 102 readings in 4 s, mean 0.71 °/s at rest. The page itself has not
been opened on the tablet yet (needs the rebuilt galaxy-companion RPM).

iio-sensor-proxy has no gyroscope D-Bus interface (accelerometer, light,
compass and proximity only), so no desktop application can use it; adding
one would be an API nothing calls. Android apps through Droidloom would be
the real consumer; Droidloom is not installed on this tablet, so its sensor
path was not checked.

## 2026-12-23: the gyroscope's units, measured (libssc 0.4.4-2.gts9p, not yet built)

libssc 0.4.4's ssccli prints the gyroscope as `X=… Y=… Z=… m/s`, and
`data/ssc-sensor-gyroscope.proto` calls the field a velocity in m/s. A
gyroscope reports angular velocity. Measured on the owner's SM-X810:
`ssccli --sensor gyroscope` at 26 Hz, integrated over 25 s with the tablet
flat on a table and turned a quarter turn by hand. Z went from +3° to
−79…−80° and stayed there (range 86°), X about 20° (the hand's tilt), with a
bias of about 0.6 °/s at rest. Read as rad/s, the turn comes to 82–86°;
read as anything else it would not be near 90°. **The values are rad/s.**

Two earlier 12 s captures showed no turn: the capture started a few seconds
after the owner's "go", after the turn. ssccli flushes after every line, so
output buffering was not the cause.

Upstream had fixed the label on 2026-11-30 (Codeberg issue #137, PR #138,
commit `3e1c797`), after v0.4.4. The package carries that commit as
`libssc-cli-correct-gyroscope-unit.patch`, and
`libssc-list-gyroscope-document-rad-s.patch` corrects the proto comment and
adds `'gyroscope'` to `--sensor`'s help (which already accepted it); the
owner sends that one upstream. Both drop out at the next libssc release.
libssc release 2.gts9p. Checked: the four patches apply in order to the
pinned v0.4.4 tarball. Not compiled or installed. Galaxy
Companion's parser ignores the unit and is unaffected.

## 2026-12-23: automatic brightness on GNOME 51 (gnome-settings-daemon 1:51.1-2.gts9p1, not yet built)

Baseline (kernel 931, gnome-settings-daemon 51.1-2.fc45, gnome-shell 51.2):
`ambient-enabled` true, backlight 2047/2047 in a dark room. The sensor
works: `ssccli --sensor light` ~3 Hz, 0 lux in the dark, up to 8382 lux
under a phone light, 0 covered; SensorProxy `LightLevel` 0.

GNOME 51 splits the job: gsd-power turns lux into a target and sends it to
gnome-shell (`org.gnome.Shell.Brightness.SetAutoBrightnessTarget`), which
sets target + slider − 0.5 (`js/misc/brightnessManager.js`). Measured
through that call with the slider at 100 %: target 0 → 1033, 0.2 → 1438,
0.5 → 2047; `-1` (auto off) restored 2047. So at a full slider the panel
never goes below half.

Causes in gsd-power 51.1 (`plugins/power/gsd-power-manager.c`), from the
code:

1. `LightLevel <= 0` is discarded, so a dark room (exactly 0 lux on the
   VEML3328) never lowers the target.
2. iio-sensor-proxy emits `LightLevel` only on change; the moving average
   (time constant ~1.6 s) is stepped only by those signals, so a steady
   reading arrives once and the average stops partway (~17 % at 3 Hz).
3. `iio_proxy_vanished_cb` clears the proxy but leaves `light_claimed`
   TRUE; on reappearance `iio_proxy_claim_light()` returns early, with no
   ClaimLight and no signal handler. `ubuntu-gts9u-sensors-resume` restarts
   the proxy after every wake, so automatic brightness ends at the first
   sleep (until auto-brightness is toggled or the screen blanks).

`gsd-power-ambient-dark-and-sensor-restart.patch` accepts 0 (the baseline
still waits for a lit reading, as it divides by it), re-steps the average
every 500 ms until within 0.5 %, and drops the claim when the service
vanishes. Package: `packages/gnome-settings-daemon`, Fedora's 51.1-2 spec
with Epoch 1, the gnome-srpm-macros version macros spelled out and an
explicit changelog.

Checked: the patch applies to the 51.1 tarball (sha256 pinned, same as
Fedora's sources file) and reproduces the edited file. **Not compiled** (no
toolchain on the tablet), not installed, not physically tested. Pending:
`scripts/build-rpms.sh gnome-settings-daemon`, install, then dark room /
light / covered with the slider at mid, and the same after a sleep.

## 2026-12-23: low-power checks, background wakeups, Wi-Fi latency, touch sensitivity (kernel 976)

- UFS: already as Qualcomm's own: runtime suspend to SLEEP + HIBERN8
  (rpm_lvl 3), system sleep to power-down + link off (spm_lvl 5), clock
  gating 150 ms, auto-hibernate 150 ms. Auto-hibernate at 5 ms measured the
  same (562/539 against 575/541 mW, display off), so nothing changed.
- Bluetooth UART: the controller's in-band sleep works (votes off 91 % of
  the time). The host still keeps its UART clock: `hci_qca`'s
  `__serial_clock_off()` is an empty stub, and gating the clock would need
  the RX line as a wake interrupt (Android's msm_geni_serial has one,
  mainline not). Not done: Wi-Fi holds CX awake anyway.
- GPU IFPC: mainline enables it for X1-85 and A750 (`a750_ifpc_reglist`),
  not the A740 (no quirk, no list). With the screen idle the GPU is in
  slumber already, so only rendering would gain; using another GPU's list is
  a guess that risks hangs. Not done.
- Background wakeups. WirePlumber/libcamera: one camera scan per session
  start, none at resume (1 per boot over boots with 1-7 sleeps); the three
  camera relays, localsearch and gnome-software used 0-1 CPU ticks a minute
  with the display off. The real ones (dbus-monitor):
  - galaxy-companion-hardware subscribed and unsubscribed three dconf signals
    twice a second (new GSettings objects for the flashlight's stored level
    in every API refresh) and asked for the pairing service's owner every
    second (a new proxy per sample): both kept now.
  - galaxy-companion-spen-pairing fetched BlueZ's object tree every 2 s,
    screen on or off: cached, dropped on BlueZ's change signals.
  - ubuntu-gts9u-fingerprint-ui listens to every NameOwnerChanged on the
    system bus; small, left.
- Wi-Fi latency is 802.11 power save: frames for the tablet wait for the
  next beacon. Pings every 250 ms: 169 ms average (up to 1037 ms) with power
  save, 14 ms without, but without costs ~350 mW with the display on.
  `ath11k-ps-timeout` adds `ath11k.ps_timeout_ms` (the firmware's inactivity
  time; 0 keeps one beacon interval): 200 ms 75 ms, 500 ms 36 ms (+~20 mW),
  1000 ms 27 ms (+~110 mW). gts9p-device sets 500.
- Touch sensitivity: the stock module's `glove_mode` (Android's Touch
  sensitivity) sets BIT(3) of the touch function mask, sent as 0x30 + u16;
  the stock driver starts from 0x61 (`fts_probe`). Its `sensitivity_mode` is
  a factory measurement and there is no threshold setter, so on/off.
  `stm_fts1ba90a.high_sensitivity`, sent at start, after low-power mode and
  when scanning restarts (the driver now sends 0x61 as the stock one does);
  Galaxy Companion's System page has the switch.

## 2026-12-23: Fingerprint optical data from Android, developer additions, bug reports

- **Issue #7 (Mac picks the role at random):** `sm5714_usbpd_start_toggling`
  hands a DRP port to the SM5714's autonomous DRP engine (`CC_CNTL1=0x40`)
  whatever TCPM's preferred role is, so `try-power-role = "sink"` has no
  effect and two dual-role ports settle by toggle timing. No Mac here:
  asked the reporter for TCPM logs (`/sys/kernel/debug/usb/tcpm-9-0033/log`,
  drained by reading) for both outcomes and for a manual PR swap
  (`echo sink > /sys/class/typec/port0/power_role`). Either a Try.SNK in
  `start_toggling` or a swap after a source attach follows from that.
- **egoptbds.dat (issue #1):** `gts9p-fingerprint-calibration` (gts9p-device)
  imports a file named egoptbds.dat or Android's copy (left by the Dualboot
  app in `/var/lib/gts9p-fingerprint/inbox`, imported by a boot unit), keeps
  it in `/var/lib/gts9p-fingerprint/egoptbds.dat` (the provisioner prefers it
  to the packaged generic one), installs it where libfprint reads it and
  publishes `status.json` (generic/android/file/efs). Galaxy Companion warns
  on the Fingerprint page while the generic one is in use and offers a file
  picker; the Dualboot app copies Android's
  (`/data/vendor/biometrics/meta/egoptbds.dat`) once automatically, again on
  request, or to `/storage/emulated/0`. Tested on the tablet: import, inbox,
  wrong-name refusal, reset, fprintd still opening the reader. The owner's
  saved file is identical to the packaged generic one (it came from this S9+).
- **Developer page:** current refresh rate (`panel_refresh`, now 0644, and
  the new `panel_drive`, kernel 981), the fingerprint data source with
  "hide the warning" and "reset to generic", and a bug report dialog.
  `galaxy-companion-bug-report` (polkit, read-only) collects 15 areas plus
  package versions (~130 files, ~50 s for everything, ~240 kB) and redacts
  network names, MACs, public IPs, login/host names and serials, including
  the USB gadget serial; no leak found in a full report on the tablet.

## 2026-12-23: automatic brightness the way Android does it (gnome-settings-daemon 1:51.1-2.gts9p2)

With 1:51.1-2.gts9p1 installed, automatic brightness works but the owner
found it too sensitive: it changes brightness often. From the code:
gsd-power's moving average has a time constant of about 1.6 s and no dead
band, a target goes to gnome-shell every 100 ms, and the target is the
light level scaled linearly against 1.5 times the level at the last slider
change (`brightness = lux * 100 / (1.5 * ref)`). At a 100 lux reference, a
shadow to 50 lux takes the target from 67 % to 33 % within a few seconds;
gnome-shell 51 applies each target at once (`brightnessManager.js`, no
animation).

Android's AutomaticBrightnessController instead averages over a short and a
long window, moves the ambient level only when both leave a band around it
(+10 %, −20 %) for a debounce time (4 s up, 8 s down), maps lux to
brightness through a fixed curve and ramps slowly. A prototype of that
logic (Python, outside the repository) ran on the tablet with
`ambient-enabled` off and called
`org.gnome.Shell.Brightness.SetAutoBrightnessTarget` itself; that call has
no sender check. The owner, slider at the middle, room light on and off:
"feels better, dimming is a bit slow" with Android's 8 s darkening debounce
and a 10 %/s ramp down (about 14 s from 68 % to 10 %, of which 8.5 s
waiting); "dimming feels good" with 4 s and 20 %/s (about 7–8 s).

`gsd-power-ambient-android-style.patch` (after the dark-and-sensor-restart
patch) puts the tuned logic into gsd-power:

| Setting | Value |
| ------- | ----- |
| Sampling | cached `LightLevel` every 250 ms (replaces the settle timer) |
| Averages | 2 s and 10 s |
| Dead band | brighten above max(1.10 × ambient, ambient + 3 lux), darken below min(0.80 × ambient, ambient − 3 lux), both averages |
| Debounce | 4 s either way |
| Curve | over log10(1 + lux): 0 → 10 %, 5 → 20 %, 20 → 30 %, 100 → 45 %, 300 → 58 %, 1000 → 75 %, 3000 → 90 %, 10000 → 100 % |
| Ramp | 25 %/s up, 20 %/s down, a target every 100 ms while moving |

gnome-shell still adds the slider as a bias, so the slider-change
normalisation is no longer used. A new claim (session, unblank, the sensor
service restarting) starts from its first reading and sends its target at
once. `scripts/test-ambient-android-style.py` compiles the patched
functions with fake I/O and runs a passing shadow, noise, lights off, a
dark room, 2 lux in the dead band, lights on and a restart.

Checked: both patches apply in order to the 51.1 tarball.
`scripts/build-rpms.sh gnome-settings-daemon` built 1:51.1-2.gts9p2 on the
tablet itself (its podman Fedora 45 container), with no warnings in
gsd-power-manager.c. The test passed in the same container: lights off
retargets after 6.25 s and ramps in 1.75 s, lights on after 4.25 s and
1.95 s. Installed, gsd-power restarted (`RefuseManualStop`, so by killing
the process; `Restart=on-failure` brings it back). Owner: "works the same as
the prototype". Not yet checked: the same after a sleep.

