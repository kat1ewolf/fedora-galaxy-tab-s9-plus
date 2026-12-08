#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""RPM spec for one Droidloom aarch64 pacman package.

Mirrors Droidloom's own x86_64 conversion (tools/droidloom-package/src/
distros.rs, v0.1.0-63): same files, Fedora dependencies, the same package
scripts, the SELinux module in the runtime.  Release gets ".gts9p".  Host
programs rebuilt with patches/ (build-host-programs.sh), found in
/work/overrides, replace the packaged ones in droidloom-runtime.
"""
from pathlib import Path
import subprocess
import sys

HELPER = "/usr/lib/droidloom/droidloom-package-helper"
PACMAN_ONLY = (".BUILDINFO", ".MTREE", ".PKGINFO", ".INSTALL", "usr/share/libalpm")
FEDORA_REQUIRES = ("glibc >= 2.39, libgcc, mesa-libgbm, libdrm, libwayland-client, "
                   "libxkbcommon, pipewire-libs, pipewire, vulkan-loader, systemd, polkit, "
                   "util-linux, e2fsprogs, iproute, nftables, iptables-nft, android-tools, "
                   "kmod, tar, zstd")
FEDORA_RECOMMENDS = "wireplumber, mesa-vulkan-drivers"
SUFFIX = ".gts9p"
# The runtime carries the port's patched programs: its own revision, raised
# whenever packaging/droidloom/patches changes (2: host-wake-alarms choice).
RUNTIME_SUFFIX = ".gts9p2"
OVERRIDES = "/work/overrides"


def pkginfo(archive):
    text = subprocess.run(["bsdtar", "-xOf", archive, ".PKGINFO"], check=True,
                          capture_output=True, text=True).stdout
    info = {}
    for line in text.splitlines():
        if " = " in line and not line.startswith("#"):
            key, value = line.split(" = ", 1)
            info.setdefault(key, []).append(value)
    return info


def main(archive):
    info = pkginfo(archive)
    name = info["pkgname"][0]
    version, release = info["pkgver"][0].rsplit("-", 1)
    requires = []
    for dep in info.get("depend", []):
        if not dep.startswith("droidloom-"):
            continue  # pacman names; Fedora's own list is below
        if "=" in dep:
            dep_name, dep_version = dep.split("=", 1)
            requires.append(f"Requires: {dep_name} = {dep_version}{SUFFIX}")
        else:
            requires.append(f"Requires: {dep}")
    stop = f"[ ! -x {HELPER} ] || {HELPER} before-upgrade\n"
    configure = f"[ ! -x {HELPER} ] || {HELPER} after-install\n"
    scripts = f"%pre\n{stop}\n"
    extra_install = ""
    if name == "droidloom-runtime":
        requires.append(f"Requires: {FEDORA_REQUIRES}\nRecommends: {FEDORA_RECOMMENDS}")
        extra_install = ("install -Dm644 /work/droidloom.cil "
                         "%{buildroot}/usr/share/selinux/packages/droidloom.cil")
        # Programs rebuilt with this port's patches (build-host-programs.sh)
        # replace the packaged ones.
        if Path(OVERRIDES).is_dir() and any(Path(OVERRIDES).rglob("*")):
            extra_install += f"\ncp -a {OVERRIDES}/. %{{buildroot}}/"
        scripts += (
            f"%preun\n[ \"$1\" -ne 0 ] || {HELPER} before-remove\n\n"
            "%postun\nif [ \"$1\" -eq 0 ] && command -v semodule >/dev/null; then\n"
            "  semodule -X 200 -r droidloom >/dev/null 2>&1 || :\nfi\n\n"
            "%posttrans\nif command -v semodule >/dev/null; then\n"
            "  semodule -X 200 -i /usr/share/selinux/packages/droidloom.cil || :\nfi\n"
            f"{configure}\n")
    elif name == "droidloom-gapps":
        scripts += f"%preun\n{stop}\n%posttrans\n{configure}\n"
    excludes = " ".join(f"--exclude={p}" for p in PACMAN_ONLY)
    description = info.get("pkgdesc", [name])[0]
    licenses = " AND ".join(info.get("license", ["GPL-3.0-or-later"]))
    print(f"""Name: {name}
Version: {version}
Release: {release}{RUNTIME_SUFFIX if name == "droidloom-runtime" else SUFFIX}
Summary: {description}
License: {licenses}
URL: https://github.com/denialwm/droidloom
AutoReqProv: no
{chr(10).join(requires)}

%description
{description}. Droidloom {version}-{release} for Fedora aarch64, converted
from Droidloom's published Arch Linux ARM package by the Galaxy Tab S9+ port
(the same conversion Droidloom uses for its x86_64 RPMs). Source:
https://github.com/denialwm/droidloom/tree/v{version}-{release}

%install
mkdir -p %{{buildroot}}
bsdtar -xf '{archive}' -C %{{buildroot}} {excludes}
{extra_install}
cd %{{buildroot}}
# Directories other packages own stay theirs.
find . -mindepth 1 \\( ! -type d -o -path '*/droidloom*' \\) -printf '%%y %%P\\n' | sed -e 's|^d |%%dir /|' -e 's|^[^%%] /*|/|' -e 's|^/etc/|%%config(noreplace) /etc/|' >%{{_topdir}}/files

%files -f %{{_topdir}}/files
%defattr(-,root,root,-)

{scripts}""")


if __name__ == "__main__":
    main(sys.argv[1])
