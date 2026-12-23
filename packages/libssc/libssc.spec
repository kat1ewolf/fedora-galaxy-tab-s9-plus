# Client for the Qualcomm Sensor Core (SSC): the SM-X810's motion and light
# sensors live in the ADSP, reached over QMI, not as IIO devices.  Not in
# Fedora.  Patches from packaging/sensors (the Ubuntu port's two, and two
# gyroscope fixes that drop out at the next libssc release).
Name:           libssc
Version:        0.4.4
Release:        2.gts9p%{?dist}
Summary:        Client library for the Qualcomm Sensor Core
License:        GPL-3.0-or-later
URL:            https://codeberg.org/DylanVanAssche/libssc
Source0:        %{url}/archive/v%{version}.tar.gz#/%{name}-%{version}.tar.gz
# Upstream's synchronous wait spins on the main context instead of waiting.
Patch0:         fix-ssc-sync-wait-busy-loop.patch
# Samsung firmware names its light sensor stream auto_brightness.
Patch1:         use-samsung-auto-brightness.patch
# ssccli printed the gyroscope's rad/s as "m/s": upstream 3e1c797, after 0.4.4.
Patch2:         libssc-cli-correct-gyroscope-unit.patch
# --sensor's help lists 'gyroscope'; the proto comment says rad/s.  Sent
# upstream as a follow-up to 3e1c797.
Patch3:         libssc-list-gyroscope-document-rad-s.patch

BuildRequires:  gcc
BuildRequires:  meson
BuildRequires:  pkgconfig(glib-2.0)
BuildRequires:  pkgconfig(qmi-glib)
BuildRequires:  pkgconfig(qrtr-glib)
BuildRequires:  pkgconfig(libprotobuf-c)
BuildRequires:  protobuf-c-compiler
BuildRequires:  protobuf-compiler
BuildRequires:  python3-devel
BuildRequires:  python3-protobuf

%description
libssc talks to the Qualcomm Sensor Core in the ADSP over QMI and exposes its
accelerometer, gyroscope, magnetometer, compass, light and proximity
sensors.  Includes the ssccli command-line client.

%package devel
Summary:        Development files for libssc
Requires:       %{name}%{?_isa} = %{version}-%{release}

%description devel
Headers and pkg-config file for libssc.

%package tests
Summary:        Mock SSC server for libssc's tests
Requires:       %{name}%{?_isa} = %{version}-%{release}
Requires:       python3-protobuf

%description tests
The Python mock of the Sensor Core used by libssc's installed tests.

%prep
%autosetup -n libssc -p1

%build
%meson
%meson_build

%install
%meson_install
# protoc emits a top-level import for a module installed in the same package;
# Python 3.14 and later import the package with only its parent on sys.path.
sed -i 's/^import ssc_common_pb2 as /from . import ssc_common_pb2 as /' \
	%{buildroot}%{python3_sitelib}/ssc_server/ssc_sensor_suid_pb2.py

%files
%license LICENSE
%{_bindir}/ssccli
%{_libdir}/libssc.so.2*

%files devel
%{_includedir}/libssc/
%{_libdir}/libssc.so
%{_libdir}/pkgconfig/libssc.pc

%files tests
%{python3_sitelib}/ssc_server/
%{_libexecdir}/installed-tests/libssc/

%changelog
* Wed Dec 23 2026 Galaxy Tab S9+ port - 0.4.4-2.gts9p
- Upstream 3e1c797: ssccli prints the gyroscope in rad/s (it said m/s).
- libssc-list-gyroscope-document-rad-s.patch (sent upstream): --sensor's
  help lists 'gyroscope'; the proto comment says rad/s.

* Tue Dec 01 2026 Galaxy Tab S9+ port - 0.4.4-1.gts9p
- Packaged for the SM-X810 Fedora port with the Ubuntu port's patches.
