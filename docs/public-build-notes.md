# Notes for the first public build

What was found on 2026-12-04 while taking the Ubuntu build out of the
firmware step, and what the 1.0.0 public image (2026-12-07) does with it:

- The image ships the model firmware and leaves out the one per-unit part,
  the sensor registry (`make-firmware-tree.py --public`).
- `gts9p-device` ships `gts9p-firmware-provision`; at first boot
  `gts9p-sensor-registry-provision.service` runs it with
  `--sensor-registry`, which reads the tablet's own registry from `persist`
  (read-only) into the sensor tree, then never runs again.
- The packages are the signed ones of the dnf repository, and the image
  imports the repository key ([building.md](building.md#a-public-release)).

## Decision so far

The owner: a public image may include everything the Ultra port's public
releases included, so that it works straight away. The Ultra's releases have
shipped the shared Samsung and Qualcomm firmware for a long time without
trouble.

What a public image must **not** include is one unit's own data: it is
wrong for every other tablet, and personal.

| Kind | Examples | Public image |
|---|---|---|
| Per-unit data | The sensor registry from `persist` (factory calibration of the accelerometer, gyroscope, magnetometer and light sensor), EFS, MAC addresses, the fingerprint calibration | Never |
| Model firmware, shared by every SM-X810 | ADSP/CDSP, GPU zap shader and microcode, Bluetooth, Wi-Fi calibration (`bdwlang.elf`), speaker tuning, keyboard cover, DSP libraries | Allowed, as the Ultra did |
| Redistributable | linux-firmware's Wi-Fi target firmware, the AudioReach topology (BSD-3-Clause) | Yes |

The image built today by [building.md](building.md) puts this unit's sensor
registry into `/usr/share/qcom/.../sensors/registry`. A public image needs
that one part replaced (next section).

## Where everything is on the tablet

Every SM-X810 already holds all of it, readable from Linux without writing
anything (verified on the owner's tablet, Fedora, 2026-12-04):

| Partition | Filesystem | What | Installed as |
|---|---|---|---|
| `apnhlos` | vfat | `image/adsp*`, `image/cdsp*` (76 files); also the fingerprint TAs `dualfp`, `hwvault`, `skeymast` | `/usr/lib/firmware/qcom/sm8550/` |
| `super` → `vendor` | EROFS | `firmware/a740_zap.*`, `a740_sqe.fw`, `gmu_gen70200.bin` | `/usr/lib/firmware/qcom/` |
| | | `firmware/cs35l45-dsp1-spk-prot*` | `/usr/lib/firmware/` |
| | | `firmware/hpbtfw21.tlv`, `hpnv21*` | `/usr/lib/firmware/qca/` |
| | | `firmware/keyboard_stm/stm32_gts9family.bin` | `/usr/lib/firmware/keyboard_stm/` |
| | | `firmware/qca6490/bdwlang.elf` (and `amss20.bin`, `m3.bin`, `regdb.bin`) | ath11k `board.bin`, generated `board-2.bin`, `gts9p-wlan-samsung/` |
| | | `etc/sensors/config/*`, `etc/sensors/sns_reg_config` | sensor tree `config/`, `sns_reg.conf` |
| `persist` | ext4 | `sensors/registry/registry/*`, `sensors/registry/sns_reg_version` | sensor tree `registry/`, `sns_reg_version` |
| `dsp` | ext4 | `cdsp/*`, `adsp/libsns_*_skel.so`, `adsp/sns_tppe.so` | sensor tree `cdsp/`, `dsp/adsp/` (byte-identical to the Ultra release's copies) |

Not on the tablet, from public sources: the ath11k target firmware
(linux-firmware, `fetch-wcn6855-firmware.sh`), the reference `board-2.bin`
for the 5 GHz front-end field, the topology (linux-firmware's SM8550-HDK one
with one byte changed, `stage-audioreach-topology.sh` in the postmarketOS
port) and the five `socinfo` values.

## A provisioner for the per-unit part

`gts9p-firmware-provision` (in gts9p-device; the full mode is still a draft) reads all of
the table above on the tablet and installs it. Read-only throughout: vfat
`ro`, ext4 `ro,noload`, `vendor` through a read-only loop device over its
extent of `super` (the LP-metadata parser and mounts come from
`ubuntu-gts9u-fingerprint-provision`, which already provisions the
fingerprint stack this way). Run with `--root` into a scratch folder on the
owner's tablet, every file outside the sensor tree matched what is installed.

For a public image, the least it needs is the sensor registry from
`persist` at first boot; the rest can ship in the image. Running it as a
first-boot service before `sysinit.target` would work: the first boot is
already the SELinux relabel boot, which restarts once.

## Sensor tree: what was learnt

- The image used to run the **X910's** sensor registry with only the S9+
  light sensor's entries added (`s9p-light-registry.py`), so the S9+ ran with
  the X910's motion-sensor calibration and placement. Since 2026-12-04 it
  uses One UI's own registry for the unit. The owner confirmed rotation and
  automatic brightness.
- With the S9+'s registry, the X910 mount matrix
  (`61-gts9u-sensor-mount-matrix.rules`) is right. The 180° override
  `62-gts9p-sensor-mount-matrix.rules` was only for the X910 registry: it
  turned the screen upside down, so gts9p-device no longer installs it (the
  Ubuntu build still uses it).
- **The registry index timestamps must be 0.** `sns_reg_config` records each
  config file's mtime; One UI's says 1640995200 (2022-01-01).
  `ubuntu-gts9u-sensor-registry` sets every file of the tree to mtime 0 at
  boot. On a mismatch the DSP rebuilds the whole registry, which cannot
  complete under hexagonrpcd: no sensors at all. The index's config entries
  are therefore rewritten to `"data":"0"`.
- `sensors/registry/sensors_registry` (empty) is the completion marker; One
  UI's registry does not have it, so it is added.

## Bluetooth firmware in the kernel package

`build-boot-set.sh` puts `hpbtfw21.tlv` and `hpnv21*` into the
`vendor_boot` ramdisk because `hci_qca` is built in and probes before the
root filesystem is mounted. So **the gts9p-kernel RPM carries Samsung
firmware**. That is model firmware, not per-unit, so under the decision
above it may be published. The alternative, if wanted: build `hci_qca` as a
module and drop the ramdisk (a kernel change, tested before it ships).

## Other files the old tree had

Left out of the new tree because the S9+ does not use them: the X910's
WCN7850 Wi-Fi (`ath12k/`) and Bluetooth (`qca/hmt*`) firmware, the X910's
topology under its own name, and the X910's fingerprint TAs and calibration
(`gts9u/fingerprint/`), which were only a fallback for the fingerprint
provisioner. That provisioner reads the S9+'s own from `apnhlos` and
`sec_efs`.

The exception, since 2026-12-22: the optical sensor's BDS blob
`egoptbds.dat`. Some units have none in `sec_efs` (One UI keeps it only in
encrypted `/data`), and it is model data rather than a calibration (an
X910's copy works on an X810), so `gts9p-fingerprint` ships an SM-X810's copy
(`packaging/fingerprint-data/`) at `/usr/lib/firmware/gts9u/fingerprint/`,
the provisioner's fallback after EFS. It turned out (2026-12-24) to be the
fingerprint TA's own empty blob, identical on every unit.

## Still from Ubuntu

`gts9p-adbd` repackages an adbd built in an Ubuntu chroot
(`build-gts9u-adbd.sh`). Fedora has no authorizing adbd package. It needs a
Fedora build before the Ubuntu pipeline is removed.
