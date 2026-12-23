#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Set the built-in panel's refresh rate through Mutter (run in the session).

    set-refresh.py            show the modes of the built-in panel
    set-refresh.py RATE       switch it to RATE Hz (temporary: Mutter's
                              "temporary" method, not saved to monitors.xml)

Keeps the layout, scale, transform and every other monitor as they are.
"""
import sys

from gi.repository import Gio, GLib

BUS = ("org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
       "org.gnome.Mutter.DisplayConfig")
TEMPORARY = 1


def proxy():
    return Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE,
                                          None, *BUS, None)


def state(display):
    return display.call_sync("GetCurrentState", None, Gio.DBusCallFlags.NONE, -1, None).unpack()


def builtin(monitors):
    for spec, modes, props in monitors:
        if props.get("is-builtin") or spec[0].startswith(("DSI", "eDP")):
            return spec, modes
    raise SystemExit("set-refresh: no built-in panel")


def current_mode(monitors, connector):
    for spec, modes, _props in monitors:
        if spec[0] == connector:
            for mode in modes:
                if mode[6].get("is-current"):
                    return mode
    return None


def apply(display, rate):
    serial, monitors, logical, _props = state(display)
    spec, modes = builtin(monitors)
    cur = current_mode(monitors, spec[0])
    width, height = (cur[1], cur[2]) if cur else (modes[0][1], modes[0][2])
    target = min((m for m in modes if (m[1], m[2]) == (width, height)),
                 key=lambda m: abs(m[3] - rate))
    if cur and cur[0] == target[0]:
        return target
    config = []
    for x, y, scale, transform, primary, mons, _lprops in logical:
        entries = []
        for connector, *_rest in mons:
            mode = target[0] if connector == spec[0] else current_mode(monitors, connector)[0]
            entries.append((connector, mode, {}))
        config.append((x, y, scale, transform, primary, entries))
    display.call_sync("ApplyMonitorsConfig",
                      GLib.Variant("(uua(iiduba(ssa{sv}))a{sv})", (serial, TEMPORARY, config, {})),
                      Gio.DBusCallFlags.NONE, -1, None)
    return target


def main():
    display = proxy()
    if len(sys.argv) == 1:
        _serial, monitors, _logical, _props = state(display)
        spec, modes = builtin(monitors)
        for mode in modes:
            mark = " (current)" if mode[6].get("is-current") else ""
            print(f"{spec[0]} {mode[0]}  {mode[3]:.2f} Hz{mark}")
        return
    target = apply(display, float(sys.argv[1]))
    print(f"set-refresh: {target[0]}")


if __name__ == "__main__":
    main()
