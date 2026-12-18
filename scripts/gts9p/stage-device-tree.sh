#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Stage the SM-X810 device files for Fedora into DEST (which must not exist):
# the Ubuntu device package's tree without its Debian and initramfs-tools
# parts, then the S9+-only tree (packaging/gts9p) over it.  The result is what
# the gts9p-device RPM installs.
#
#   stage-device-tree.sh DEST
#
# 62-gts9p-sensor-mount-matrix.rules stays out: it turns the X910 matrix by
# 180 degrees for the X910 sensor registry the Ubuntu image runs, while
# Fedora's sensor tree is the S9+'s own (make-firmware-tree.py), for which
# the X910 matrix is right (owner's rotation test, 2026-12-04).
#
# main.lua.d stays out too: it is the Noble (WirePlumber 0.4) copy of the
# camera rules. Fedora's WirePlumber 0.5 only reads wireplumber.conf.d and
# warns about the Lua file at every start.
set -euo pipefail

repo=$(cd "$(dirname "$0")/../.." && pwd)
dest=${1:?usage: stage-device-tree.sh DEST}
[ ! -e "$dest" ] || { echo "stage-device-tree: $dest exists" >&2; exit 1; }
mkdir -p "$dest"

tar -C "$repo/packaging/ubuntu-gts9u-device" -c \
	--exclude=./DEBIAN --exclude=./etc/initramfs-tools --exclude=./usr/share/initramfs-tools \
	--exclude=./usr/share/gnome-shell/extensions/flashlight@ubuntu-gts9u \
	--exclude=./usr/libexec/ubuntu-gts9u-enable-flashlight \
	--exclude=./usr/lib/udev/rules.d/62-gts9p-sensor-mount-matrix.rules \
	--exclude=./usr/share/wireplumber/main.lua.d . |
	tar -C "$dest" -x
tar -C "$repo/packaging/gts9p" -c --exclude=./etc/apt --exclude=./README.md . | tar -C "$dest" -x

# Fedora's GDM reads vendor dconf keyfiles from the gdm system database
# (/etc/dconf/db/gdm.d, compiled by dconf update), not Ubuntu's
# /usr/share/gdm/dconf.
if [ -d "$dest/usr/share/gdm/dconf" ]; then
	mkdir -p "$dest/etc/dconf/db/gdm.d"
	mv "$dest"/usr/share/gdm/dconf/* "$dest/etc/dconf/db/gdm.d/"
	rmdir "$dest/usr/share/gdm/dconf" "$dest/usr/share/gdm" 2>/dev/null || :
fi

# The S9+ uses Galaxy Companion's flashlight tile, a client of its D-Bus API
# (Flashlight1); the X910's own tile is left out above.
override=$dest/usr/share/glib-2.0/schemas/90_ubuntu-gts9u-flashlight.gschema.override
[ ! -f "$override" ] || sed -i "s/'flashlight@ubuntu-gts9u'/'flashlight@agcarbajo.github.io'/" "$override"

# git keeps only the x bit, and most of these scripts are 0644 in it; the
# Debian build set the modes (build-device-package.sh), so set them the same
# way.
find "$dest" -type d -exec chmod 0755 {} +
find "$dest" -type f -exec chmod 0644 {} +
find "$dest/usr/libexec" "$dest/usr/lib/systemd/system-sleep" -type f -exec chmod 0755 {} +
find "$dest/usr/bin" -type f -name 'gts9u-*' -exec chmod 0755 {} +
# Files git does record as executable (e.g. the systemd user environment
# generator) keep their bit.
for src in "$repo/packaging/ubuntu-gts9u-device" "$repo/packaging/gts9p"; do
	(cd "$src" && find . -type f -perm -u+x ! -path './DEBIAN/*') | while read -r f; do
		[ ! -f "$dest/$f" ] || chmod 0755 "$dest/$f"
	done
done
