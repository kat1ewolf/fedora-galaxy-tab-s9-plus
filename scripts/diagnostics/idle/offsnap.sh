#!/bin/bash
# offsnap.sh: screen off 15 s, then list what still holds clocks and power-domain votes
U=$(id -u novawolf); BUS=unix:path=/run/user/$U/bus
psm() { runuser -u novawolf -- env DBUS_SESSION_BUS_ADDRESS=$BUS gdbus call --session --dest org.gnome.Mutter.DisplayConfig --object-path /org/gnome/Mutter/DisplayConfig --method org.freedesktop.DBus.Properties.Set org.gnome.Mutter.DisplayConfig PowerSaveMode "<int32 $1>" >/dev/null; }
psm 3; sleep 15
echo "== clocks (enabled, non-core)"
awk 'NR>3 && $2>0' /sys/kernel/debug/clk/clk_summary | grep -viE "pll|cpu|rpmh|bi_tcxo|gcc_|xo-board|sleep_clk" | awk '{print $1, $2, $(NF-1)}' | head -30
echo "== rpmh domains with votes"
awk '/^(cx|mmcx|mxc|mx|lcx|lmx|ebi|nsp|gfx|mss)[ _]/{d=$1; st=$2; perf=$3; print "DOMAIN", d, st, perf; next} /^[a-z]/{d=""} d!="" && /active|on/ && NF>=3 {print "   ", $1, $2, $3}' /sys/kernel/debug/pm_genpd/pm_genpd_summary
echo "== gdscs on"
awk '/_gdsc +on/{print $1}' /sys/kernel/debug/pm_genpd/pm_genpd_summary | tr '\n' ' '; echo
psm 0
