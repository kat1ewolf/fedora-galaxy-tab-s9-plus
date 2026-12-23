# Galaxy Companion, the GNOME settings application for Samsung Galaxy devices
# on mainline Linux, from the external/galaxy-companion submodule.  Same
# version (with its epoch) as its Debian package.
%global debug_package %{nil}

Name:           galaxy-companion
Epoch:          %{gc_epoch}
Version:        %{gc_version}
Release:        %{gc_release}%{?dist}
Summary:        GNOME companion for Samsung Galaxy devices on mainline Linux
License:        MIT
URL:            https://github.com/kat1ewolf/galaxy-companion
BuildArch:      noarch
Source0:        galaxy-companion.tar

BuildRequires:  systemd-rpm-macros
BuildRequires:  python3-devel
Requires:       python3
Requires:       python3-markdown-it-py
Requires:       python3-dbus
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       dconf
# Desktop integrations and the generic fingerprint overlay (docs/dbus-api.md):
# none is needed for the app itself.
Recommends:     gnome-shell
Recommends:     gtk4-layer-shell
Recommends:     python3-cairo
Requires:       util-linux
Requires:       polkit
Requires:       ca-certificates
Recommends:     fprintd

%description
S Pen status, remote modes and air actions, keyboard cover keys, haptics,
fingerprint enrolment, dual boot and the battery and sensor pages for Samsung
Galaxy phones and tablets running a mainline kernel.  Each page appears only
when the device has the hardware behind it.

%prep
%setup -q -c -T
tar -xf %{SOURCE0}

%build

%install
mkdir -p %{buildroot}
cp -a usr %{buildroot}/
install -Dm644 usr/share/galaxy-companion/gnome-mimeapps.list %{buildroot}%{_sysconfdir}/xdg/gnome-mimeapps.list
%py_byte_compile %{python3} %{buildroot}/usr/lib/galaxy-companion

%post
%systemd_post galaxy-companion-boot-capture.service galaxy-companion-charge-limit.service galaxy-companion-spen-pairing.service galaxy-companion-keyboard-feedback.service
%systemd_user_post galaxy-companion-haptics-enable.service galaxy-companion-update-check.timer
if [ -e /dev/uinput ]; then
	udevadm trigger --action=change --name-match=uinput >/dev/null 2>&1 || :
	udevadm trigger --action=change --subsystem-match=i2c >/dev/null 2>&1 || :
fi

%preun
%systemd_preun galaxy-companion-boot-capture.service galaxy-companion-charge-limit.service galaxy-companion-spen-pairing.service galaxy-companion-keyboard-feedback.service
%systemd_user_preun galaxy-companion-haptics-enable.service galaxy-companion-update-check.timer

%postun
%systemd_postun_with_restart galaxy-companion-charge-limit.service galaxy-companion-spen-pairing.service

%files
%{_bindir}/galaxy-companion
%{_bindir}/gts9u-update
/usr/lib/galaxy-companion/
%{_libexecdir}/galaxy-companion*
%{_unitdir}/galaxy-companion-*.service
%{_userunitdir}/galaxy-companion-*
%{_userunitdir}/graphical-session.target.d/50-galaxy-companion-adb-agent.conf
%{_userunitdir}/graphical-session.target.d/50-galaxy-companion-idle-refresh.conf
%{_udevrulesdir}/7*-galaxy-companion-*.rules
%{_datadir}/applications/io.github.agcarbajo.GalaxyCompanion.desktop
%{_datadir}/applications/io.github.agcarbajo.GalaxyCompanion.InstallApk.desktop
%config(noreplace) %{_sysconfdir}/xdg/gnome-mimeapps.list
%{_datadir}/dbus-1/services/io.github.agcarbajo.GalaxyCompanion*.service
%{_datadir}/dbus-1/system-services/io.github.agcarbajo.GalaxyCompanion*.service
%{_datadir}/dbus-1/system.d/io.github.agcarbajo.GalaxyCompanion*.conf
%{_datadir}/icons/hicolor/*/*/*galaxy*companion*.svg
%{_datadir}/icons/hicolor/*/*/io.github.agcarbajo.GalaxyCompanion*.svg
%{_datadir}/metainfo/io.github.agcarbajo.GalaxyCompanion.metainfo.xml
%{_datadir}/polkit-1/actions/io.github.agcarbajo.GalaxyCompanion.*.policy
%{_datadir}/glib-2.0/schemas/io.github.agcarbajo.GalaxyCompanion*.xml
%{_datadir}/gnome-shell/extensions/*@agcarbajo*/
%{_datadir}/galaxy-companion/

%changelog
* Wed Dec 02 2026 Galaxy Tab S9+ port
- First RPM of Galaxy Companion (phase 4 of docs/fedora-plan.md).
