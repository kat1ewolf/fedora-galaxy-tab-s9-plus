# TouchUp: touch gestures, an Android-style navigation bar and a better
# on-screen keyboard for GNOME Shell.  A system extension of the port, on by
# default (the gts9p-device schema override; Galaxy Companion enables it once
# for existing users and lists it on its GNOME page).  Upstream's own release
# zip, installed as is apart from the patches below.
%global uuid touchup@mityax

Name:           gnome-shell-extension-touchup
Version:        1.7.2
Release:        2.gts9p%{?dist}
Summary:        Touch-friendly GNOME Shell: gestures, navigation bar, keyboard
License:        GPL-3.0-or-later
URL:            https://github.com/mityax/gnome-extension-touchup
Source0:        %{url}/releases/download/v%{version}/touchupmityax.v%{version}.shell-extension.zip
# Release the accelerometer while the display is off (the floating rotate
# button kept it streaming behind a dark display, ~30 ADSP wakeups a second).
Patch0:         touchup-release-accel-display-off.patch
BuildArch:      noarch

BuildRequires:  unzip
Requires:       gnome-shell >= 49

%description
TouchUp enhances GNOME on touch devices: a navigation bar with gestures or
buttons, touch gestures for notifications, the panel and the overview, on-screen
keyboard improvements, a floating rotate button and double tap to sleep.

%prep
%setup -q -c -T
unzip -q %{SOURCE0}
%patch -P0 -p1

%build

%install
mkdir -p %{buildroot}%{_datadir}/gnome-shell/extensions/%{uuid}
cp -a . %{buildroot}%{_datadir}/gnome-shell/extensions/%{uuid}/
# The schema is installed system-wide (compiled by glib's file trigger); an
# extension schemas/ folder without gschemas.compiled would make GNOME Shell
# fail to load its settings, so the copy in the extension goes.
rm -rf %{buildroot}%{_datadir}/gnome-shell/extensions/%{uuid}/schemas
install -Dm0644 schemas/org.gnome.shell.extensions.touchup.gschema.xml \
	%{buildroot}%{_datadir}/glib-2.0/schemas/org.gnome.shell.extensions.touchup.gschema.xml

%files
%license LICENSE.md
%{_datadir}/gnome-shell/extensions/%{uuid}/
%{_datadir}/glib-2.0/schemas/org.gnome.shell.extensions.touchup.gschema.xml

%changelog
* Wed Dec 23 2026 Galaxy Tab S9+ port - 1.7.2-2.gts9p
- Release the accelerometer while the display is off.

* Mon Dec 14 2026 Galaxy Tab S9+ port - 1.7.2-1.gts9p
- First package: TouchUp 1.7.2 as a system extension.
