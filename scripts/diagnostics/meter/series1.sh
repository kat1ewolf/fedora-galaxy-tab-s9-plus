#!/bin/bash
# Unattended meter series (2026-12-12): Wi-Fi chip, SPSS, ADSP, all together.
# Steps live in gts9p-ab-step (installed in /usr/local/sbin on the tablet);
# a step that loses Wi-Fi reboots the tablet when it does not come back.
cd "$(dirname "$0")"
S=/usr/local/sbin/gts9p-ab-step
~/Code/port/work/meter-venv/bin/python sleep-ab.py --minutes 5 baseline \
	"wifi-chip-off:$S wifi-off:$S wifi-on" baseline \
	"spss-off:$S spss-off:$S spss-on" baseline \
	"adsp-off:$S adsp-off:$S adsp-on" baseline \
	"all-off:$S wifi-off spss-off adsp-off bt-off rails-off:$S rails-on bt-on adsp-on spss-on wifi-on" \
	baseline 2>&1 | grep -E "mW|no meter"
# back to normal: a reboot restores every service and the user's battery settings
ssh -o ConnectTimeout=10 novawolf@192.168.50.211 'sudo systemctl reboot' || true
