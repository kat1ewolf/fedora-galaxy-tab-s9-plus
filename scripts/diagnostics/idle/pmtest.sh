#!/bin/bash
# pmtest.sh LEVEL SECONDS: screen off, pm_test at LEVEL (freezer/devices/...), report SoC sleep deltas
L=$1; T=${2:-60}
U=$(id -u novawolf); BUS=unix:path=/run/user/$U/bus
psm() { runuser -u novawolf -- env DBUS_SESSION_BUS_ADDRESS=$BUS gdbus call --session --dest org.gnome.Mutter.DisplayConfig --object-path /org/gnome/Mutter/DisplayConfig --method org.freedesktop.DBus.Properties.Set org.gnome.Mutter.DisplayConfig PowerSaveMode "<int32 $1>" >/dev/null; }
snap() { for s in apss aosd cxsd ddr; do printf "%s=%s " $s "$(sed -n 's/^Accumulated Duration: //p' /sys/kernel/debug/qcom_stats/$s)"; done; awk '/^S1/{printf "S1ms=%s",$2}' /sys/kernel/debug/pm_genpd/power-domain-cluster/idle_states; echo; }
eval "${PRE:-true}"
psm 3; sleep 6
echo $T > /sys/module/suspend/parameters/pm_test_delay
echo $L > /sys/power/pm_test
S0=$(snap); t0=$(date +%s.%N)
echo mem > /sys/power/state
t1=$(date +%s.%N); S1=$(snap)
echo none > /sys/power/pm_test; echo 5 > /sys/module/suspend/parameters/pm_test_delay
psm 0
eval "${POST:-true}"
echo "level=$L elapsed=$(echo "$t1 - $t0" | bc)"
echo "before $S0"; echo "after  $S1"
