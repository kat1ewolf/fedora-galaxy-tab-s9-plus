#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
#
# Fedora aarch64 RPMs of Droidloom (Android apps in native windows), for the
# Galaxy Companion "Android apps" subsystem.
#
# Droidloom publishes Fedora RPMs only for x86_64; for aarch64 it publishes
# Arch Linux ARM packages.  Its own release tool makes the x86_64 RPMs by
# converting the finished pacman packages (tools/droidloom-package/src/
# distros.rs): the same files, Fedora's dependencies, the package scripts that
# call droidloom-package-helper, and the SELinux module.  This does the same
# for the aarch64 packages: nothing is compiled.
#
#   scripts/build-droidloom-rpms.sh [PROGRAMS]  newest published release
#
# PROGRAMS: the output of packaging/droidloom/build-host-programs.sh (built
# on an aarch64 machine) for this release, which droidloom-runtime carries
# in place of the upstream programs: upstream's detect only the combined
# msm display/GPU device, not the separate Adreno render node this port's
# kernel has (msm.separate_gpu_kms=1).
#
# The pacman packages are checked against the SHA-256 sums in the signed-off
# package database of the release (denialwm.github.io/droidloom/aarch64).
# RPMs land in work/build/out/droidloom-rpms, with release "<upstream>.gts9p"
# (the runtime: make-spec.py's RUNTIME_SUFFIX).  DROIDLOOM_ONLY=runtime
# rebuilds only the packages whose file name matches.
set -euo pipefail

port=$(cd "$(dirname "$0")/../.." && pwd)
repo=$(cd "$(dirname "$0")/.." && pwd)
work=${DROIDLOOM_WORK:-$port/work/droidloom-pkgs}
out=${DROIDLOOM_OUT:-$port/work/build/out/droidloom-rpms}
site=https://denialwm.github.io/droidloom/aarch64
downloads=https://github.com/denialwm/droidloom/releases/download/packages
image=registry.fedoraproject.org/fedora:45
mkdir -p "$work" "$out"
cd "$work"

curl -fsSL -o droidloom.db "$site/droidloom.db"
: > SHA256SUMS
for desc in $(bsdtar -tf droidloom.db | grep '/desc$'); do
	bsdtar -xOf droidloom.db "$desc" |
		awk '/^%FILENAME%/{getline; n=$0} /^%SHA256SUM%/{getline; s=$0} END{print s"  "n}' >> SHA256SUMS
done
while read -r _ file; do
	[ -f "$file" ] || { curl -fL --retry 3 -o "$file.part" "$downloads/$file" && mv "$file.part" "$file"; }
done < SHA256SUMS
sha256sum -c SHA256SUMS

# The SELinux module comes from Droidloom's source at the same release.
version=$(awk '/droidloom-runtime-/{sub(/.*droidloom-runtime-/,""); sub(/-aarch64.*/,""); print}' SHA256SUMS)
curl -fsSL -o droidloom.cil \
	"https://raw.githubusercontent.com/denialwm/droidloom/v$version/packaging/fedora/droidloom.cil"

cp "$repo/packaging/droidloom/make-spec.py" "$work/make-spec.py"
rm -rf "$work/overrides"
if [ -n "${1:-}" ]; then
	cp -a "$1" "$work/overrides"
else
	echo "warning: no patched programs given; Android will not find this tablet's GPU" >&2
fi
podman run --rm -e DROIDLOOM_ONLY="${DROIDLOOM_ONLY:-}" -v "$work:/work:Z" -v "$out:/out:Z" "$image" bash -euo pipefail -c '
	dnf -q -y install rpm-build bsdtar python3 >/dev/null
	cd /work
	for pkg in $(awk "{print \$2}" SHA256SUMS | grep -E "${DROIDLOOM_ONLY:-.}"); do
		python3 -I make-spec.py "/work/$pkg" > /tmp/spec
		rpmbuild -bb --target aarch64 --define "_topdir /tmp/rpm" \
			--define "_rpmdir /out" --define "_build_id_links none" \
			--define "debug_package %{nil}" --define "__os_install_post %{nil}" \
			--define "_binary_payload w19T.zstdio" /tmp/spec >/dev/null
		echo "made $(basename "$pkg")"
	done
'
find "$out" -name "droidloom-*.rpm" -newer SHA256SUMS -printf '%f\n'
