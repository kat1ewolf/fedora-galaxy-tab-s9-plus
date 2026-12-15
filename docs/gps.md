# GPS (GNSS) on the SM-X810

Status: **working on Linux, packaged (`gts9p-gnss` 1.0-868); the owner
confirmed GNOME Maps shows the location accurately (2026-12-15).** The modem's GNSS engine gives a position
through QMI LOC once the MINK gateway to QTEE runs (below), and GeoClue
reads it as NMEA.  Cold boot tested: everything starts from the packages,
LOC is up about 12 s after boot and the first fix comes about 25 s later.

## How it fits together

```
GeoClue ── nmea-socket ── gts9p-gnssd ── QMI LOC (QRTR 16) ──┐
                                                            modem DSP (MPSS)
gts9p-minkgw ── QRTR 5013 (MinkSocket) ─────────────────────┘   GNSS engine
     └── libminkadaptor ── /dev/tee0 (qcomtee) ── QTEE (CTunnelInvokeMgr)
rmtfs -s (starts the modem), pd-mapper, tqftpserv
```

- The modem's location task registers LOC only once it reaches QTEE through
  QRTR service 5013, which `gts9p-minkgw` serves.
- `gts9p-gnssd` is one QMI LOC client: it runs a 1 s periodic session while
  a reader is connected to its socket and writes NMEA `GGA` and `RMC` from
  each position report.
- GeoClue's `network-nmea` source reads that socket (`nmea-socket` in
  `/etc/geoclue/conf.d/`).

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
- `gts9p-minkgw`: a small gateway on MinkSocket +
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

### Working: LOC up and fixes (2026-12-15, kernel 865)

- `gts9p-minkgw` started by hand with the modem already up (it retries
  every few seconds, so no reboot is needed):
  `serving QRTR 5013 (v1, instance 1)`, then `open(124) in QTEE: 0` and
  `register: modem object kept as handle 0`, and **LOC (16, v2) appears**
  on the modem at once.
- A plain LOC client is then refused: `QMI_LOC_REG_EVENTS` answers
  `InvalidArgument` and a session ends at once with status 7 ("engine
  locked").  The modem log shows why: `locClnt_SetEventRegMaskLocked: ...
  clientStrId validation failed`.  The modem serves only clients that name
  themselves like Qualcomm's HAL.  One UI's `libloc_api_v02.so`
  (`locClientRegisterEventMask`, read from the vendor partition) sends TLV
  0x10 `clientStrId` "MHAL" (the master client; "HAL" otherwise, at most 4
  characters), 0x11 `clientType` 1 (AFW) and 0x12
  `enablePosRequestNotification` 0.  With those, registration succeeds.
- Then `QMI_LOC_START` (periodic, high accuracy, 1 s) gives position
  reports with status 0: **25 fixes in 60 s**, horizontal
  uncertainty 5.4 m falling to 3.5 m, 13 to 39 satellites used, HDOP 0.6 to
  0.9, technology "satellite".  No assistance data, no network.
- qmicli (libqmi 1.36) is not enough: each run opens a new QRTR client,
  and it cannot send the client-ID TLVs.  `--loc-set-engine-lock=none` was
  tried before the cause was found (the lock read "mt", which only affects
  network-initiated sessions); the modem keeps it in its EFS, which rmtfs
  never writes back, so it is back to the default after a reboot.
- `QMI_LOC_SET_NMEA_TYPES` is "NotSupported" and the modem sends no NMEA
  events: `gts9p-gnssd` writes the sentences itself.
- GeoClue: a test client asking for the exact level got `GPS GGA+RMC`
  locations once SELinux allowed `geoclue_t` to connect to the socket
  (`gts9p_gnss_runtime_t`, in `packaging/selinux`).  GeoClue derives
  accuracy only from HDOP (no `GST`) and maps HDOP 1 or less to 0 m, so
  applications see "0 m" for good fixes.

### Packaged (2026-12-15, 1.0-868)

- `gts9p-gnss`: `gts9p-minkgw` (built from minkipc a99e537 and quic-teec
  736419e, compiled straight in with `packaging/gnss/minkgw/Makefile`; the
  idlc output is committed in `generated/`), `gts9p-gnssd` with its socket,
  `gts9p-modem-firmware.service`, the rmtfs drop-in (pd-mapper, tqftpserv,
  firmware and gateway before the modem starts), its own preset and the
  GeoClue drop-in.  `gts9p-device` requires it.
- `gts9p-firmware-provision --modem` (in `gts9p-device`) installs the 34
  modem files from the tablet's `modem` partition (vfat, read-only) and
  records them in `/var/lib/gts9p-firmware/modem.json`; nothing Samsung's or
  Qualcomm's is in a package.  Same files as the hand copy, byte for byte.
- `gts9p-selinux`: `gts9p_gnss_runtime_t` for the socket, GeoClue may
  connect to it.
- Removed from the test tablet: the DIAG drop-in, the hand-installed
  gateway, daemon and units, the unused `ipa_fws` copies and the local
  SELinux module.  The `diag-router` and logger binaries stay in
  `/usr/local/bin` for diagnostics only.
- Cold boot after installing: `gts9p-modem-firmware` (0 files changed),
  `gts9p-minkgw` serving at 4.9 s, `open(124) in QTEE: 0` at 11.8 s, LOC
  (16) on the modem; NMEA read as the `geoclue` user: first fix after about
  25 s.  GeoClue itself answers clients only once a GNOME session (its
  agent) is running, so the end-to-end GeoClue check needs a login.

### Droidloom (Android apps), 2026-12-15

Droidloom's device broker (`droidloom-devices`, a user service) does not
read GeoClue: it holds `org.dmail.Location1.Start` on the system bus, the
interface of Phonewave's modem daemon dmail, and passes the properties to
Android's GNSS service.  `gts9p-gnssd` serves that interface too:

- `Start`/`Stop` holds per bus client (dropped when the client leaves the
  bus); one LOC session runs while any hold or NMEA reader exists.
- `State` (`unavailable` without LOC, `off`, `searching`, `fixed`; back to
  `searching` 5 s after the last fix), `SatellitesUsed`,
  `SatellitesTracked`, `Position` (latitude, longitude, horizontal
  uncertainty, altitude above the WGS 84 ellipsoid, speed, heading, UTC ms),
  `Accuracies` (vertical, speed, heading) and `Satellites`, with
  `PropertiesChanged`.
- Satellites come from `QMI_LOC_EVENT_GNSS_SV_INFO` (registered with the
  position event): TLV 0x11 is the expanded list, 29 bytes a satellite
  (valid mask, system, ID, health, status, info mask with ephemeris and
  almanac bits, elevation, azimuth, C/N0, GLONASS frequency), TLV 0x12 one
  signal-type mask (u64) a satellite, which gives the band and carrier
  frequency.  IDs are converted to Android's numbering (Galileo 301+,
  BeiDou 201+, NavIC 401+, GLONASS 65+ in the used list, slot or frequency
  channel otherwise); the position report's used list (TLV 0x2c) marks the
  used ones.
- Access: D-Bus policy for the `dmail` group (created by `gts9p-gnss`;
  `ubuntu-gts9u-desktop-user` adds the desktop user), root and the daemon's
  own user `gts9p-gnss`; others get "Access denied" (checked as `nobody`).
- Tested as root on the bus: state off, then searching, then fixed with
  3.5 m, 35 satellites tracked on GPS, GLONASS, Galileo and BeiDou, bands
  and C/N0 filled, off again after `Stop`.

The cameras for Droidloom are the same kind of bridge (braun's
`org.braun.Camera1`, `gts9p-braun` in `gts9p-device`; see
hardware-status.md).

Still open:
- An Android app's location through Droidloom (needs the owner's login with
  the `dmail` group, i.e. after a reboot).
- Power: the modem DSP now runs all the time; a sleep power comparison is
  pending.  The engine only tracks while GeoClue reads the socket or a
  Location1 client holds Start.
- tqftpserv ignores the modem's `unlink` of `mcfg.tmp` (harmless so far).
- GeoClue reports 0 m accuracy for HDOP 1 or less (it ignores `GST`).
- No assistance data (XTRA) yet: cold fixes take about 25 s.
