# GPS (GNSS) on the SM-X810

Status: **in progress**: the modem DSP boots on Linux, its location service does not appear yet.

## Where the GNSS engine is

On the Snapdragon 8 Gen 2 the GNSS receiver is part of the modem
subsystem: the modem DSP (MPSS) runs the location engine, and the host
talks to it over QRTR with Qualcomm's QMI location service (LOC). The
Wi-Fi model has no cellular radio, but One UI still runs the modem DSP for
GNSS:

- One UI's device tree (`device-info/info/live-fdt.dts`) has
  `remoteproc-mss@04080000` (`qcom,kalama-modem-pas`) with `status = "ok"`.
- One UI's properties have `ro.boottime.gnss_service` and
  `ro.boottime.loc_launcher` (Qualcomm's location stack).
- The `modem` partition (FAT, read-only here) holds `image/modem.mdt` with
  its segments, `modem_dtb.mdt` and `modem_pr/`.

## What Linux needs

All from mainline:

| Piece | State |
|---|---|
| `remoteproc_mpss` (`qcom,sm8550-mpss-pas`) | In `sm8550.dtsi`, disabled; enabled in the S9+ DTS. Carveouts are the same as One UI's (`mpss` 0x8a800000 264 MB, `q6_mpss_dtb` 0x9b000000, `mpss_dsm` 0xd4d00000), nothing of ours overlaps them |
| `rmtfs_mem` (0xd4a80000, 2.5 MB, client 1) | In `sm8550.dtsi`; its driver `QCOM_RMTFS_MEM` was `=m` and the port ships no module tree, now built in |
| `rmtfs` (Fedora package) | Serves the modem its storage partitions (modemst1/2, fsg, fsc). Run with `-r -P` (Fedora's default): it reads the partitions into a memory buffer and keeps the modem's writes there; it never opens them for writing (checked in rmtfs's `storage.c`), so the EFS partitions stay untouched |
| `tqftpserv` (Fedora package) | Serves the modem its configuration files over QRTR TFTP from `/lib/firmware/qcom/sm8550/` |
| Firmware | `modem.mdt`/`.bNN`, `modem_dtb.mdt`/`.bNN`, `modem_pr/` copied from the `modem` partition into `/usr/lib/firmware/qcom/sm8550/` |
| A location client | The modem's QMI LOC service; `qmicli` (libqmi) to test, then a daemon feeding GeoClue |

The kernel does not start the modem itself (`qcom,no-auto-boot`); rmtfs
does, once it can serve the modem's storage (below).

## Bring-up so far (2026-12-15, kernel 854)

- The modem boots: `remoteproc0` "modem", `qcom/sm8550/modem.mdt`, up in
  about 1.6 s.  It is started by **rmtfs** (`-s`), which Fedora's package
  starts from udev when `/dev/qcom_rmtfs_mem1` appears, so
  `qcom,no-auto-boot` does not keep it down.  Order matters: the modem asks
  pd-mapper for its domains and tqftpserv for files as it starts; a
  drop-in orders rmtfs after both (on the tablet for now).
- It cannot be restarted while Linux runs: "failed to shutdown: -22", then
  "failed to authenticate dtb image": every attempt needs a reboot.
- `modemr.jsn` (in the modem partition, next to the firmware) declares the
  root domain's services `tms/servreg` and **`gps/gps_service`**; copied to
  `/usr/lib/firmware/qcom/sm8550/` for pd-mapper.
- tqftpserv: the modem asks for `modem_pr/mcfg/configs/mcfg_ddr/rf/
  rf_static_895_00_00.mbn`, `mcfg_hw/mbn_hw.dig` and `mcfg_sw/mbn_sw.dig`.
  None exists in the modem partition or anywhere in One UI's vendor
  partition (extracted from the AP package's super image), and One UI's
  file server maps the same path to the modem partition: One UI gets the
  same "not found".  Its read-write area (`/var/lib/tqftpserv`) gets
  `mcfg.tmp` and `server_check.txt`; One UI's (`persist/rfs/msm/mpss`)
  holds only `server_check.txt`.  Fedora's
  `tqftpserv-populate-readwrite.service` stays off: it mounts `persist`
  without `noload`, which can replay its journal.
- QRTR services on the modem (node 0): 15, 21 (modem EFS), 22 (time), 23,
  24 (thermal), 36 (PDC), 41, 43 (subsystem control), 51 (CoreSight), 55
  (QMI-SLIM), 66 (servreg notification), 74, 232, 5004.  **No LOC (16)
  and no DMS (2)**, also after 9 minutes; `qmicli -d qrtr://0` cannot create
  a LOC or DMS client.

### Compared with One UI (2026-12-15, logcat over adb)

- One UI's GNSS HAL (`android.hardware.gnss-aidl-service-qti`, "GNSS
  Deployment: QGNSS", i.e. the default QTI GNSS in the modem) opens its QMI
  LOC client about 2.6 s after it starts, and the modem answers
  (`QMI_LOC_REGISTER_MASTER_CLIENT_REQ_V02`,
  `QMI_LOC_SET_GNSS_CONSTELL_REPORT_CONFIG_V02`, ...).  A Samsung QMI
  service, `qmi_secgps`, is found as well.  So on One UI the modem's LOC
  service is up within seconds; on Linux it never appears.
- `vendor.rmt_storage` registers the same four partitions as rmtfs
  (modemst1 0x4a, modemst2 0x4b, fsc 0xff, fsg 0x58) and the modem opens
  and reads them about 2 s after boot.
- `tftp_server`: the modem asks for exactly the same files in the same
  order as on Linux (server_check.txt, ota_firewall/ruleset,
  `modem_pr/so/895_0_0.mbn` read 7 times in pieces with tsize/rsize/seek,
  the missing rf_static and `.dig` files, `mcfg.tmp` 5 times).  Fedora's
  tqftpserv implements blksize, timeoutms, tsize, rsize, wsize and seek;
  it ignores only `unlink` (the modem deleting `mcfg.tmp` after reading it).
- Saved: `work/android-gnss-logcat.txt` (not in the repository).
- `qrtr-lookup` cannot run on One UI as is: SELinux denies the QRTR socket
  to the root shell (enforcing).

Still unexplained: why the modem on Linux brings up neither LOC nor DMS
while it serves storage and files the same way.  Candidates: the stale
`mcfg.tmp` kept because `unlink` is ignored; a host-side QMI service One UI
provides that the modem waits for (time, SSCTL, servreg notifications);
or the software-options file read differently.

Next: the same service list on One UI (a static `qrtr-lookup`, built from
linux-msm/qrtr 1.1, works on the tablet; run it as root over adb) and
One UI's location logs (`logcat` LocSvc), to see whether LOC exists there,
on which node, and what One UI sends the modem first.
