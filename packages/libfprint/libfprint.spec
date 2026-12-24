# Fedora's libfprint 1.94.100 (1.94.100-1.fc45) with the EgisTec EL721
# under-display reader of the Galaxy Tab S9+/S9 Ultra: this port's driver
# (packaging/libfprint) talks to Samsung's signed TrustZone app through the
# Qualcomm TEE; images and templates never leave it.  Epoch 1 so Fedora's
# builds (Epoch 0, without the driver) never replace it.
%global qtee %{_prefix}/lib/gts9p-qtee

Name:           libfprint
Epoch:          1
Version:        1.94.100
Release:        1.gts9p2%{?dist}
Summary:        Toolkit for fingerprint scanner

License:        LGPL-2.1-or-later AND NIST-PD
URL:            http://www.freedesktop.org/wiki/Software/fprint/libfprint
Source0:        https://gitlab.freedesktop.org/libfprint/libfprint/-/archive/v%{version}/libfprint-v%{version}.tar.gz
# The EL721 driver sources and their offline protocol tests.
Source1:        el721-driver.tar
# Platform-subsystem devices and the el721 driver in the build.
Patch0:         0001-el721-platform-driver-fedora.patch

BuildRequires:  meson
BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  openssl-devel
BuildRequires:  pkgconfig(glib-2.0) >= 2.50
BuildRequires:  pkgconfig(gio-2.0) >= 2.44.0
BuildRequires:  pkgconfig(gusb) >= 0.3.0
BuildRequires:  pkgconfig(nss)
BuildRequires:  pkgconfig(pixman-1)
BuildRequires:  gtk-doc
BuildRequires:  libgudev-devel
BuildRequires:  systemd
BuildRequires:  gobject-introspection-devel
BuildRequires:  gts9p-qtee-static

%description
libfprint offers support for consumer fingerprint reader devices.  This
build adds the EgisTec EL721 reader of the Samsung Galaxy Tab S9 series.

%package        devel
Summary:        Development files for %{name}
Requires:       %{name}%{?_isa} = %{epoch}:%{version}-%{release}

%description    devel
The %{name}-devel package contains libraries and header files for
developing applications that use %{name}.

%prep
%autosetup -p1 -n libfprint-v%{version}
tar -xf %{SOURCE1} -C libfprint/drivers
mkdir -p el721-qtee-deps/lib
cp -a %{qtee}/include el721-qtee-deps/
cp %{qtee}/lib64/libqcomtee.a %{qtee}/lib64/libqcbor.a el721-qtee-deps/lib/

%build
%meson -Ddrivers=default -Dinstalled-tests=false
%meson_build

%install
%meson_install

%check
# The EL721 driver's offline protocol and lifecycle tests (no hardware), as
# the Ubuntu build ran them.
cd libfprint/drivers
for t in el721-*-test.c; do
	gcc -std=c11 -Wall -Wextra -Werror $(pkg-config --cflags glib-2.0) \
		-I%{qtee}/include "$t" -o "/tmp/${t%.c}" $(pkg-config --libs glib-2.0)
	"/tmp/${t%.c}"
done
# The driver is in the library.
strings %{buildroot}%{_libdir}/libfprint-2.so.2.* | grep -q el721

%ldconfig_scriptlets

%files
%license COPYING
%doc NEWS THANKS AUTHORS README.md
%{_libdir}/*.so.*
%{_libdir}/girepository-1.0/*.typelib
%{_udevhwdbdir}/60-autosuspend-libfprint-2.hwdb
%{_udevrulesdir}/70-libfprint-2.rules
%{_datadir}/metainfo/org.freedesktop.libfprint.metainfo.xml

%files devel
%doc HACKING.md
%{_includedir}/*
%{_libdir}/*.so
%{_libdir}/pkgconfig/%{name}-2.pc
%{_datadir}/gir-1.0/*.gir
%{_datadir}/gtk-doc/html/libfprint-2/

%changelog
* Thu Dec 24 2026 Galaxy Tab S9+ port - 1:1.94.100-1.gts9p2
- EL721: no optical blob file.  Every session starts an empty blob with
  operation 81, as the driver did in effect before (it sent the file to 82,
  which ignores its input).  Loading a saved blob, as One UI does, made
  enrolment much worse on the tablet.

* Wed Dec 02 2026 Galaxy Tab S9+ port - 1:1.94.100-1.gts9p1
- Fedora's 1.94.100-1 with the EL721 driver; default drivers, no tests
  subpackage.
