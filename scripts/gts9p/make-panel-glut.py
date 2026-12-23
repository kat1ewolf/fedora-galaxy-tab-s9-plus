#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Make the ana38407 60 Hz gamma offset firmware from Samsung's panel data.

    make-panel-glut.py GTS9P_ANA38407_AMSA24VU05.dat OUT.bin

The panel's real 60 Hz drive ("60HS"/"30HS" in the panel data) needs a gamma
offset (GLUT) row for the brightness level, written to EB/EC with every
brightness change.  The stock vendor firmware's panel data file holds them
(GLUT_OFFSET_60HS, one row per platform level) with the levels' WRDISBV
(NORMAL_CANDELA_MAP, HBM_CANDELA_MAP).  Output, little-endian:

    "A38G" u8 version=1  u16 levels  u8 eb_len  u8 ec_len
    u16 wrdisbv[levels]          normal levels 0..255, then HBM 256..
    u8  rows[levels][eb_len + ec_len]

panel-samsung-ana38407 loads it as samsung/ana38407-amsa24vu05-glut60.bin.
"""
import re
import struct
import sys

EB_LEN, EC_LEN = 110, 82


def block(text, name):
    m = re.search(r'^%s\s*=\s*"(.*?)^"' % re.escape(name), text, re.S | re.M)
    if not m:
        raise SystemExit(f"make-panel-glut: no {name}")
    return m.group(1)


def candela(text, name):
    levels = []
    for line in block(text, name).splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].isdigit():
            levels.append((int(parts[0]), int(parts[1])))
    return levels


def main(src, out):
    text = open(src, encoding="latin-1").read()
    levels = candela(text, "NORMAL_CANDELA_MAP") + candela(text, "HBM_CANDELA_MAP")
    if [lvl for lvl, _ in levels] != list(range(len(levels))):
        raise SystemExit("make-panel-glut: platform levels are not 0..n-1")
    rows = []
    for line in block(text, "GLUT_OFFSET_60HS").splitlines():
        line = line.strip().rstrip(",")
        if line:
            row = bytes(int(b, 16) for b in line.split())
            if len(row) != EB_LEN + EC_LEN:
                raise SystemExit(f"make-panel-glut: a row of {len(row)} bytes")
            rows.append(row)
    if len(rows) != len(levels):
        raise SystemExit(f"make-panel-glut: {len(rows)} rows for {len(levels)} levels")
    with open(out, "wb") as f:
        f.write(b"A38G" + struct.pack("<BHBB", 1, len(levels), EB_LEN, EC_LEN))
        f.write(struct.pack(f"<{len(levels)}H", *(w for _, w in levels)))
        for row in rows:
            f.write(row)
    print(f"make-panel-glut: {len(levels)} levels -> {out}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
