# The application-processor side of the SM-X810 fingerprint stack besides
# libfprint: the secure owner (holds the SPCOM/QTEE session for Samsung's
# fingerprint app) and three libraries preloaded into the Android SPU daemons
# the secure service runs under Bionic.  Used by gts9p-device's
# ubuntu-gts9u-fingerprint-secure; the daemons themselves are provisioned at
# boot from the tablet's own partitions.  Also the optical sensor's BDS blob
# (egoptbds.dat, model data), the provisioner's fallback for units without
# one in EFS.
%global debug_package %{nil}
%global qtee %{_prefix}/lib/gts9p-qtee

Name:           gts9p-fingerprint
Version:        1.0
Release:        %{gts9p_release}%{?dist}
Summary:        Galaxy Tab S9+ fingerprint secure owner and SPU daemon shims
License:        MIT
ExclusiveArch:  aarch64
Source0:        gts9p-fingerprint.tar

BuildRequires:  gcc
BuildRequires:  binutils
BuildRequires:  kernel-headers
BuildRequires:  pkgconfig(glib-2.0)
BuildRequires:  gts9p-qtee-static

%description
ubuntu-gts9u-fingerprint-secure-owner, and liblog_capture.so, libvmmem.so and
libhardware_legacy.so for the Bionic SPU daemons of the Galaxy Tab S9+
fingerprint reader.

%prep
%setup -q -c -T
tar -xf %{SOURCE0}

%build
# The daemons run under Bionic: the shims must not need glibc or any other
# library, and import only the symbols checked in %%check.
for pair in android-log-capture.c:liblog_capture.so vmmem-compat.c:libvmmem.so \
		hardware-legacy-compat.c:libhardware_legacy.so; do
	gcc -std=c11 -Wall -Wextra -Werror -O2 -fPIC -shared -nostdlib \
		-fno-stack-protector -fno-builtin -fno-asynchronous-unwind-tables \
		-Wl,-soname,"${pair#*:}" -Wl,--hash-style=both -Wl,-z,relro,-z,now \
		"${pair%%:*}" -o "${pair#*:}"
	strip --strip-unneeded "${pair#*:}"
done
gcc -std=c11 -Wall -Wextra -Werror -Wno-unused-function -O2 \
	el721-secure-owner.c -Iinclude -I%{qtee}/include \
	$(pkg-config --cflags --libs glib-2.0) \
	%{qtee}/lib64/libqcomtee.a %{qtee}/lib64/libqcbor.a \
	-lpthread -o ubuntu-gts9u-fingerprint-secure-owner

%install
install -Dm0755 ubuntu-gts9u-fingerprint-secure-owner %{buildroot}%{_libexecdir}/ubuntu-gts9u-fingerprint-secure-owner
install -d %{buildroot}%{_prefix}/lib/ubuntu-gts9u/fingerprint
install -m0644 liblog_capture.so libvmmem.so libhardware_legacy.so %{buildroot}%{_prefix}/lib/ubuntu-gts9u/fingerprint/
sha256sum -c SHA256SUMS
install -Dm0644 egoptbds.dat %{buildroot}%{_prefix}/lib/firmware/gts9u/fingerprint/egoptbds.dat

%check
# What the validated hand-built shims exported and imported.
check() {
	! readelf -d "$1" | grep -q NEEDED
	test "$(readelf --dyn-syms -W "$1" | awk '$7 != "UND" && $4 == "FUNC" {print $8}' | sort | tr '\n' ' ')" = "$2"
	test "$(readelf --dyn-syms -W "$1" | awk '$7 == "UND" && $8 != "" {print $8}' | sort | tr '\n' ' ')" = "$3"
}
check liblog_capture.so '__android_log_buf_print __android_log_print ' 'vsnprintf write '
check libvmmem.so 'CreateVmMem FindVmByName FreeVmMem ShareDmabuf ' 'write '
check libhardware_legacy.so 'acquire_wake_lock release_wake_lock ' ''

%files
%{_libexecdir}/ubuntu-gts9u-fingerprint-secure-owner
%dir %{_prefix}/lib/ubuntu-gts9u
%{_prefix}/lib/ubuntu-gts9u/fingerprint/
%dir %{_prefix}/lib/firmware/gts9u
%dir %{_prefix}/lib/firmware/gts9u/fingerprint
%{_prefix}/lib/firmware/gts9u/fingerprint/egoptbds.dat

%changelog
* Tue Dec 22 2026 Galaxy Tab S9+ port - 1.0
- egoptbds.dat (an SM-X810's optical BDS blob) as the provisioning fallback.

* Wed Dec 02 2026 Galaxy Tab S9+ port - 1.0
- The secure owner and the SPU daemon shims, from the Ubuntu port's builds.
