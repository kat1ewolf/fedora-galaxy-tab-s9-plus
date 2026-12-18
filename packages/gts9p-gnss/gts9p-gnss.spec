# GNSS for the Galaxy Tab S9+ (SM-X810): the modem DSP's location engine
# through QMI LOC, as NMEA for GeoClue (docs/gps.md).  The gateway is built
# from Qualcomm's minkipc (MinkSocket, libminkadaptor) and quic-teec
# (libqcomtee) at pinned commits; packaging/gnss has the rest.
%global minkipc_commit a99e537a9ccdd1e140417537816028002bf2e996
%global teec_commit 736419e25a2036aac3292a10a93e394a90750ca3

Name:           gts9p-gnss
Version:        1.0
Release:        %{gts9p_release}%{?dist}
Summary:        GPS for the Galaxy Tab S9+ (SM-X810) through the modem DSP
License:        MIT AND BSD-3-Clause-Clear
ExclusiveArch:  aarch64
URL:            https://github.com/qualcomm/minkipc
Source0:        gts9p-gnss.tar
Source1:        gps.md
Source2:        https://github.com/qualcomm/minkipc/archive/%{minkipc_commit}.tar.gz#/minkipc-%{minkipc_commit}.tar.gz
Source3:        https://github.com/qualcomm/quic-teec/archive/%{teec_commit}.tar.gz#/quic-teec-%{teec_commit}.tar.gz

BuildRequires:  gcc
BuildRequires:  make
BuildRequires:  libcbor-devel
BuildRequires:  qrtr-devel
BuildRequires:  systemd-rpm-macros
Requires:       python3
Requires:       python3-gobject-base
Requires:       qrtr
Requires:       rmtfs
Requires:       tqftpserv
Requires:       pd-mapper
Requires:       geoclue2
# gts9p-firmware-provision --modem
Requires:       gts9p-device
Requires:       gts9p-selinux
%{?systemd_requires}

%description
The SM-X810's GNSS receiver is run by the modem DSP.  This installs the
modem firmware from the tablet's own modem partition, starts the modem in
the order it needs, serves the modem's link to QTEE (gts9p-minkgw, without
which the modem offers no location service) and turns the modem's position
reports into NMEA for GeoClue and org.dmail.Location1 for Droidloom
(gts9p-gnssd).

%prep
%setup -q -c -T -a 2 -a 3
tar -xf %{SOURCE0}

%build
%make_build -C gnss/minkgw MINKIPC=$PWD/minkipc-%{minkipc_commit} \
	TEEC=$PWD/quic-teec-%{teec_commit} \
	CFLAGS="%{optflags} -Wno-unused-parameter" LDFLAGS="%{build_ldflags}"

%install
cd gnss
install -Dm0755 minkgw/gts9p-minkgw %{buildroot}%{_libexecdir}/gts9p-minkgw
install -Dm0755 gts9p-gnssd %{buildroot}%{_libexecdir}/gts9p-gnssd
for unit in gts9p-minkgw.service gts9p-modem-firmware.service \
		gts9p-gnssd.socket gts9p-gnssd.service; do
	install -Dm0644 $unit %{buildroot}%{_unitdir}/$unit
done
install -Dm0644 rmtfs.service.d/gts9p-gnss.conf %{buildroot}%{_unitdir}/rmtfs.service.d/gts9p-gnss.conf
install -Dm0644 org.dmail.conf %{buildroot}%{_datadir}/dbus-1/system.d/org.dmail.conf
install -Dm0644 org.dmail.service %{buildroot}%{_datadir}/dbus-1/system-services/org.dmail.service
install -Dm0644 gts9p-gnss.sysusers %{buildroot}%{_sysusersdir}/gts9p-gnss.conf
install -Dm0644 70-gts9p-tee.rules %{buildroot}%{_udevrulesdir}/70-gts9p-tee.rules
install -Dm0644 80-gts9p-gnss.preset %{buildroot}%{_presetdir}/80-gts9p-gnss.preset
install -Dm0644 90-gts9p-gnss.conf %{buildroot}%{_sysconfdir}/geoclue/conf.d/90-gts9p-gnss.conf
install -Dm0644 %{SOURCE1} %{buildroot}%{_docdir}/%{name}/gps.md
install -Dm0644 ../minkipc-%{minkipc_commit}/LICENSE.txt %{buildroot}%{_licensedir}/%{name}/LICENSE.minkipc
install -Dm0644 ../quic-teec-%{teec_commit}/LICENSE.txt %{buildroot}%{_licensedir}/%{name}/LICENSE.quic-teec

%post
%systemd_post gts9p-minkgw.service gts9p-modem-firmware.service gts9p-gnssd.socket

%preun
%systemd_preun gts9p-minkgw.service gts9p-modem-firmware.service gts9p-gnssd.socket gts9p-gnssd.service

%postun
%systemd_postun_with_restart gts9p-gnssd.service

%files
%license %{_licensedir}/%{name}
%doc %{_docdir}/%{name}/gps.md
%{_libexecdir}/gts9p-minkgw
%{_libexecdir}/gts9p-gnssd
%{_unitdir}/gts9p-minkgw.service
%{_unitdir}/gts9p-modem-firmware.service
%{_unitdir}/gts9p-gnssd.socket
%{_unitdir}/gts9p-gnssd.service
%dir %{_unitdir}/rmtfs.service.d
%{_unitdir}/rmtfs.service.d/gts9p-gnss.conf
%{_presetdir}/80-gts9p-gnss.preset
%{_udevrulesdir}/70-gts9p-tee.rules
%{_datadir}/dbus-1/system.d/org.dmail.conf
%{_datadir}/dbus-1/system-services/org.dmail.service
%{_sysusersdir}/gts9p-gnss.conf
%config(noreplace) %{_sysconfdir}/geoclue/conf.d/90-gts9p-gnss.conf

%changelog
* Fri Dec 18 2026 Galaxy Tab S9+ port - 1.0
- Keep rmtfs through the switch from the charging screen; wait for /dev/tee0.

* Tue Dec 15 2026 Galaxy Tab S9+ port - 1.0
- GPS: modem firmware, the MINK gateway to QTEE and NMEA for GeoClue.
- org.dmail.Location1 for Droidloom.
