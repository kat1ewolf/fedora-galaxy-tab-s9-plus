# TWRP and vbmeta for the S9+

## The files

Both are Odin tars that go in the **AP** slot. They are built in the
workspace's `flash/` folder:

| File | Contents | SHA-256 |
|---|---|---|
| `twrp-gts9p-V2.tar` | `recovery.img` = `TWRP-gts9p-V2.img` (rainbowdashh, built from `android_device_samsung_gts9p`) | `d61d9a89eb47210e955dd86b560f687005111e6b35fb9d2fe09ea8e05ca26711` |
| `vbmeta-disabled-gts9p.tar` | `vbmeta.img`: empty, `flags=2`, made with `avbtool make_vbmeta_image --flags 2 --padding_size 4096` | `159989814a741ee2906c7c2bcd50fa3702a6b4d21e1fdafc5a7f4cbea8e8d5c8` |

The vbmeta is the same kind the Ultra port documents as working: the ABL logs
`AUTHENTICATE fail but allow Vbmeta binary` on an unlocked bootloader.
Patching Samsung's signed vbmeta does **not** work on these ABLs.

To regenerate both:

```sh
avbtool make_vbmeta_image --flags 2 --padding_size 4096 --output vbmeta.img
tar -H ustar -cf vbmeta-disabled-gts9p.tar vbmeta.img
cp TWRP-gts9p-V2.img recovery.img
tar -H ustar -cf twrp-gts9p-V2.tar recovery.img
```

## Consequences, in advance

- **Changing vbmeta makes One UI unable to decrypt `/data`.** It asks for
  recovery, and the only way forward is **Format Data**. Back up everything
  from Android first. The dual-boot split recreates `userdata` anyway.
- Do **not** flash the downloaded One UI 8 firmware (`X810XXS6EZI2`). It is
  used here only as a source of data. One UI 8 removes the OEM-unlocking
  switch.
- After flashing TWRP, boot **straight into recovery**. If One UI boots
  first, it restores the stock recovery.

## Procedure (for M1; do not run until asked)

1. Run `collect-device-info.sh` first (device-info.md) and keep its backup.
2. Download Mode: power off, then hold Volume Up + Volume Down and plug in
   USB. Press Volume Up to continue.
3. Flash `twrp-gts9p-V2.tar` in AP. Then return to Download Mode and flash
   `vbmeta-disabled-gts9p.tar` in AP. Disable auto-reboot in Odin, or use
   `heimdall flash --RECOVERY recovery.img` / `--VBMETA vbmeta.img` on Linux
   or macOS.
4. Leave Download Mode with Volume Down + Power until the screen goes dark,
   then immediately Volume Up + Power to land in TWRP.

## Keeping TWRP with Magisk

One UI's `vendor_flash_recovery` service runs `/vendor/bin/install-recovery.sh`
at every boot, which rebuilds the stock recovery over TWRP from `boot` and
`/vendor/recovery-from-boot.p`. With Magisk on One UI, the module in
`android/magisk-keep-twrp` (built by `scripts/gts9p/build-magisk-keep-twrp.sh`
into `work/build/out/gts9p-keep-twrp.zip`) replaces that script with a no-op.
Install it from Magisk → Modules → Install from storage and reboot. It writes
no partition; removing the module brings the stock behaviour back.

## When One UI has replaced TWRP

If One UI boots before TWRP has run once, it writes its stock recovery back.
That happened after the dual-boot work (porting log, 2026-11-14). Ubuntu,
`linuxroot` and the saved boot sets are not affected. Sideloading and the
`twrp-boot-set.sh` restore are, so put TWRP back before the next update or
dual-boot test:

1. Download Mode (power off, hold Volume Up + Volume Down, plug in USB).
2. Flash `twrp-gts9p-V2.tar` in AP with auto-reboot off, or
   `heimdall flash --RECOVERY TWRP-gts9p-V2.img`.
3. Volume Down + Power until the screen goes dark, then at once Volume Up +
   Power, so TWRP boots before One UI.

Only recovery is replaced, so **vbmeta is not flashed again**. Doing so
would cost Android's `/data` once more.

After a Format Data, One UI's setup wizard runs. Its Wi-Fi step can usually
be skipped ("Skip" or "Set up offline"). If Factory Reset Protection is
armed, setup has to go online once to confirm the previous Google account;
a phone hotspot is enough.
