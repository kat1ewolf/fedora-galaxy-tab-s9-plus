# adbd for the Galaxy Tab S9+ port on Fedora: the daemon built from Ubuntu's
# android-platform-tools with RSA authorization kept (packaging/adbd,
# scripts/build-gts9u-adbd.sh), with the Ubuntu libraries it needs that Fedora
# does not have (Android's libbase, libcutils and liblog, BoringSSL, protobuf
# 3.21) in its own directory.  The service, gadget setup and launcher are in
# gts9p-device (gts9u-adbd@.service); Galaxy Companion turns it on and off.
%global debug_package %{nil}
%global __strip /bin/true
%global privlib %{_libexecdir}/gts9u-adbd/lib
# The bundled libraries are private: nothing else may resolve against them.
%global __provides_exclude_from ^%{privlib}/.*$
%global __requires_exclude ^(libbase|libcutils|liblog|libcrypto|libssl)\\.so\\.0.*$|^libprotobuf\\.so\\.32.*$

Name:           gts9p-adbd
Version:        %{adbd_version}
Release:        2.gts9p%{?dist}
Summary:        Android Debug Bridge daemon for the Galaxy Tab S9+ port
License:        Apache-2.0 AND BSD-3-Clause AND ISC AND OpenSSL
ExclusiveArch:  aarch64
Source0:        gts9p-adbd-sources.tar

BuildRequires:  bsdtar
BuildRequires:  patchelf

%description
adbd from Ubuntu's android-platform-tools, rebuilt so that it still asks
before trusting a computer, with the Ubuntu runtime libraries it needs.  Off
until debugging is turned on in Galaxy Companion's Developer settings.

%prep
%setup -q -c -T
tar -xf %{SOURCE0}
mkdir root
for deb in gts9u-adbd.deb runtime/*.deb; do
	bsdtar -xOf "$deb" 'data.tar*' | bsdtar -xf - -C root
done

%install
install -D -m 0755 root/usr/libexec/gts9u-adbd/adbd %{buildroot}%{_libexecdir}/gts9u-adbd/adbd
mkdir -p %{buildroot}%{privlib}
for lib in libbase.so.0 libcutils.so.0 liblog.so.0 libcrypto.so.0 libssl.so.0 libprotobuf.so.32; do
	src=$(find root/usr/lib -name "$lib*" \( -type f -o -type l \) | head -1)
	test -n "$src"
	install -m 0755 "$(readlink -f "$src")" %{buildroot}%{privlib}/$lib
	patchelf --set-rpath '$ORIGIN' %{buildroot}%{privlib}/$lib
done
patchelf --set-rpath '$ORIGIN/lib' %{buildroot}%{_libexecdir}/gts9u-adbd/adbd
install -D -m 0644 root/usr/share/doc/gts9u-adbd/README.gts9u %{buildroot}%{_docdir}/gts9u-adbd/README.gts9u
install -m 0644 root/usr/share/doc/gts9u-adbd/gts9u-adbd-auth-socket-and-keys.patch %{buildroot}%{_docdir}/gts9u-adbd/

%check
# Every library the daemon needs resolves: the bundled ones here, the rest
# from Fedora's buildroot (brotli, lz4, zstd, systemd, libstdc++).
! ldd %{buildroot}%{_libexecdir}/gts9u-adbd/adbd | grep 'not found'

%files
%dir %{_libexecdir}/gts9u-adbd
%{_libexecdir}/gts9u-adbd/adbd
%{privlib}/
%{_docdir}/gts9u-adbd/

%changelog
* Wed Dec 16 2026 Galaxy Tab S9+ port - 34.0.5-2.gts9p
- adbd no longer stays offline after a reconnect: StopWorker waited for
  pthread_kill() to return ESRCH, which glibc does not for an exited,
  unjoined thread.

* Thu Dec 03 2026 Galaxy Tab S9+ port - 34.0.5-1.gts9p
- adbd for Fedora, with its Ubuntu runtime libraries bundled.
