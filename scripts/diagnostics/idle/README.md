# Awake deep idle diagnostics

Run on the tablet as root, with a user session (they blank the screen
through Mutter's `PowerSaveMode`).  Findings: [docs/sleep.md](../../../docs/sleep.md),
"Awake deep idle and fast wake".

- `offsnap.sh`: screen off 15 s, then the clocks and power-domain votes still held.
- `wakeprobe.sh`: screen off, 15 s of task wakeups, timers, workqueues and IRQs
  (`PRE=`/`POST=` commands around it).
- `pmtest.sh LEVEL SECONDS`: screen off, `pm_test` at LEVEL, AOSD/CXSD/APSS
  deltas.  Use `freezer` only: `devices` hung the tablet.
- `gts9p-idle-all [wifi] [bt] [getty] [usb]`: the same freezer test with those
  released, all on the tablet (it cuts the network); log in
  `/var/tmp/idle-all.log`.  Needs `gts9p-ab-step` (../meter).
