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

### Tried on Linux after the comparison (kernels 858-861)

- Deleting `mcfg.tmp` before the modem starts: no change.
- **IPA** (the modem's IP accelerator; One UI enables it, `qcom,ipa-hw-ver
  0x18`, and the modem's data side waits for the host's IPA handshake).
  Enabled in the DTS with `QCOM_IPA=y`; `ipa_fws` (in the modem partition)
  copied next to the modem firmware.  The built-in driver probes at 0.2 s,
  before the root filesystem: a diagnostic rmtfs drop-in on the tablet binds
  it again just before the modem starts.
  - `qcom,gsi-loader = "self"` (as the SM8550 HDK/QRD): TrustZone refuses
    the image, `qcom_scm_pas_init_image(15)` returns -22, with the
    `ipa_fw_mem` carveout and with `ipa_gsi_mem` (the region One UI's node
    names).  The image is a valid split MDT (hash segment found,
    relocatable, fits both carveouts) and IPA is powered at the time.
  - `"skip"`: "GSI has not been enabled": the boot chain does not load it.
  - `"modem"`: IPA sees the modem start and run, but the modem never raises
    `ipa-setup-ready`: it does not load it either.
  So Linux must load `ipa_fws` itself, and One UI's way of doing it
  (`/vendor/etc/init/ipa_fws.rc` writes `1` to `/dev/ipa` at early-boot;
  its node has `pas-ids = <0x0f>`, `firmware-names = "ipa_fws"`) differs in
  a way TrustZone checks.
- memshare: One UI runs `msm_memshare`, which has a 5 MB on-request client
  (id 1, the downstream GPS client).  Announcing service 52 on Linux drew
  no request from the modem at boot; it may only ask once a fix starts.
- The QRTR tracepoints only show the host's own name-service traffic: the
  modem resolves its lookups on its side.

### One UI's QRTR services (2026-12-15, `qrtr-lookup` as root, SELinux
permissive for the lookup only, with the owner's go-ahead)

- **Modem (node 0): the same services as on Linux, plus LOC** (16, v2,
  port 68, registered right after service 74).  No DMS and no IPA service on
  One UI either: the Wi-Fi model's modem runs only GNSS, so the missing DMS
  is normal and IPA is not what holds LOC back (the IPA kernels above are a
  dead end; the DTS goes back to IPA disabled).
- **Host side (node 1), on One UI and not on Linux:** 52 "Dynamic Heap
  Memory Sharing" (memshare, instance 1), 53 (instance 16), 1053, 1059,
  1070, 4097 (DIAG control), 5004, 5009, 5013.  Linux offers only 14
  (rmtfs), 64 (servloc) and 4096 (TFTP).
- memshare matches One UI's DT client 1 (5 MB, on request, the downstream
  GPS client): the first candidate for what the modem's location domain
  waits for.  No memshare lines in One UI's logs; its kernel log on a booted
  tablet starts at 38 s.
- Saved: `work/android-qrtr.txt`, `work/android-dmesg-boot.txt`.

Next: announce memshare (52) before the modem boots and log what it asks
for; then the other host services by elimination.

### memshare and the file server, ruled out (2026-12-15)

- memshare (52, v1 instance 1) announced on Linux *before* the modem boots
  (a listener started from rmtfs's `ExecStartPre`): the modem never sends
  it anything.  Not what LOC waits for at boot.
- The modem's file-server session on One UI, request by request, is the
  same as on Linux, at the same time (its configuration requests end about
  10 s after the modem starts on both).  The one difference: One UI's server
  honours `unlink` on `mcfg.tmp` (written, read back, deleted), Fedora's
  tqftpserv ignores it, so on later boots the first read finds the stale
  file.  Deleting it before boot changed nothing; tqftpserv should still
  learn `unlink` before this ships.
- Modem services, One UI against Linux, instance by instance: identical
  except **LOC (16)** and the modem's **DIAG** services (4097 instances 1
  and 3), which the modem registers once the host offers DIAG control
  (4097 instance 0 on node 1; One UI has it, Linux has no DIAG router).
  Next candidate: linux-msm's `diag-router` (not packaged in Fedora; built
  from source) running before the modem starts.

### Found: the location task waits for the MINK gateway to QTEE (2026-12-15)

- **DIAG:** linux-msm `diag-router` (built from source, 23c12c1, with one
  fix: "set all message masks" broadcast a NULL range and crashed it) run
  before the modem: the modem then registers its DIAG services like on One
  UI, so its service list matches One UI's except LOC.  Not the gate, but
  it gives the modem's debug messages: a small raw logger on diag-router's
  socket turns all message masks on before the modem boots.  Compressed
  (QShrink 4) messages decode with `image/kailua/qdsp6m.qdb` from the
  modem partition (zlib after a 64-byte header; `hash:mask:ssid:line:file:
  text` lines).
- **The GNSS engine runs** (navigation solution, almanac loading from EFS,
  GNSS time at 17.8 s), but the LOC middleware (`loc_task.c`, SSID 86)
  keeps logging `qteecom_get_srv_addr failed, check if ssgtzd is running`
  and `QTEECOM_CONNECT Timer Expired. Reconnect Qteecom`: it connects to
  QRTR service **5013** (v1, instance 1) before it registers LOC.  One UI
  serves 5013 with Qualcomm's `ssgtzd` (QWES): a MINK IPC gateway that
  hands the modem a `CTunnelInvokeMgr` object (UID 124) from QTEE.  The
  task uses it for PCS (`GnssEnabledByPcs`, secure mode) and IPFM feature
  licensing (eDGNSS, QPPE).
- The modem's first request on 5013 is a MinkSocket invoke: `open(124)` on
  handle 0 (`IMinkModemOpener`).
- Open-source pieces for the same job: Qualcomm's `minkipc` (BSD-3-Clear)
  has the MinkSocket QRTR transport, `libminkadaptor` (QTEE through the
  kernel's `qcomtee` driver) and a `MinkModemOpener` (5013/1/1), and
  `quic-teec` the QTEE user library; headers are generated with
  `mink-idl-compiler` (built from source, not the release binary).
- **Mainline QTEE works on this SoC:** with `CONFIG_QCOMTEE=y` the kernel
  logs `qcomtee: QTEE version 5.2.0` and `/dev/tee0` appears.
- `gts9p-minkgw` (work in progress): a small gateway on MinkSocket +
  libminkadaptor that publishes 5013/1/1 and answers `open(124)` from
  QTEE's client environment.  The public MinkSocket needs a few things
  filled in to build: generated IDL headers, an `IPrimordial` IDL
  reconstructed from its use, `GENERIC_HANDLE` 0 and `PRIMORDIAL_HANDLE`
  1023 (the table is 1024 long, primordial is the last entry), the
  `REMOTE_SHAREMM` sources, and `SMCINVOKE_QRTR` beside
  `VNDR_SMCINVOKE_QRTR` (`SockAgnostic.c` uses both).

Ruled out on the way: memshare (announced before boot, never contacted)
and the file server (same requests as on One UI at the same time; only
`unlink` of `mcfg.tmp` differs).

Earlier plan: One UI's kernel log from boot (`dmesg` as root soon after boot, IPA,
GSI and PIL lines), to see how and when One UI loads `ipa_fws`.  Then the
same service list on One UI (a static `qrtr-lookup`, built from
linux-msm/qrtr 1.1, works on the tablet; run it as root over adb) and
One UI's location logs (`logcat` LocSvc), to see whether LOC exists there,
on which node, and what One UI sends the modem first.
