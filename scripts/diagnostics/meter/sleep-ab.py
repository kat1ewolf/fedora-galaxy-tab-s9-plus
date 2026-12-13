#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Measure the tablet's power in system sleep with the webcam-read USB-C meter.

The battery is held at its charge limit (not charging), so the charger feeds
the whole tablet and the meter shows its draw live, also while suspended.
For each named configuration: run its "before" commands on the tablet,
suspend it on an RTC timer for MINUTES, average the meter readings over the
middle of the sleep, check over ssh that the SoC reached CX collapse, run the
"after" commands.

    sleep-ab.py [--minutes N] [--repeat R] CONFIG...

CONFIG is "name" or "name:before-shell:after-shell" (run with sudo on the
tablet).  "baseline" needs nothing.  Results go to stdout and sleep-ab.log.
"""
import argparse
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYTHON = str(Path.home() / "Code/port/work/meter-venv/bin/python")
TABLET = "novawolf@192.168.50.211"
LOG = HERE / "sleep-ab.log"
STATS = "/sys/kernel/debug/qcom_stats/cxsd"

readings = []          # (time, watts, volts, amps)
lock = threading.Lock()


def meter_thread():
    process = subprocess.Popen([PYTHON, str(HERE / "meter.py"), "read", "--every", "1", "--learn"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    for line in process.stdout:
        parts = line.split()
        if len(parts) >= 8 and parts[3] == "V":
            with lock:
                readings.append((time.time(), float(parts[6]), float(parts[2]), float(parts[4])))


def ssh(command, timeout=60):
    return subprocess.run(["ssh", "-o", "ConnectTimeout=10", TABLET, command],
                          capture_output=True, text=True, timeout=timeout)


def cxsd():
    out = ssh(f"sudo sed -n 's/^Accumulated Duration: //p' {STATS}").stdout.strip()
    return int(out) if out.isdigit() else None


def wait_up():
    while ssh("true", timeout=15).returncode != 0:
        time.sleep(5)


def measure(name, before, after, minutes):
    """One sleep.  Everything runs on the tablet in one transient unit:
    BEFORE, the suspend, waiting for the resume, AFTER, so a step that cuts
    the network (radios off) cannot strand it."""
    # battery held idle (again, should a safety reboot have reset it)
    ssh("sudo systemctl stop galaxy-companion-charge-limit.service; "
        "echo 20 | sudo tee /sys/class/power_supply/sm5714-battery/charge_control_end_threshold >/dev/null")
    time.sleep(10)
    c0 = cxsd()
    seconds = int(minutes * 60)
    job = (f"{before or 'true'}; sleep 3; n0=$(cat /sys/power/suspend_stats/success); "
           f"rtcwake -m no -s {seconds} >/dev/null; systemctl suspend; "
           "until [ \"$(cat /sys/power/suspend_stats/success)\" != \"$n0\" ]; do sleep 2; done; "
           f"sleep 2; {after or 'true'}")
    ssh(f"sudo systemd-run --unit=sleepab-{int(time.time())} sh -c {job!r}")
    start = time.time() + 3
    time.sleep(seconds + 15)
    wait_up()
    time.sleep(5)
    c1 = cxsd()
    # the middle of the sleep: skip the first 60 s and the last 30 s
    with lock:
        window = [w for t, w, _, _ in readings if start + 60 <= t <= start + seconds - 30]
    cx = (c1 - c0) / 19.2e6 if c0 is not None and c1 is not None else float("nan")
    if not window:
        result = f"{name}: no meter readings during the sleep"
    else:
        mean = statistics.mean(window)
        spread = statistics.pstdev(window)
        # battery-side estimate: ~3.85 V battery, ~88 % converter efficiency
        ma = mean / 3.85 * 0.88 * 1000
        result = (f"{name}: {mean * 1000:.0f} mW (sd {spread * 1000:.0f}, n {len(window)}),"
                  f" ~{ma:.0f} mA at the battery; CXSD {cx:.0f}/{seconds} s")
    line = f"{time.strftime('%F %T')} {result}"
    print(line, flush=True)
    with LOG.open("a") as out:
        out.write(line + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--minutes", type=float, default=5)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("configs", nargs="+")
    args = parser.parse_args()
    threading.Thread(target=meter_thread, daemon=True).start()
    time.sleep(5)
    for _ in range(args.repeat):
        for config in args.configs:
            name, _, rest = config.partition(":")
            before, _, after = rest.partition(":")
            measure(name, before, after, args.minutes)
            time.sleep(20)


if __name__ == "__main__":
    sys.exit(main())
