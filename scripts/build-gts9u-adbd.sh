#!/bin/bash
# Build gts9u-adbd: Ubuntu's adbd with its authorization restored
# (packaging/adbd/README.md), plus the archive's runtime libraries it needs.
#
# Runs as root: the arm64 build chroot is created and entered with chroot(8),
# under qemu-user binfmt on an x86 host.  The chroot is its own
# ($base/buildroot-adbd), so adbd's build dependencies never reach the
# libfprint chroot.
#
# Output in $out (default $base/out/packages):
#   gts9u-adbd_<version>_arm64.deb       the daemon, /usr/libexec/gts9u-adbd/adbd
#   adbd-runtime/*.deb                    unmodified archive libraries
#   gts9u-adbd.SHA256SUMS
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
base=${UBUNTU_WORKDIR:-/root/ubuntu-gts9u}
buildroot=${BUILDROOT_DIR:-$base/buildroot-adbd}
out=${DEB_OUT_DIR:-$base/out/packages}
suite=${UBUNTU_SUITE:-resolute}
mirror=${UBUNTU_MIRROR:-http://ports.ubuntu.com/ubuntu-ports}
[ "$suite" = resolute ] || { echo "gts9u-adbd is pinned to resolute's source" >&2; exit 2; }

# The exact archive source (resolute universe), verified by hash.
src_name=android-platform-tools
src_version=34.0.5-12build1
src_files="android-platform-tools_34.0.5-12build1.dsc 3c4ff7ae2087f7e93cbefdf05f07a738a0ae48ca976995d37d3935b7073be454
android-platform-tools_34.0.5.orig.tar.xz 4893f6a85b205f1df2c35cde5d6ca3bedd5e9f19afdb3b5ac781e647aa2243f4
android-platform-tools_34.0.5-12build1.debian.tar.xz b6e320190108117bb801432fd001f5a306b0cbbfe21259e6cf58e6353eee782f"
pool=$mirror/pool/universe/a/$src_name
# Its own package name, so the version only has to say which source and
# which revision of packaging/adbd it is.  Raise gts9uN when that changes.
package_version=${GTS9U_ADBD_VERSION:-$src_version+gts9u2}
# adbd's runtime libraries that the S9+ base rootfs lacks (archive adbd's
# Depends, less what the base already has).
runtime_packages='android-libbase android-libcutils android-liblog android-libboringssl libprotobuf32t64'

[ "$(id -u)" = 0 ] || { echo 'run as root (chroot)' >&2; exit 1; }
command -v debootstrap >/dev/null || { echo 'debootstrap is needed' >&2; exit 1; }
mkdir -p "$out" "$base/cache/gts9u-adbd"

mounted=0
mount_pseudo() {
	[ "$mounted" = 1 ] && return
	mount --bind /dev "$buildroot/dev"
	mkdir -p "$buildroot/dev/pts"
	mount -t devpts devpts "$buildroot/dev/pts" 2>/dev/null || true
	mount -t proc proc "$buildroot/proc"
	mount -t sysfs sys "$buildroot/sys"
	mounted=1
}
umount_pseudo() {
	[ "$mounted" = 0 ] && return
	umount -l "$buildroot/sys" 2>/dev/null || true
	umount -l "$buildroot/proc" 2>/dev/null || true
	umount -l "$buildroot/dev/pts" 2>/dev/null || true
	umount -l "$buildroot/dev" 2>/dev/null || true
	mounted=0
}
trap umount_pseudo EXIT
run() { mount_pseudo; chroot "$buildroot" /bin/bash -euo pipefail -c "$1"; }
step() { printf '\n########## %s\n' "$1"; }

step 'pinned source'
cache=$base/cache/gts9u-adbd
while read -r file sum; do
	[ -f "$cache/$file" ] || curl -fsS -m 600 -o "$cache/$file.part" "$pool/$file"
	[ -f "$cache/$file.part" ] && mv "$cache/$file.part" "$cache/$file"
	echo "$sum  $cache/$file" | sha256sum -c --quiet || { rm -f "$cache/$file"; exit 1; }
done <<< "$src_files"

step 'arm64 build chroot'
if [ -d "$buildroot/debootstrap" ]; then
	case "$buildroot" in
		"$base"/*) echo "removing the incomplete chroot $buildroot"; rm -rf -- "$buildroot" ;;
		*) echo "incomplete chroot at $buildroot; remove it by hand" >&2; exit 1 ;;
	esac
fi
if [ ! -d "$buildroot/usr/bin" ]; then
	# Same host workaround as build-libfprint-el721.sh: without dpkg,
	# debootstrap needs an "arch" file to know the host architecture.
	if ! command -v dpkg >/dev/null; then
		debootstrap_dir=$base/build/debootstrap-scripts-adbd
		rm -rf -- "$debootstrap_dir"
		mkdir -p "$debootstrap_dir"
		cp -a "${DEBOOTSTRAP_DIR:-/usr/share/debootstrap}/." "$debootstrap_dir/"
		case $(uname -m) in
			x86_64) echo amd64 ;;
			aarch64) echo arm64 ;;
			*) echo "unsupported build host $(uname -m)" >&2; exit 1 ;;
		esac > "$debootstrap_dir/arch"
		export DEBOOTSTRAP_DIR=$debootstrap_dir
	fi
	debootstrap --arch=arm64 --variant=minbase \
		--components=main,restricted,universe,multiverse \
		"$suite" "$buildroot" "$mirror"
	printf 'deb %s %s main restricted universe multiverse\ndeb %s %s-updates main restricted universe multiverse\n' \
		"$mirror" "$suite" "$mirror" "$suite" > "$buildroot/etc/apt/sources.list"
fi
rm -f "$buildroot/etc/resolv.conf"
cp /etc/resolv.conf "$buildroot/etc/resolv.conf"

step 'build dependencies'
work=$buildroot/tmp/gts9u-adbd
rm -rf -- "$work"
mkdir -p "$work/patches"
while read -r file _; do cp -- "$cache/$file" "$work/"; done <<< "$src_files"
cp -- "$repo"/packaging/adbd/patches/*.patch "$work/patches/"
run "export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends dpkg-dev quilt fakeroot >/dev/null
cd /tmp/gts9u-adbd
apt-get build-dep -y -qq --no-install-recommends ./${src_name}_$src_version.dsc >/dev/null"

step 'source with authorization restored'
run "cd /tmp/gts9u-adbd
dpkg-source --skip-patches -x android-platform-tools_$src_version.dsc src >/dev/null
cd src
grep -qx 'adbd/adbd-don-t-require-authorization-on-Linux.patch' debian/patches/series
sed -i '\\#^adbd/adbd-don-t-require-authorization-on-Linux.patch\$#d' debian/patches/series
mkdir -p debian/patches/gts9u
cp /tmp/gts9u-adbd/patches/*.patch debian/patches/gts9u/
for p in /tmp/gts9u-adbd/patches/*.patch; do echo \"gts9u/\$(basename \"\$p\")\" >> debian/patches/series; done
QUILT_PATCHES=debian/patches quilt push -a -q >/dev/null
! grep -q 'auth_required = false' packages/modules/adb/daemon/main.cpp
grep -q ADBD_AUTH_SOCKET frameworks/native/libs/adbd_auth/adbd_auth.cpp"

step 'build adbd'
# Only the daemon and the libraries it links; the rest of the source
# package (adb, fastboot, simg tools) is not needed.
# The package's configure step creates debian/out and generates the protobuf
# sources (protoc) that libadb compiles; the s/adbd target assumes both.
run "cd /tmp/gts9u-adbd/src
export LC_ALL=C.UTF-8
debian/rules override_dh_auto_configure-arch >/tmp/gts9u-adbd/configure.log 2>&1 \\
  || { tail -40 /tmp/gts9u-adbd/configure.log; exit 1; }
ls packages/modules/adb/proto/adb_known_hosts.pb.cc >/dev/null
DEB_BUILD_OPTIONS='parallel=$(nproc) nocheck' fakeroot debian/rules s/adbd >/tmp/gts9u-adbd/build.log 2>&1 \
  || { tail -60 /tmp/gts9u-adbd/build.log; exit 1; }
LD_LIBRARY_PATH=debian/out/system debian/out/system/adbd --version"

step 'package gts9u-adbd'
run "cd /tmp/gts9u-adbd
rm -rf pkg && mkdir -p pkg/DEBIAN pkg/usr/libexec/gts9u-adbd pkg/usr/share/doc/gts9u-adbd
install -m 0755 src/debian/out/system/adbd pkg/usr/libexec/gts9u-adbd/adbd
strip --strip-unneeded pkg/usr/libexec/gts9u-adbd/adbd
readelf -d pkg/usr/libexec/gts9u-adbd/adbd | grep -q 'RUNPATH.*/usr/lib/aarch64-linux-gnu/android'
cp src/debian/copyright pkg/usr/share/doc/gts9u-adbd/copyright
cp patches/*.patch pkg/usr/share/doc/gts9u-adbd/
printf 'Built from %s %s (resolute) without adbd-don-t-require-authorization-on-Linux.patch\n' '$src_name' '$src_version' \
  > pkg/usr/share/doc/gts9u-adbd/README.gts9u
cat > pkg/DEBIAN/control <<CONTROL
Package: gts9u-adbd
Source: $src_name
Version: $package_version
Architecture: arm64
Maintainer: Galaxy Tab S9 Ubuntu port
Installed-Size: \$(du -sk pkg/usr | cut -f1)
Depends: android-libbase (>= 34.0.5), android-libboringssl (>= 14.0.0+r45), android-libcutils (= 1:$src_version), android-liblog (>= 34.0.5), libbrotli1 (>= 0.6.0), libc6 (>= 2.38), libgcc-s1 (>= 3.0), liblz4-1 (>= 0.0~r127), libprotobuf32t64 (>= 3.21.12), libstdc++6 (>= 13.1), libsystemd0, libzstd1 (>= 1.5.5)
Conflicts: adbd
Section: utils
Priority: optional
Description: Android Debug Bridge daemon with authorization
 Ubuntu's adbd, rebuilt with RSA authorization restored and its framework
 socket and approved keys taken from the environment.  Installs only the
 daemon; Galaxy Companion's Developer settings start and stop it.
CONTROL
dpkg-deb --root-owner-group --build pkg gts9u-adbd_${package_version}_arm64.deb >/dev/null
dpkg-deb --info gts9u-adbd_${package_version}_arm64.deb | sed -n '/Package:/,/Depends:/p'
mkdir -p runtime && cd runtime && rm -f ./*.deb
apt-get download $runtime_packages >/dev/null
ls"

step 'output'
rm -rf -- "$out/adbd-runtime"
mkdir -p "$out/adbd-runtime"
cp -- "$work/gts9u-adbd_${package_version}_arm64.deb" "$out/"
cp -- "$work"/runtime/*.deb "$out/adbd-runtime/"
( cd "$out" && sha256sum "gts9u-adbd_${package_version}_arm64.deb" adbd-runtime/*.deb > gts9u-adbd.SHA256SUMS )
cat "$out/gts9u-adbd.SHA256SUMS"
