# Sleep status (SM-X810)

The state of suspend on the Galaxy Tab S9+ Wi-Fi. This page is a summary;
the measurements behind it are in [porting-log.md](porting-log.md).

Last updated 2026-12-05, Fedora 45, kernel build 37.

**Status: resumed on Fedora (2026-12-05).** Light sleep is reliable and in daily use. The remaining
drain is still above Android's, but the battery gauge cannot measure it well
enough to chase the last parts; work stops here until it is picked up again.

## At a glance

| Area | State |
|---|---|
| Light sleep (s2idle) | ✅ Used for every sleep. Enters and resumes from the power button, the idle timeout and the power menu |
| Deep sleep (`deep`) | ❌ Off. It hung on the 4th deep sleep of the 2026-11-25 stress test. A Developer setting allows it for debugging |
| SoC low-power states | ✅ APSS, DDR self-refresh, AOSS sleep and CX collapse for the whole sleep |
| Battery drain in sleep | 🟡 ~0.6–1.4 %/h (~55–135 mA) depending on the run; was ~1.7 %/h (~165 mA) before S Pen charging and touch were turned off in sleep. Android drains under 0.09 %/h (2026-12-06), at least ten times less |
| Waking | ✅ Power button and RTC alarms. Bluetooth and Wi-Fi come back after resume. Optional: Wi-Fi kept connected in sleep, woken by a magic packet (below) |
| Random resets in sleep | ✅ Light sleep: 60 of 60 in the stress test, no reset since the UART fix. ❌ Deep sleep hung on the 4th try |
| Measuring sleep drain | ❌ The battery gauge cannot measure it; only whole nights give a usable number |

## Sleep mode

The S9+ always uses light sleep. It reaches CX collapse there, so deep sleep
would save no battery, and deep sleep hung on the 4th try of the stress test
below.

`ubuntu-gts9u-sleep-mode` makes the choice at boot. On `samsung,gts9pwifi` it
selects s2idle and ignores the X910's failed-resume evidence (the suspend
marker and `force-light-sleep`). It selects deep sleep only when
`/var/lib/ubuntu-gts9u/allow-deep-sleep` exists.

For debugging, Galaxy Companion → Developer → Sleep → **Deep sleep** creates
or removes that file and switches `/sys/power/mem_sleep` at once. The same by
hand:

```sh
sudo touch /var/lib/ubuntu-gts9u/allow-deep-sleep   # deep sleep
sudo rm /var/lib/ubuntu-gts9u/allow-deep-sleep      # light sleep (default)
```

## What makes the SoC sleep

The kernel's boot-time defaults keep the SoC out of its low-power states.
`gts9p-sleep-power.timer` runs `gts9p-sleep-power` 60 s after boot, after the
panel recovery cycle, and turns on these fixes. Each one was tested live
before it became a default:

| # | Fix | What it releases |
|---|---|---|
| 1 | Forced `sync_state()` on rpmhpd and three NoCs | Rails and DDR bandwidth at boot maximum, so no DDR self-refresh |
| 2 | `hi847.sleep_power_off` | The rear camera module and its MCLK, which hold MMCX/MXC |
| 3 | `ufs_qcom.balance_lane_clocks` | A leaked UFS lane-clock reference that kept the UFS clocks and XO on |
| 4 | `pinctrl_sm8550_lpass_lpi.release_votes_in_sleep`, `snd_soc_lpass_va_macro.release_votes_in_sleep` | ADSP votes `LPASS_HW_MACRO`/`LPASS_HW_DCODEC` |
| 5 | `qcom_geni_serial.release_in_sleep` | Open UARTs (console getty, Bluetooth) that kept their SE clock and the XO vote |

With all five on, the overnight sleep of 2026-11-24/25 spent 36 860 s of
about 36 900 s in CX collapse. Without 4 and 5, CXSD stayed at 0.

Not needed for CX collapse (tested): PCIe D3cold, the CDSP and the modem.
One UI runs both of those; Ubuntu runs only SPSS and the ADSP.

To disable every fix at once:
`sudo systemctl disable --now gts9p-sleep-power.timer`

## Battery drain

| When | Drain | Notes |
|---|---|---|
| Before 2026-11-23 | 2.7–3.4 %/h | No DDR self-refresh, no CX collapse |
| Night of 2026-11-23 | ~1.5 %/h | sync_state fixed; DDR self-refresh, still no CX collapse |
| Night of 2026-11-24 | ~1.7 %/h (30 % → 13 % over 10 h 15 min) | CX collapse the whole night |
| 2026-11-25 evening, 6 h | ~0.9 %/h (82–89 mA) | `8be297b`: S Pen charging and touch off in sleep |
| Night of 2026-11-29 | ~1.4 %/h (~135 mA) | Same settings; fresh boot, 40 % → 29 % |
| 2026-11-30, 9 h over two boots | ~0.6 %/h (~60 mA) | Same settings; 53 % → 47 % |
| **Fedora**, 2026-12-04/05, 18 h 39 min | **0.92 %/h (~90 mA)** | Kernel 37, one uninterrupted sleep: raw SOC 18738 → 14325 (73 % → 56 %). CXSD, AOSD and DDR self-refresh 67 153 s of 67 156 s; ADSP asleep throughout (mostly island); no wakeup until the power button |
| **Fedora**, 2026-12-06/07, 10 h 31 min | 1.06 %/h (~107 mA) | USB controller detached for the sleep (dwc3-qcom unbound, its PHYs' l1e/l3e votes gone): raw SOC 10075 → 7213 (39 % → 28 %). CX collapse the whole sleep, no wakeup until the power button. No better than the baseline: the USB side is ruled out |
| **Android (One UI)**, night of 2026-12-05/06, 11 h 55 min | **under 0.09 %/h (under ~9 mA)** | Stock firmware, Wi-Fi and Bluetooth as normally used, screen off: 79 % at 22:46 and at 10:41, 78 % moments after waking. The Android charge counter is only the percentage times ~10 103 mAh (7 981 190 µAh = 79 %), so it gives no finer reading |

CX collapse did not improve the overnight figure, so the remaining drain is
outside the SoC. One UI on the same tablet drains at least ten times less:
under ~9 mA against Fedora's ~90 mA, so some 80 mA stays on in Fedora's sleep.

The 2026-11-25 figure comes from four 90-minute sleeps, each measured from the
gauge's raw SOC (1/256 %) at the start and end. Every one spent 5400 s of
5407 s in CX collapse.

### Known parts of the remaining drain

Measured with the tablet awake and the screen on, by switching each part off
and on in three rounds (battery `current_now`, mean of 40 samples):

| Part | Cost | Fix |
|---|---|---|
| S Pen dock charging | ~30 mA | `samsung_wacom_w90xx.sleep_charge_off` (default off) |
| Bluetooth | ~10 mA | none needed; close to the noise |
| Touchscreen | ~5 mA | `stm_fts1ba90a.sleep_power_off` (default off) |
| Wacom digitiser (except charging) | not measurable | — |

The driver starts charging a docked S Pen and holds charging on forever,
because only Android hears the pen's battery level over BLE.
`sleep_charge_off` pauses charging during system sleep and restarts it on
resume.

`stm_fts1ba90a.sleep_power_off` powers the touch controller off during sleep.
Its saving is small, but it also stops the `error turning SE resources` bursts:
the touch IRQ firing into its suspended I2C controller.

Both switches were tested live on the flashed kernel, and `gts9p-sleep-power`
turns them on since `8be297b`. Together they halved the sleep drain.

### Fedora baseline (2026-12-05)

Measured with a temporary `system-sleep` hook logging, before and after each
sleep, the gauge's raw SOC, the qcom_stats counters and the wake IRQ (the
hook and `gts9p_fgsleep` are diagnostics, not shipped; qcom_stats is in the
kernel package since build 37). The SoC side is complete: every subsystem
slept for the whole 18.7 h and nothing woke the tablet, so the sensor DSP is
ruled out too. The ~90 mA left is the same "unexplained" drain as on Ubuntu,
outside the SoC. One UI's figure on the same tablet is the next measurement.

### Unexplained

Most of the ~90 mA left is not accounted for. Parts still powered at
`machine_suspend`:

- `speaker_vdd`: the four cs35l45 amplifiers, which are only runtime-hibernated
- l13b: the Wacom supply and the panel VCI
- l10b: VA micbias
- the WCN6855 power rails while Bluetooth is on
- l1b and l16b: always on, with no consumer

None of these can be measured awake, so each needs a long A/B.

**Ruled out: the speaker amps.** Unbinding all four (which holds them in
reset) changed the awake current by +16, −1 and −2 mA in three rounds: noise.

**Ruled out: the USB controller and its PHYs.** Overnight 2026-12-06/07 a
temporary hook unbound `dwc3-qcom` (a600000.usb) before each sleep without a
cable and bound it again on resume: 1.06 %/h against the 0.92 %/h baseline,
so the USB side is not the missing ~80 mA. What is left (l1b and l16b, which
the device tree keeps always on with no consumer, and l13b, the panel VCI and
Wacom supply) needs a kernel change to test.

**Rails in sleep (kernel 794, `qcom_rpmh_regulator.sleep_off`).** The kernel
can now vote chosen rails off in the RPMh sleep set only (opt-in, empty by
default). Short sleeps on 2026-12-07: **l1b must stay on**: with it off the
LPASS PRM times out on resume and `va_macro` fails to resume until a reboot.
l16b and l13b, alone and together, resume cleanly (l13b off means the S Pen
cannot wake the tablet). A daytime A/B of four 90-minute sleeps (A B B A,
`rail-ab-series.sh`) gave nothing usable: the gauge's raw SOC stood still
through two whole sleeps (−0) and caught up afterwards (−1200 in the next 32
minutes awake). Only whole nights measure the drain.

**Ruled out: Wi-Fi and Bluetooth.** Overnight 2026-11-29/30, three pairs of
75-minute sleeps, as shipped against both radios soft-blocked: 168/133,
122/122 and 129/149 mA. No difference.

**Ruled out: SMPS forced PWM.** Device tree puts every SMPS in HPM, and the
vote lasts through sleep, so four bucks (e4, g2, g4, g6) switch in PWM at no
load. Voting AUTO in the sleep set saved nothing in two rounds of 90 minutes:

| Round | As shipped | SMPS AUTO in sleep |
|---|---|---|
| 1 | 82 mA | 86 mA |
| 2 | 89 mA | 101 mA |

The kernel keeps the switch (`qcom_rpmh_regulator.sleep_auto`, default off).

### Compared with Android (2026-12-07/08)

Rooted One UI (Magisk) and Fedora, both with the screen off and the system
held awake, so the same state can be read from both. Captures are in
`work/sleep-android` and `work/sleep-fedora` (regulator summary, clocks,
GPIOs, pin state, PMIC register dumps over regmap debugfs).

- **Android also uses s2idle** (`mem_sleep: [s2idle] deep`). The sleep
  mode is not the difference.
- **Android reaches AOSD and CX collapse from CPU idle, without suspending.**
  One boot had 0 system suspends in 27 minutes (framework wakelocks held),
  yet AOSD accumulated ~380 s and CXSD ~410 s, most of a 5-minute screen-off
  stretch. Fedora awake reaches neither (both counters 0 since boot); it gets
  there only in system suspend. This is also why Android wakes instantly:
  often there is no suspend to resume from.
- **Current, screen off, held awake:** Android ~45 mA (Wi-Fi on); Fedora
  ~320 mA. Most of Fedora's is the SoC not idling deep while awake. It says
  nothing about the suspended drain, but it is worth its own work.
- **Rails:** per LDO (PMIC b and c registers, EN_CTL 0x46 and MODE 0x45),
  the LDOs Android keeps on are in HPM (7) exactly like Fedora's; the LPM
  and retention values (4/5) belong only to LDOs Android has switched off.
  (A first reading took those for idle LDOs in LPM; wrong.) Fedora
  additionally has l4b, l5b (eUSB repeater), l10b and l1c on, and with the
  screen off l1e/l3e.
- **PMIC GPIOs:** the same outputs on both. Fedora enables a few unused
  GPIOs as pulled-down inputs (microamps).
- **SoC pins:** awake, Fedora holds the camera modules powered: GPIO15 (rear
  main module rail) and GPIO16/116 (HI847 enable, reset released); Android
  holds them low. GPIO15 stays on because the DW9808 focus motor's runtime
  PM usage count is stuck at 1 (no process has it open; probe does not
  reset it). In system sleep the motor still powers off
  (`pm_runtime_force_suspend`) and the HI847 too (`hi847.sleep_power_off`),
  so this costs awake battery, not sleep. To fix.
- The TDM0 clock and frame pins (speaker amps) are driven high on Fedora.

None of this adds up to 80 mA, which points at chips on I2C (Wacom,
amplifiers, haptics, charger) or rails left on in sleep.

**Night of 2026-12-08: everything safe off at once.** `sleep_off` =
l16b, l13b, l10b, l5b (Wacom and panel VCI, VA micbias, eUSB repeater). Short
sleeps resume cleanly, except that with l13b off the S Pen dock reports
undock/dock for about a minute after resume (seen before). A big drop means
the cause is among these, to be narrowed down night by night; no change
rules all four out.

Result: no drain figure. The tablet slept only 9, 5 and 6 minutes; each
time the PMIC RTC alarm (IRQ 21) woke it, and it stayed awake for hours at
1–1.4 A until the battery ran out at about 05:00. The cause was Droidloom,
started at login, letting Android alarms wake a "tablet" host, with no
display power hint under GNOME to send it back to sleep, and GNOME's
battery auto-suspend off. Useful all the same: with the four rails off the
tablet went through three sleeps and resumes without trouble, and one of
them spent 525 s of 528 s in CXSD. Galaxy Companion now keeps Android from
starting at login and from waking the tablet except for alarm clocks (both
choices, both off by default); the test is repeated the next night.

**Repeat, 2026-12-08 15:02–22:50 (7 h 48 min), same four rails off:** raw
SOC 9613 → 7525, about 1.05 %/h (~105 mA), no better than the baseline. Not
a clean test: **CXSD, AOSD and DDR stayed at 0** for that whole boot, with
every `gts9p-sleep-power` fix applied; the ADSP slept only ~4 790 s of the
~28 000 s. Straight after, two 60 s timed sleeps (rails off, then none)
each spent 60 s in CXSD with the ADSP asleep, so the rails were not the
cause: something in that session kept the ADSP awake and later let go (a
PipeWire capture stream with no client was seen briefly; unconfirmed). It
does confirm the earlier finding from the other side: with no CX collapse
at all the drain is the same, so the missing ~80 mA is outside the SoC.

The sleep log hook should flag a sleep without CXSD, and a USB-C power
meter between charger and tablet (battery held at the charge limit) would
measure each candidate in minutes, in sleep, instead of one per night.

**Two 9 h sleeps on one boot, 2026-12-08/09** (`gts9p-sleep-ab`, a
diagnostic: a 60 s CXSD check first, `systemctl suspend` with the RTC set,
the drain read 10 minutes after waking so the gauge has caught up):

| Sleep | Rails off in sleep | Drain | CXSD | ADSP asleep |
|---|---|---|---|---|
| 1 | l16b, l13b, l10b, l5b | ~85 mA | 32 400 / 32 405 s | throughout |
| 2 | none (baseline) | ~82 mA | 32 399 / 32 404 s | throughout |

**Ruled out:** l16b, l10b (VA micbias), l5b (eUSB repeater), and l13b with
everything on it, the Wacom digitiser and the panel VCI. Both sleeps were
clean, so this one is trustworthy. Left: the chips on `vph_pwr` and the
I2C buses that no rail switch reaches (the four cs35l45 amplifiers on
`speaker_vdd`, the haptics driver, the SM5714/SM5440 chargers and the
gauge).

**`qcom_rpmh_regulator.sleep_lpm` (kernel 815, default off) resets the
tablet.** It votes LPM in the sleep set for every LDO in HPM. The first 60 s
test sleep with it on ended in a hard reset (journal stops at `PM: suspend
entry`): some rail needs more than LPM's current in sleep. Since Android
keeps its enabled LDOs in HPM too, it is not a difference worth chasing;
the switch stays, off.

**Speaker amplifiers in reset (night of 2026-12-09/10).** The four
cs35l45 are unbound for one 10 h sleep (unbinding holds them in reset).
They cannot be bound again while the system runs: a live unbind and bind
fails with `-EINVAL` applying their pin setting, and after a sleep 6-0030
timed out waiting for its OTP boot; so the test ends in a reboot, and a
sleep hook that unbinds and rebinds around each sleep is not possible.

Result: **no saving; the amplifiers are ruled out.** The gauge diagnostic
module did not load (SELinux denies `module_load` from a systemd-run
service for a file in /var/tmp; load it by hand first), so only the
percentage is left: 52 % → 42 % over 10 h, ~1.0 %/h or ~100 mA (±~20 mA),
against ~82 mA the night before. With tens of mA saved it would have read
about 6 %. CXSD covered 35 834 of 36 006 s, but was entered 64 249 times
(every ~0.5 s) instead of a few times per sleep, probably the unbound
amplifiers' interrupt line; not chased.

**I2C chips against Android (2026-12-10)**, both unplugged with the screen
off and held awake (Android ~68 mA, Fedora ~237 mA: the awake difference is
the SoC not idling deep). Android's registers come from Samsung's own dumps
(the charger's periodic regmap log, the MUIC and port-controller logs,
debugfs `charger-sm5440` and `sm5714-fuelgauge-regs`); Fedora's from
`i2cget`. Result: **nothing that draws current differs.**

| Chip | Result |
|---|---|
| SM5440 direct charger | all 256 registers identical |
| SM5714 charger | same mode (CNTL1/CNTL2), boost not running; differences only in interrupt masks, the input limit and the unused OTG limit |
| SM5714 port controller (8-0033) | CC/PD controls identical (same toggling); CORR_CNTL4 0x03 on Android, 0x00 on Fedora (written by our driver) |
| MAX77816 "display_boost" (I2C hub 2, 0x18) | CONFIG 0x02 = 0x8e, 0x03 = 0x70: what Samsung's panel driver writes; the bootloader leaves it so |
| PS5169 redriver | the driver's safe (powered-down) state, as Samsung's |

I2C hub 2 is now enabled in the device tree (no driver) so the MAX77816 can
be read. Not compared: the two A96T396 grip sensors (no driver here, and no
generic I2C access on Android), the haptics GPIO, the Wacom and touch (both
already off or ruled out in sleep).

**Next:** one "maximum cut" night to learn whether the drain is reachable
from Linux at all, and halve from there; or the USB-C meter.

### The gauge is the limit

The 2026-11-30 series slept three times for 3 h each, two sleeps on one boot
and one after a reboot (`scripts/diagnostics/gauge-sleep/sleep-drain-series.sh`):

| Sleep | Raw SOC change | Reads as | CXSD |
|---|---|---|---|
| 1 (fresh boot) | 0 | 0 mA | 10 158 / 10 807 s |
| 2 (same boot) | −425 | ~54 mA | 10 147 / 10 806 s |
| 3 (after reboot) | −838 | ~106 mA | 10 211 / 10 806 s |

The gauge's SOC did not move for all of sleep 1, then dropped by 150 units in
the 4 minutes awake around the reboot. It lags and catches up when the tablet
wakes, so a single sleep's number is not trustworthy, and neither is a
boot-to-boot comparison. Over the whole 9 h 9 min, 53 % → 47 %: ~0.6 %/h.

These sleeps also left CXSD for ~650 s of each 3 h, where earlier ones lost
about 7 s; not chased yet.

A trustworthy number needs either a long, plain charge-to-charge measurement
over several days, or an external meter on the battery.

## Reliability: resets in sleep

**Symptom:** sometimes the tablet is off when woken after a sleep. The journal
of that boot stops at `PM: suspend entry (...)` with nothing after it. The
bootloader records `PM: Reset Type: Hard Reset`: a reset below Linux, not a
panic or a reboot.

**Seen:**

- deep sleep: twice on 2026-11-15
- light sleep: 2026-11-16 and 2026-11-19
- the withdrawn build 1dfc63c: four boots, three in the panel recovery cycle
  and one in a real suspend
- the boot-time `pm_test=platform` panel recovery cycle: once more on
  2026-11-24 at 17:58

**Since the UART fix** (2026-11-24 evening): no reset in about 25 sleeps. That
includes a 10-hour night, many 15-minute sleeps and every boot's panel cycle.

**No crash data survives a reset.** The bootloader rewrites Samsung's log ring
on every boot, a `ramoops` region in `sec-pmsg` is cleared too, and the reset
info region reads empty.

**The X910's fix does not carry over.** The X910 had a deep-sleep UFS PHY
resume failure: the kernel stayed up and logged calibration timeouts. Its
validated fix (QMP stop-and-reset through `phy_reset()` from the system-PM
suspend path) is not in this repo. The related PCS-reset experiment only
applies to `samsung,gts9uwifi`. The S9+ symptom also differs: no log, an
immediate hard reset.

### Stress test (2026-11-25)

The test runs 100 interleaved cycles:

- 40 light sleeps of 30 s
- 40 deep sleeps of 30 s
- 20 `pm_test=platform` cycles

Before each cycle a synced marker is written to `/var/lib/gts9p-stress.log`,
so a reset shows the cycle and mode that died. The script is not in the repo.

**Run 1 (interleaved):** stopped at cycle 7. Cycles 1–6 passed: three light
sleeps, two deep sleeps and one platform cycle, each with no errors. Cycle 7,
a deep sleep, never resumed. The tablet did not reboot by itself; it looked
off until the owner forced a restart. That is the owner's symptom, on the 4th
deep sleep of the run.

The journal of that boot ends at 13:38:15, but the synced marker file shows
cycles until 13:41:33. journald had not flushed the last three minutes. So a
journal that "stops at suspend entry" does not show where a reset happened;
it may have happened several sleeps later. Run 2 runs `journalctl --sync`
before each cycle.

**Run 2 (light sleep only):** 48 light sleeps of 30 s and 12 platform cycles.
**All 60 passed**, 14:00–14:38, with no hang and no reset. Three cycles
logged a warning, none of them fatal:

- An `I2C cancel timed out` and the I2C core's "transfer while suspended"
  `WARNING` on a8c000 (the Wacom bus). The S Pen charge work had run on
  `system_wq`, which is not frozen for suspend. It now runs on the freezable
  workqueue (tested live).
- `dw9808-vcm 2-000c: PM: failed to resume async: error -16` once: the
  camera focus motor's `pm_runtime_force_resume`. Not chased yet.

So light sleep is reliable enough to use. Deep sleep is not, and it is off
(see [Sleep mode](#sleep-mode)). The earlier resets in light sleep
(2026-11-16, 2026-11-19) predate the UART and CX-collapse work; any new one
goes back to the top of the list.

If it passes, the resets are either fixed or rarer than this test can show,
and the question is put off until more sleeps have been logged.

## USB keyboard wake (2026-12-14, kernel 838)

A key on a USB keyboard wakes the tablet: `wakeup-source` on the USB
controller, enabled before each sleep by `gts9p-usb-wakeup` only while a
keyboard is attached (the keyboard, its hubs and the controller).  With
wakeup the core is kept, so the USB power domains must keep state:
`usb30_prim_gdsc` and `usb3_phy_gdsc` were OFF_ON and the controller lost it
(SMMU fault, Host System Error, keyboard dead until replugged);
`gcc-sm8550-usb-gdsc-retention.patch` makes them RET_ON as on SM8650.
Owner-confirmed.  Without a keyboard nothing changes.  Not measured yet:
sleep power and CXSD with a keyboard attached.

## USB devices after sleep (fixed 2026-12-13, kernel 823)

Devices on a USB-C hub (keyboard, hub) stopped working after every sleep
until replugged.  System sleep powers the dwc3 core off (wakeup is not
enabled), but `xhci_resume()` still restored the controller's saved state:
the controller then fetched a garbage address (SMMU fault on SID 0x40),
raised a Host System Error and every device failed with `-108`.
`dwc3-reset-xhci-after-power-loss.patch` tells the xHCI to reset instead;
the devices are reset-resumed and keep working.  The "invalid context state
for evaluate context command" warnings on resume are harmless.

## Awake deep idle and fast wake (2026-12-13)

Goal: the SoC's deep states (AOSD/CXSD) with the screen off while awake,
as Android does, and a near-instant wake.

### Deep idle while awake

The CPU cluster already reaches its deepest state awake (cluster S1).
AOSD, CXSD and DDR self-refresh never happened: drivers kept power-rail
and XO votes that system sleep releases but idle did not.  Found with the
screen off (Mutter `PowerSaveMode=3`), `pm_genpd_summary`, `clk_summary`
and `pm_test=freezer` (freezes user space, leaves devices running;
`pm_test=devices` hung the tablet, do not use it):

| Hold (screen off, awake) | Fix | Default |
|---|---|---|
| hi847 (ultra-wide) MCLK: cam_cc, MMCX and MXC | `hi847.idle_power_off`: off 5 s after the last stream | on |
| va_macro LPASS_HW_MACRO/DCODEC votes | `snd_soc_lpass_va_macro.release_votes_when_idle` | on |
| DP HPD block held the DP controller, disp_cc, MMCX with nothing plugged in | `msm.oob_hpd_only` (HPD comes from USB-PD) | on |
| DSI PHY `iface` kept prepared as a pm_clk: disp_cc, MMCX | `msm.unprepare_iface_when_idle` | on |
| dw9808 rear focus motor powered while libcamera has it open (all session) | powered while the rear sensor streams; `dw9808_vcm.power_on_open` | off (=new behaviour) |
| UART kernel console (CX level 64, never powered down) | `console=ttyMSM0` removed from the vendor_boot cmdline | removed |

With all of them: CX vote 0, MMCX and MXC off, yet still no AOSD/CXSD.
What remains holds XO: the Wi-Fi PCIe link's pipe/refclk/AXI clocks (on
while the link is up, even with ath11k unbound), USB in device role with
nothing attached, UFS while in use, and the Bluetooth UART while the S Pen
is connected.  Android hands the PCIe votes to the ADSP while the link
idles (Qualcomm "DRV"); mainline has nothing like it.  Not pursued: a much
larger job (protocol from Samsung's kernel source, ath11k side, firmware
cooperation) for little gain once sleep wakes fast.

Wake-ups awake with the screen off (for later): the fingerprint overlay's
50 ms poll in gnome-shell, iio-sensor-proxy streaming the ADSP sensors
nobody reads, `galaxy-companion-hardware` writing dconf every second,
ath11k's 62/s monitor-ring timer.

### Resume time

`pm_print_times`, 30-60 s RTC sleeps:

| | Suspend devices | Resume devices |
|---|---|---|
| Before | ~860 ms | ~1.7 s |
| Focus motor fix | ~280 ms | ~1.64 s |

ath11k is now ~1.53 s of the resume: the default suspend powers the chip
down and boots its firmware again (`pci_pm_resume_early` 1.17 s,
`pci_pm_resume` 0.36 s).  WoW suspend (`ath11k.wow_suspend`, off) keeps
the firmware running: early resume 7 ms and full CXSD in sleep on the
first test, but on the second the firmware crashed in M3 (`MHI_CB_EE_RDDM`)
and Wi-Fi stayed dead until a reboot, so it stays off.

Instead the firmware boots in the background (`ath11k.background_resume`,
on): resume_early queues the power-up and returns; the work also re-runs
the MHI clients' resume_early (QRTR fails its own with -107 while the chip
is still off, and QMI needs it); `drv_start` and the regulatory notifier
wait for the work.  mac80211 only skips the driver at resume when no
interface is open, and NetworkManager leaves `wlp1s0` up (no carrier) in
sleep, so the `gts9p-wifi-down` sleep hook takes it down before sleep.
Early resume 1.18 s → 8 ms.  Wi-Fi is back 9.1 s after the wake either
way (6 cycles; NetworkManager waits ~4 s, then ~4.5 s to associate and get
DHCP), so the background boot costs nothing there.

With a USB hub attached the main resume phase is now the hub chain
re-enumerating after the xHCI reset (root hub 0.13 s, hub 0.65 s,
keyboard 0.63 s, serial): ~1.45 s.  Without one it is near zero.  Keeping
the controller powered while a device is attached (USB wakeup) would
avoid that, and let a key press wake the tablet; not tried yet.

## Wi-Fi connected while asleep (2026-12-22, `gts9p-drv`)

Off by default: Galaxy Companion → Battery → Sleep → "Stay connected to
Wi-Fi while asleep", or `sudo /usr/libexec/gts9p-wifi-sleep on|off`.

With it on, the WCN6855 stays associated in WoW with its firmware running,
in D0, while the ADSP holds the PCIe link (Qualcomm DRV, as on Android), so
the SoC still reaches CXSD and AOSD for the whole sleep (300 s and 600 s
sleeps: CXSD ~100 %, AOSD ~100 %; the ordinary sleep with Wi-Fi down reaches
CXSD but no AOSD). A magic packet wakes the tablet in 1-3 s (the firmware's
wake MSI, armed for the sleep); losing the connection wakes it too. Without
NetworkManager's patch (our `NetworkManager` 2:1.58.1-4.gts9p1) NM drops and
rejoins the network at every wake.

Pieces: `ath11k.drv_sleep` (cnss2's QMI host capabilities and wake MSI, WoW
flags DRV L1ss sleep and system suspend, MHI fast suspend, D0, the wake MSI
armed), `pcie_qcom.drv_in_suspend` (the `pcie_drv` glink client: the ADSP
takes the link, the host drops its clock and interconnect votes, L1ss sleep
5 ms), MHI fast suspend with QRTR left alone, ITS MSIs that accept
`enable_irq_wake()`. `gts9p-wifi-sleep` keeps the choice
(`/var/lib/gts9p-wifi/keep-in-sleep`, `ath11k drv_sleep=1` in modprobe.d),
restarts ath11k when turned on (the firmware takes the host capabilities at
start), and its udev rule sets the switches and the WoWLAN triggers (magic
packet, disconnect) when the phy appears. A sleep uses DRV only when the
firmware was started for it and WoWLAN triggers are set, and the link is
handed over only with an endpoint still in D0; if the ADSP does not answer,
the link stays up on host votes (no CXSD for that sleep).

Tested 2026-12-22 (kernel 919): wakes from CXSD by magic packet, after
turning it off and on, after an ADSP restart, and with the Wi-Fi radio off.
With our NetworkManager the connection survives the wake (DHCP renewed in
25 ms, same address). Battery cost: not measured yet (the gauge has no
charge counter; needs an
overnight comparison).

## Missing / to do

- [x] Live-test `sleep_charge_off` and `sleep_power_off` on the flashed kernel,
      then turn them on in `gts9p-sleep-power`
- [x] Drain with both switches on: ~0.9 %/h over 6 h (was ~1.7 %/h)
- [x] A whole night with both switches on (~1.4 %/h)
- [x] SMPS forced PWM in sleep: ruled out
- [x] Speaker amps: ruled out (at most a few mA)
- [x] Wi-Fi and Bluetooth in sleep: ruled out
- [ ] A reliable drain measurement (the gauge freezes and catches up)
- [x] USB controller and PHYs in sleep: ruled out (2026-12-06/07)
- [ ] Find the rest of the drain: panel and S Pen supply (l13b), always-on
      LDOs (l1b, l16b); each needs a kernel change. Android compared
      (2026-12-08); combined night l16b+l13b+l10b+l5b
- [ ] DW9808 focus motor runtime PM usage leak (rear module powered while awake)
- [ ] Deep SoC idle (AOSD/CXSD) while awake, as Android does
- [ ] The occasional CXSD shortfall (~6 % of a 3 h sleep on 2026-11-30)
- [ ] Wacom survey mode (`0x3b`): no measurable saving awake; untested in sleep
- [x] Light sleep only; deep sleep behind a Developer setting
- [ ] A crash record that survives a reset (none found so far)
- [ ] The dw9808 focus motor's occasional `-EBUSY` on resume
- [ ] Deep sleep's hang (put off: it saves no battery here)
- [ ] Remove the useless `gts9p-save-boot-log` service

## Measured with a USB-C meter (2026-12-12)

An inline USB-C meter between the charger and the tablet, filmed by a
webcam and read by `scripts/diagnostics/meter/meter.py` (template matching
on the meter's dot-matrix digits; a reading counts only when the meter's own
watts line equals volts x amps, or every volts/amps digit matched closely;
it learns new digit shapes from verified frames). The battery is held at a
20 % charge limit with Galaxy Companion's battery service stopped, so the
charger feeds the whole tablet and the meter sees it, also asleep.
`sleep-ab.py` runs each configuration on the tablet around a 5-minute RTC
sleep and averages the middle of it. The figures include the charger's
conversion losses (higher than battery-only sleep), but differences between
configurations are exact: a 5-minute sleep reads to about ±1 mW.

| Configuration | Sleep power | CXSD |
|---|---|---|
| Baseline (four runs) | 508–511 mW | full |
| l16b, l13b, l10b, l5b off + every radio rfkilled | 490 mW (−19) | full |
| PMK8550 clock divider 0x5b00 off | not possible: the PMIC arbiter refuses the write (firmware-owned) | |
| 14 LDOs in LPM in sleep (`sleep_lpm` list) | 507 mW (−3) | full |

Per-rail LPM survival (60 s sleeps): every enabled LDO takes LPM in sleep
except **l1g (UFS VCCQ), which resets the tablet**; that was the reset of the
first all-at-once `sleep_lpm`. The switch now takes a list (kernel 820,
empty by default). Regulator modes are ruled out: 3 mW for all of them.

**Android on the same charger and meter** (2026-12-12; battery held by
Samsung's `batt_full_capacity` at 30 %; `batt_slate_mode` cuts the charger
input altogether, so it is no use here): screen off, 20 minutes, **~505 mW
median**, the same as Fedora's 509 mW. But Android never suspended (0
suspends) and spent only ~45 % of the time in AOSD/CXSD with the cable
attached, where Fedora is in CXSD throughout. So with a cable the charger
path itself is a large part of the ~500 mW, and the meter cannot give an
absolute Android/Fedora comparison; it remains exact for A/B tests on
Fedora, where the missing ~290 mW (battery side) would show as a step of
300 mW or more.

The rails, radios, regulator modes, amplifiers, chargers, USB-C, boost and
redriver are now all accounted for, at about 20 mW together. Still open:
the grip sensors and anything Linux does not control.
