#!/bin/bash
# SPDX-License-Identifier: MIT
# Which LDOs survive LPM in the sleep set?  For each regulator: one 60 s timed
# sleep with only it in qcom_rpmh_regulator.sleep_lpm; a reset (fresh boot)
# marks it unsafe.  Diagnostic for the sleep-drain work (docs/sleep.md).
#   lpm-survival.sh RAIL...
T=novawolf@192.168.50.211
LOG=$(dirname "$0")/lpm-survival.log
s() { ssh -o ConnectTimeout=10 "$T" "$@"; }
up() { until s true 2>/dev/null; do sleep 5; done; }
boot_id() { s cat /proc/sys/kernel/random/boot_id; }
prepare() {   # after a reset: battery held idle again for the meter tests
	s 'sudo systemctl stop galaxy-companion-charge-limit.service; echo 20 | sudo tee /sys/class/power_supply/sm5714-battery/charge_control_end_threshold >/dev/null'
}
for rail in "$@"; do
	up
	b0=$(boot_id)
	s "echo $rail | sudo tee /sys/module/qcom_rpmh_regulator/parameters/sleep_lpm >/dev/null; sudo systemd-run --unit=lpmsurv-\$(date +%s) sh -c 'sleep 2; rtcwake -m no -s 60 >/dev/null; echo mem > /sys/power/state'" >/dev/null
	sleep 90
	up; sleep 5
	if [ "$(boot_id)" = "$b0" ]; then
		result=survives
		s 'echo | sudo tee /sys/module/qcom_rpmh_regulator/parameters/sleep_lpm >/dev/null'
	else
		result=RESET
		sleep 60; prepare
	fi
	echo "$(date +%F_%T) $rail $result" | tee -a "$LOG"
done
