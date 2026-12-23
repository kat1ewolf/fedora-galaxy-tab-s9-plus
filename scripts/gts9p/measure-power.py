#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Measure the tablet's battery draw while awake (run on the tablet).

    measure-power.py [--seconds N] [--label TEXT] [--settle S]

Samples the fuel gauge (sm5714) once a second: current_now x voltage_now.
The gauge updates about once a second, so short runs are noisy; use 120 s or
more and compare medians.  Refuses to run on USB power (the gauge then shows
the charger's balance, not the draw).  Keeps the session from going idle with
gnome-session-inhibit when it is available, so the screen stays on, but
leaves brightness and everything else as they are: set them up first and do
not touch the screen while it runs.  Also reports interrupts per second and
the busiest interrupt sources, to see wakeups.
"""
import argparse
import os
import statistics
import subprocess
import sys
import time

BATTERY = "/sys/class/power_supply/sm5714-battery"
USB = "/sys/class/power_supply/sm5714-usb/online"


def read(path):
    with open(path) as f:
        return f.read().strip()


def interrupts():
    counts = {}
    with open("/proc/interrupts") as f:
        cpus = len(f.readline().split())
        for line in f:
            parts = line.split()
            if not parts or not parts[0].endswith(":"):
                continue
            total = sum(int(p) for p in parts[1:1 + cpus] if p.isdigit())
            name = " ".join(parts[1 + cpus:])[-48:] or parts[0]
            counts[parts[0].rstrip(":") + " " + name] = total
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--settle", type=int, default=10,
                        help="seconds to wait before sampling (default 10)")
    parser.add_argument("--label", default="")
    args = parser.parse_args()

    if read(USB) == "1":
        sys.exit("measure-power: on USB power; unplug the tablet first")

    inhibit = None
    if os.environ.get("DBUS_SESSION_BUS_ADDRESS") and os.path.exists("/usr/bin/gnome-session-inhibit"):
        inhibit = subprocess.Popen(
            ["gnome-session-inhibit", "--inhibit", "idle", "--reason", "measure-power",
             "sleep", str(args.settle + args.seconds + 5)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(args.settle)
        before = interrupts()
        powers, currents = [], []
        start = time.monotonic()
        for i in range(args.seconds):
            ua = -int(read(f"{BATTERY}/current_now"))   # negative while discharging
            uv = int(read(f"{BATTERY}/voltage_now"))
            currents.append(ua / 1000)
            powers.append(ua * uv / 1e9)                  # mW
            time.sleep(max(0, start + i + 1 - time.monotonic()))
        after = interrupts()
    finally:
        if inhibit:
            inhibit.terminate()

    elapsed = time.monotonic() - start
    deltas = sorted(((after.get(k, 0) - v, k) for k, v in before.items()), reverse=True)
    total_irq = sum(d for d, _ in deltas) / elapsed
    label = f" [{args.label}]" if args.label else ""
    print(f"measure-power{label}: {args.seconds} s, brightness "
          f"{read('/sys/class/backlight/' + os.listdir('/sys/class/backlight')[0] + '/brightness')}")
    print(f"  power   median {statistics.median(powers):7.0f} mW  mean {statistics.mean(powers):7.0f} mW"
          f"  stdev {statistics.pstdev(powers):5.0f}")
    print(f"  current median {statistics.median(currents):7.0f} mA  mean {statistics.mean(currents):7.0f} mA")
    print(f"  interrupts {total_irq:.0f}/s; busiest:")
    for d, k in deltas[:6]:
        print(f"    {d / elapsed:7.1f}/s  {k}")


if __name__ == "__main__":
    main()
