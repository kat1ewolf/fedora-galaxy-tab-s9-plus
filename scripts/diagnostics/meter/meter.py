#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read a USB-C power meter's display through a webcam (sleep-drain work).

The meter (three lines: volts blue, amps red, watts yellow; a monospaced
dot-matrix font, 7 cells per line: six digits and a decimal point, then the
unit letter) is filmed upside down by a webcam.  Each frame is rotated, the
display found as the bright area, split into its three line bands, each line
cut into 52-pixel cells and every cell matched against labelled templates.

    meter.py setup                 camera controls (manual focus/exposure)
    meter.py read [--every S]      print "time volts amps watts" lines
    meter.py harvest DIR           save unrecognised cells for labelling
    meter.py label DIR CELL LABEL  file a harvested cell as a template

Templates live beside this script in templates/<label>_<n>.png, label one of
0-9 or "dot".  Needs numpy and Pillow (work/meter-venv) and ffmpeg.
"""
import argparse
import io
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageFilter

DEVICE = os.environ.get("METER_CAMERA", "/dev/video2")
FOCUS = int(os.environ.get("METER_FOCUS", "630"))
EXPOSURE = int(os.environ.get("METER_EXPOSURE", "20"))
TEMPLATES = Path(__file__).resolve().parent / "templates"
CELL = 52            # character pitch in pixels at 1080p
CELLS = 7            # six digits and the point
GLYPH = (24, 36)     # normalised template size (w, h)
SURE = 0.85          # volts/amps cells this close need no watts check
MIN_SCORE = 0.50     # below this a cell is "unknown"; the watts check guards the rest


def setup():
    for control in ("auto_exposure=1", "exposure_dynamic_framerate=0",
                    "focus_automatic_continuous=0", f"exposure_time_absolute={EXPOSURE}",
                    f"focus_absolute={FOCUS}"):
        subprocess.run(["v4l2-ctl", "-d", DEVICE, "-c", control], check=False)


def frames(every):
    """Rotated grey-max frames (numpy arrays), one per `every` seconds."""
    rate = f"1/{every}" if every >= 1 else str(round(1 / every))
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "v4l2",
               "-input_format", "mjpeg", "-video_size", "1920x1080", "-i", DEVICE,
               "-vf", f"hflip,vflip,fps={rate}", "-f", "image2pipe", "-c:v", "mjpeg", "-"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE)
    buffer = b""
    try:
        while True:
            chunk = process.stdout.read(65536)
            if not chunk:
                return
            buffer += chunk
            while True:
                start = buffer.find(b"\xff\xd8")
                end = buffer.find(b"\xff\xd9", start + 2)
                if start < 0 or end < 0:
                    break
                jpeg, buffer = buffer[start:end + 2], buffer[end + 2:]
                image = np.asarray(Image.open(io.BytesIO(jpeg)), dtype=float)
                yield image.max(axis=2)
    finally:
        process.kill()


def runs(mask):
    """(start, end) of each run of True values."""
    out, start = [], None
    for i, value in enumerate(mask):
        if value and start is None:
            start = i
        elif not value and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def lines(lum):
    """The three text lines: (row slice, column offset) bands of the display.

    The display is the bright area; its rows group into three bands (the
    arrow at the right of the amps line is excluded by width)."""
    bright = lum > max(60.0, lum.max() * 0.35)
    rows = runs(bright.sum(axis=1) > 8)
    bands = [r for r in rows if r[1] - r[0] >= 40]
    if len(bands) < 2:
        return []
    out = []
    for y0, y1 in bands[:3]:
        band = lum[y0:y1 + 1]
        cols = band.max(axis=0)
        lit = np.where(cols > band.max() * 0.35)[0]
        if lit.size == 0:
            continue
        out.append((y0, y1, int(lit.min())))
    # One grid for the whole display: a line starting with a narrow "1"
    # starts right of its cell, so align every line to the leftmost start.
    x0 = min(x for _, _, x in out) if out else 0
    return [(y0, y1, x0) for y0, y1, _ in out]


def pitch(lum, bands):
    """Character pitch, measured: the usual distance between the starts of
    neighbouring digits (wide runs of lit columns) over the lines that split
    cleanly, so the camera's distance does not matter.  Falls back to the
    line height (52 px per 85 px of height at the first camera position)."""
    steps = []
    for y0, y1, x0 in bands:
        band = lum[y0:y1 + 1, x0:]
        cols = band.max(axis=0) > band.max() * 0.35
        found = [r for r in runs(cols) if r[1] - r[0] > 2]
        if len(found) < 4:
            continue
        widest = max(r[1] - r[0] for r in found)
        starts = [r[0] for r in found if r[1] - r[0] >= 0.6 * widest]
        steps += [b - a for a, b in zip(starts, starts[1:])]
    if steps:
        shortest = min(steps)
        single = sorted(d for d in steps if d < 1.5 * shortest)
        return single[len(single) // 2]
    height = max(y1 - y0 + 1 for y0, y1, _ in bands)
    return max(8, round(height * 52 / 85))


def cells(lum, band, step=CELL):
    """The line's character cells at fixed grid positions, as boolean arrays.

    A slight blur first merges the dot matrix of the dimmer lines into
    strokes, so bright and dim lines threshold alike."""
    y0, y1, x0 = band
    region = Image.fromarray(lum[y0:y1 + 1, x0:x0 + step * CELLS].astype("uint8"))
    digits = np.asarray(region.filter(ImageFilter.GaussianBlur(1.5)), dtype=float)
    level = digits.max() * 0.40
    for k in range(CELLS):
        cell = digits[:, k * step:(k + 1) * step] > level
        if cell.shape[1] < step // 2:
            break
        yield cell


def normalise(cell):
    """The cell at its fixed position (no cropping to the lit pixels, which
    would let an edge of the next digit stretch the glyph), with the fraction
    of its height that is lit (a decimal point is low and short)."""
    ys, _ = np.where(cell)
    if ys.size < 8:
        return None
    image = Image.fromarray((cell * 255).astype("uint8")).resize(GLYPH)
    return np.asarray(image, dtype=float) / 255.0, (ys.max() - ys.min() + 1) / cell.shape[0]


def load_templates():
    templates = []
    for path in sorted(TEMPLATES.glob("*.png")):
        label = path.stem.rsplit("_", 1)[0]
        array = np.asarray(Image.open(path).convert("L"), dtype=float) / 255.0
        templates.append((label, array))
    return templates


def classify(cell, templates):
    norm = normalise(cell)
    if norm is None:
        return "?", 0.0
    glyph, height = norm
    if height < 0.3:
        return ".", 1.0
    best, score = "?", -1.0
    g = glyph - glyph.mean()
    for label, template in templates:
        t = template - template.mean()
        denominator = np.sqrt((g * g).sum() * (t * t).sum()) or 1.0
        s = float((g * t).sum() / denominator)
        if s > score:
            best, score = label, s
    return best, score


def read_frame(lum, templates, keep=None):
    values, worst = [], 1.0
    bands = lines(lum)[:3]
    step = pitch(lum, bands) if bands else CELL
    for index, band in enumerate(bands):
        text = ""
        for cell in cells(lum, band, step):
            if keep is not None:
                keep.append(cell)
            label, score = classify(cell, templates)
            if index < 2:   # volts and amps; the watts line is only a check
                worst = min(worst, score)
            text += "." if label in (".", "dot") else label
        values.append(text)
    return values, worst


def number(text):
    try:
        return float(text) if text.count(".") == 1 and "?" not in text else None
    except ValueError:
        return None


def check(values, worst):
    """(volts, amps, watts) when the reading can be trusted, else None: every
    volts/amps cell matched well, and the meter's own watts line agrees with
    volts x amps within 0.5 %, so one misread digit cannot pass."""
    nums = [number(v) for v in values]
    if len(nums) < 3 or None in nums[:2] or worst < MIN_SCORE:
        return None
    volts, amps, watts = nums[0], nums[1], nums[2]
    agrees = watts is not None and abs(watts - volts * amps) <= 0.005 * max(watts, 0.01) + 0.0002
    # The watts line (dimmest, smallest digits) misreads most; when it does,
    # trust volts and amps only if every one of their cells matched closely.
    if not agrees and worst < SURE:
        return None
    return volts, amps, volts * amps


MAX_PER_LABEL = 40


def learn(values, kept, templates):
    """A frame whose watts line agrees with volts x amps is read correctly:
    file its weakly matched cells as templates (bounded per digit)."""
    nums = [number(v) for v in values]
    if len(nums) < 3 or None in nums:
        return 0
    if abs(nums[2] - nums[0] * nums[1]) > 0.002 * max(nums[2], 0.01) + 0.0001:
        return 0
    text = "".join(values)
    if len(text) != len(kept):
        return 0
    added = 0
    for ch, cell in zip(text, kept):
        if ch == ".":
            continue
        label, score = classify(cell, templates)
        if label == ch and score >= 0.85:
            continue
        n = len(list(TEMPLATES.glob(f"{ch}_*.png")))
        if n >= MAX_PER_LABEL:
            continue
        norm = normalise(cell)
        if norm is None:
            continue
        Image.fromarray((norm[0] * 255).astype("uint8")).save(TEMPLATES / f"{ch}_{n}.png")
        templates.append((ch, norm[0]))
        added += 1
    return added


def command_read(args):
    templates = load_templates()
    for lum in frames(args.every):
        kept = []
        values, worst = read_frame(lum, templates, kept)
        if args.learn:
            learn(values, kept, templates)
        good = check(values, worst)
        stamp = time.strftime("%F %T")
        if good:
            volts, amps, watts = good
            print(f"{stamp} {volts:.5f} V {amps:.5f} A {watts:.4f} W", flush=True)
        else:
            print(f"{stamp} unreadable {values} (match {worst:.2f})", flush=True)


def command_harvest(args):
    out = Path(args.dir)
    out.mkdir(parents=True, exist_ok=True)
    templates = load_templates()
    seen = 0
    for lum in frames(args.every):
        bands = lines(lum)[:3]
        step = pitch(lum, bands) if bands else CELL
        for band in bands:
            for cell in cells(lum, band, step):
                label, score = classify(cell, templates)
                if score >= 0.92:
                    continue
                norm = normalise(cell)
                if norm is None or norm[1] < 0.3:
                    continue
                name = out / f"cell{seen:04d}_{label}_{score:.2f}.png"
                Image.fromarray((norm[0] * 255).astype("uint8")).save(name)
                seen += 1
        if seen >= args.limit:
            break
    print(f"{seen} cells in {out}")


def command_label(args):
    TEMPLATES.mkdir(exist_ok=True)
    n = len(list(TEMPLATES.glob(f"{args.label}_*.png")))
    Image.open(Path(args.dir) / args.cell).save(TEMPLATES / f"{args.label}_{n}.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup")
    p = sub.add_parser("read"); p.add_argument("--every", type=float, default=1.0)
    p.add_argument("--learn", action="store_true", help="file weak cells of verified frames as templates")
    p = sub.add_parser("harvest"); p.add_argument("dir"); p.add_argument("--every", type=float, default=1.0)
    p.add_argument("--limit", type=int, default=200)
    p = sub.add_parser("label"); p.add_argument("dir"); p.add_argument("cell"); p.add_argument("label")
    args = parser.parse_args()
    {"setup": lambda a: setup(), "read": command_read, "harvest": command_harvest,
     "label": command_label}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
