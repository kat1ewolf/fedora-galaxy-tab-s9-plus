#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
#
# Rebuild Droidloom's host programs that need this port's patches
# (packaging/droidloom/patches), from Droidloom's source at the release the
# converted RPMs carry.  Runs on an aarch64 Fedora machine (the tablet) in a
# Fedora 45 podman container; the toolchain is the one Droidloom pins.
#
#   packaging/droidloom/build-host-programs.sh v0.1.0-63 OUTDIR
#
# OUTDIR receives the programs, laid out as they are installed
# (usr/bin/..., usr/lib/droidloom/droidloom-package-helper); make-spec.py
# puts them over the packaged ones.
set -euo pipefail
tag=$1
out=$(realpath -m "$2")
here=$(cd "$(dirname "$0")" && pwd)
[ "$(uname -m)" = aarch64 ] || { echo "run this on aarch64" >&2; exit 1; }
work=$(mktemp -d /var/tmp/droidloom-build.XXXXXX)
trap 'rm -rf "$work"' EXIT
git clone -q --depth 1 --branch "$tag" https://github.com/denialwm/droidloom.git "$work/src"
for patch in "$here"/patches/*.patch; do
	git -C "$work/src" apply "$patch"
done
mkdir -p "$out" "$HOME/.cache/droidloom-cargo"
podman run --rm -v "$work/src:/src:Z" -v "$out:/out:Z" \
	-v "$HOME/.cache/droidloom-cargo:/cargo:Z" -e CARGO_HOME=/cargo -e RUSTUP_HOME=/cargo/rustup \
	registry.fedoraproject.org/fedora:45 bash -euo pipefail -c '
	dnf -q -y install gcc pkgconf-pkg-config rustup libdrm-devel mesa-libgbm-devel \
		wayland-devel libxkbcommon-devel pipewire-devel clang-devel >/dev/null
	[ -x /cargo/bin/cargo ] || rustup-init -y -q --no-modify-path --profile minimal --default-toolchain none
	export PATH=/cargo/bin:$PATH
	cd /src
	cargo build --locked --release -p droidloom-supervisor -p droidloom-package-support \
		-p droidloom-applications
	cargo test --locked --release -p droidloom-supervisor --lib -- host_gpu identity
	install -Dm755 -t /out/usr/bin target/release/droidloomd target/release/droidloomctl \
		target/release/droidloom-supervisor target/release/droidloom-applications
	install -Dm755 target/release/droidloom-package-helper /out/usr/lib/droidloom/droidloom-package-helper
'
find "$out" -type f
