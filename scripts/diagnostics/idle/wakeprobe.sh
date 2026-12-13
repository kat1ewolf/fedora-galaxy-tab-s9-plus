#!/bin/bash
# wakeprobe.sh: screen off, trace task wakeups and timers for 15 s
U=$(id -u novawolf); B=unix:path=/run/user/$U/bus
psm() { runuser -u novawolf -- env DBUS_SESSION_BUS_ADDRESS=$B gdbus call --session --dest org.gnome.Mutter.DisplayConfig --object-path /org/gnome/Mutter/DisplayConfig --method org.freedesktop.DBus.Properties.Set org.gnome.Mutter.DisplayConfig PowerSaveMode "<int32 $1>" >/dev/null; }
cd /sys/kernel/tracing
eval "${PRE:-true}"
psm 3; sleep 8
snap() { for s in apss aosd cxsd; do printf "%s=%s " $s "$(sed -n "s/^Accumulated Duration: //p" /sys/kernel/debug/qcom_stats/$s)"; done; echo; }
S0=$(snap)
echo 0 > tracing_on; echo > trace; echo 16384 > buffer_size_kb
for e in sched/sched_wakeup timer/timer_expire_entry timer/hrtimer_expire_entry workqueue/workqueue_execute_start irq/irq_handler_entry; do echo 1 > events/$e/enable; done
echo 1 > tracing_on; sleep 15; echo 0 > tracing_on
for e in sched/sched_wakeup timer/timer_expire_entry timer/hrtimer_expire_entry workqueue/workqueue_execute_start irq/irq_handler_entry; do echo 0 > events/$e/enable; done
S1=$(snap)
psm 0
eval "${POST:-true}"
echo "stats before: $S0"; echo "stats after:  $S1"
echo "== woken tasks"; grep sched_wakeup trace | grep -o 'comm=[^ ]*' | sort | uniq -c | sort -rn | head -12
echo "== timers"; grep -E 'timer_expire_entry' trace | grep -o 'function=[^ ]*' | sort | uniq -c | sort -rn | head -8
echo "== workqueues"; grep workqueue_execute_start trace | grep -o 'function [^ ]*' | sort | uniq -c | sort -rn | head -10
echo "== irqs"; grep irq_handler_entry trace | grep -o 'name=[^ ]*' | sort | uniq -c | sort -rn | head -10
