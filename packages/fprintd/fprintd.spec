# Fedora's fprintd 1.94.5 (1.94.5-6.fc45) with the Ubuntu port's two patches:
# the VerifyFingerMatched signal Galaxy Companion uses, and pam_fprintd
# ignoring the gdm-password service.  Built against this port's libfprint
# (EL721).  Epoch 1 so Fedora's builds never replace it.
Name:		fprintd
Epoch:		1
Version:	1.94.5
Release:	6.gts9p2%{?dist}
Summary:	D-Bus service for Fingerprint reader access

License:	GPL-2.0-or-later AND GFDL-1.1-or-later
Source0:	https://gitlab.freedesktop.org/libfprint/fprintd/-/archive/v%{version}/fprintd-v%{version}.tar.gz
Url:		http://www.freedesktop.org/wiki/Software/fprint/fprintd
# VerifyFingerMatched(s finger_name), to the claiming client only.
Patch0:		0001-matched-finger-signal.patch
Patch1:		0002-gdm-password-bypass-fingerprint-fedora.patch
Patch2:		0003-close-device-left-open-over-suspend.patch

BuildRequires:	meson
BuildRequires:	gcc
BuildRequires:	gcc-c++
BuildRequires:	pam-devel
BuildRequires:	libfprint-devel >= 1:1.94.100
BuildRequires:	polkit-devel
BuildRequires:	gettext
BuildRequires:	perl-podlators
BuildRequires:	pkgconfig(libsystemd)
BuildRequires:	pkgconfig(systemd)
Requires:	libfprint%{?_isa} >= 1:1.94.100

%description
D-Bus service to access fingerprint readers.

%package pam
Summary:	PAM module for fingerprint authentication
Requires:	%{name} = %{epoch}:%{version}-%{release}
Provides:	pam_fprint = %{version}-%{release}
Obsoletes:	pam_fprint < 0.2-3
Requires(postun): authselect >= 0.3
License:	GPL-2.0-or-later

%description pam
PAM module that uses the fprintd D-Bus service for fingerprint
authentication.

%prep
%autosetup -p1 -n %{name}-v%{version}

%build
%meson -Dgtk_doc=false -Dpam=true -Dpam_modules_dir=%{_libdir}/security
%meson_build

%install
%meson_install
mkdir -p $RPM_BUILD_ROOT/%{_localstatedir}/lib/fprint
# The D-Bus interface descriptions belong to Fedora's -devel (docs only).
rm -rf $RPM_BUILD_ROOT/%{_datadir}/dbus-1/interfaces

%find_lang %{name}

%postun pam
if [ $1 -eq 0 ]; then
  /bin/authselect disable-feature with-fingerprint || :
fi

%files -f %{name}.lang
%doc README COPYING AUTHORS TODO
%{_bindir}/fprintd-*
%{_libexecdir}/fprintd
%{_sysconfdir}/fprintd.conf
%{_datadir}/dbus-1/system.d/net.reactivated.Fprint.conf
%{_datadir}/dbus-1/system-services/net.reactivated.Fprint.service
%{_unitdir}/fprintd.service
%{_datadir}/polkit-1/actions/net.reactivated.fprint.device.policy
%attr(0700, -, -) %{_localstatedir}/lib/fprint
%{_mandir}/man1/fprintd.1.gz

%files pam
%doc pam/README
%{_libdir}/security/pam_fprintd.so
%{_mandir}/man8/pam_fprintd.8.gz

%changelog
* Tue Dec 15 2026 Galaxy Tab S9+ port - 1:1.94.5-6.gts9p2
- Close a device left open over suspend (lock screen lost the reader after
  a wake followed by another sleep).

* Wed Dec 02 2026 Galaxy Tab S9+ port - 1:1.94.5-6.gts9p1
- Fedora's 1.94.5-6 with the matched-finger signal and the gdm-password
  PAM bypass; no -devel (docs) subpackage.
