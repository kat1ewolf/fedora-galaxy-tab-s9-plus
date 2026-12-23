# Device files for the Galaxy Tab S9+ Wi-Fi (SM-X810): services, helpers,
# udev rules, ALSA/WirePlumber configuration and the S9+ defaults.  Source:
# packaging/ubuntu-gts9u-device and packaging/gts9p in this repository, staged
# by scripts/gts9p/stage-device-tree.sh (packages/gts9p-device/prepare).
%global debug_package %{nil}

Name:           gts9p-device
Version:        1.0
Release:        %{gts9p_release}%{?dist}
Summary:        Galaxy Tab S9+ Wi-Fi (SM-X810) device support
License:        MIT
BuildArch:      noarch
Source0:        gts9p-device.tar

BuildRequires:  systemd-rpm-macros
Requires:       systemd
Requires:       util-linux
Requires:       e2fsprogs
# dmsetup: logical partitions that One UI split over several extents of super
Requires:       device-mapper
Requires:       alsa-ucm
Requires:       colord
Requires:       qrtr
Requires:       pd-mapper
# hciconfig, for ubuntu-gts9u-bluetooth-address
Requires:       bluez
# gts9p-wifi-sleep sets the WoWLAN triggers
Requires:       iw
# The charging screen for the charger boot.
Requires:       gts9p-charger
# GPS through the modem DSP (docs/gps.md).
Requires:       gts9p-gnss
# gts9p-braun (the cameras for Droidloom): PipeWire's GStreamer source,
# videocrop/jpegenc, and GLib/GIO from Python.
Requires:       pipewire-gstreamer
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good
Requires:       python3-gobject
Requires:       bluez-deprecated
# The sensor stack (packages/libssc, hexagonrpc, iio-sensor-proxy): Fedora's
# own iio-sensor-proxy has no SSC support.
Requires:       libssc
Requires:       hexagonrpc
Requires:       iio-sensor-proxy >= 1:3.9
# The fingerprint stack (packages/libfprint, fprintd, gts9p-fingerprint)
Requires:       libfprint >= 1:1.94.100
Requires:       fprintd >= 1:1.94.5
Requires:       fprintd-pam >= 1:1.94.5
Requires:       gts9p-fingerprint
# Gts9uPresented, for the fingerprint overlay extension
Requires:       gts9p-presented-bridge
Requires:       dconf
# The port's MTP file access (gts9p-mtp) and its touch extension
Requires:       umtprd
Requires:       gnome-shell-extension-touchup
# gts9p-boot-logo: the bootloader's logo to a PNG
Requires:       python3-gobject-base
Requires:       gdk-pixbuf2
# The SELinux module for the confined daemons above (fprintd, iio-sensor-proxy)
Requires:       gts9p-selinux
# The camera stack (packages/libcamera, pipewire-plugin-libcamera,
# v4l2-relayd); v4l2loopback is in gts9p-kernel.
Requires:       libcamera >= 1:0.7.2
Requires:       libcamera-ipa >= 1:0.7.2
Requires:       pipewire-plugin-libcamera >= 1:1.6.12
Requires:       v4l2-relayd
# The speaker tuning graph (/usr/share/gts9p-audio/speakers.conf)
Requires:       pipewire-module-filter-chain-lv2
Requires:       lsp-plugins-lv2
Requires:       lv2-bankstown
# pw-cli: Galaxy Companion's equalizer changes the running graph with it
Requires:       pipewire-utils
# The fingerprint and other GTK helpers
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita

%description
Services, helpers and configuration that make Fedora run on the Samsung
Galaxy Tab S9+ Wi-Fi (SM-X810): panel cold-boot recovery, ADSP and audio,
power key, sleep, Bluetooth and Wi-Fi addresses, battery and RTC helpers,
and dnf's exclusion of Fedora's kernel and firmware.

%prep
%setup -q -c -T
tar -xf %{SOURCE0}

%install
mkdir -p %{buildroot}
cp -a . %{buildroot}/
mkdir -p %{buildroot}%{_sharedstatedir}/gts9p-device
# Files and links are ours; of the directories, only the port's own.
(
	cd %{buildroot}
	find . \( -type f -o -type l \) | sed 's|^\.||' | sort | while read -r f; do
		case "$f" in
			/etc/*) echo "%%config(noreplace) \"$f\"" ;;
			*) echo "\"$f\"" ;;
		esac
	done
	find . -mindepth 1 -type d \( -name '*gts9*' -o -name '*galaxy*' \) | sed 's|^\.||' | sort |
		sed 's|^\(.*\)$|%%dir "\1"|'
) > %{_builddir}/gts9p-device.files

%post
# Apply the presets to each unit once: on first installation every unit, on
# an upgrade only units the presets did not list before, so a unit the owner
# disabled stays disabled.  (An image build applies all presets anyway.)
state=%{_sharedstatedir}/gts9p-device
mkdir -p "$state"
for scope in system user; do
	list=$state/preset-applied-$scope
	touch "$list"
	new=$(sed -n 's/^enable //p' %{_prefix}/lib/systemd/$scope-preset/80-gts9p.preset |
		grep -vxF -f "$list" || :)
	[ -n "$new" ] || continue
	if [ $scope = system ]; then
		systemctl --no-reload preset $new >/dev/null 2>&1 || :
	else
		systemctl --no-reload --global preset $new >/dev/null 2>&1 || :
	fi
	printf '%s\n' $new >> "$list"
done
# Fingerprint login, as Ubuntu has it once fprintd is installed: authselect's
# with-fingerprint adds pam_fprintd and sets the (locked) GNOME key
# org.gnome.login-screen enable-fingerprint-authentication, without which
# Settings shows no fingerprint row.  Once, so the owner can turn it off.
if [ ! -e "$state/authselect-fingerprint" ] && command -v authselect >/dev/null &&
		authselect current >/dev/null 2>&1; then
	authselect enable-feature with-fingerprint >/dev/null 2>&1 || :
	touch "$state/authselect-fingerprint"
fi

%posttrans
# GDM's vendor keyfiles (/etc/dconf/db/gdm.d).
dconf update >/dev/null 2>&1 || :
# The boot splash logo, read from this tablet's own bootloader (Plymouth's
# bgrt-fallback.png links to it).  Not in an image build: no abl there, the
# service does it at the first boot.
[ -e %{_sharedstatedir}/plymouth/gts9p-boot-logo.png ] || [ ! -e /dev/disk/by-partlabel/abl ] ||
	%{_libexecdir}/gts9p-boot-logo >/dev/null 2>&1 || :

%files -f %{_builddir}/gts9p-device.files
%dir %{_sharedstatedir}/gts9p-device
%ghost %{_sharedstatedir}/gts9p-device/preset-applied-system
%ghost %{_sharedstatedir}/gts9p-device/preset-applied-user
%ghost %{_sharedstatedir}/gts9p-device/authselect-fingerprint
%ghost %{_sharedstatedir}/plymouth/gts9p-boot-logo.png

%changelog
* Tue Dec 01 2026 Galaxy Tab S9+ port - 1.0
- First RPM of the SM-X810 device files (phase 2 of docs/fedora-plan.md).
