# uMTP-Responder: a small MTP device (gadget) daemon.  Not in Fedora.  The
# tablet's home directory to a connected computer, as Android's MTP does:
# run by gts9p-mtp.service in the user's session on the FunctionFS function
# gts9p-usb-gadget makes, its storage locked until the owner allows access.
Name:           umtprd
Version:        1.8.1
Release:        1.gts9p%{?dist}
Summary:        Lightweight USB Media Transfer Protocol (MTP) responder
License:        GPL-3.0-or-later
URL:            https://github.com/viveris/uMTP-Responder
Source0:        %{url}/archive/refs/tags/umtprd-%{version}.tar.gz#/umtprd-%{version}.tar.gz

BuildRequires:  gcc
BuildRequires:  make
BuildRequires:  systemd-devel

%description
uMTP-Responder is a lightweight Media Transfer Protocol responder for Linux
USB device (gadget) mode, using FunctionFS.

%prep
%autosetup -n uMTP-Responder-umtprd-%{version}

%build
%make_build CFLAGS="%{optflags} -I./inc -DSYSTEMD_NOTIFY" LDFLAGS="%{build_ldflags} -lpthread -lrt -lsystemd"

%install
install -Dm0755 umtprd %{buildroot}%{_bindir}/umtprd
install -Dm0644 conf/umtprd.conf %{buildroot}%{_docdir}/%{name}/umtprd.conf.example

%files
%license LICENSE
%doc README.md Release-notes.txt
%{_docdir}/%{name}/umtprd.conf.example
%{_bindir}/umtprd

%changelog
* Mon Dec 14 2026 Galaxy Tab S9+ port - 1.8.1-1.gts9p
- First package for the port (MTP file access).
