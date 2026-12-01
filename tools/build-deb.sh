#!/bin/bash
# Builds build/mesale-dpi_<version>_all.deb without Nix, for systems other than Mesale OS
# or to try a change. Mesale OS itself builds the package from this flake's tree.
set -euo pipefail
cd "$(dirname "$0")/.."

version=$(sed -n 's/^VERSION="\(.*\)"/\1/p' dpi/mesale-dpi)
zapret=$(sed -n 's/^ZAPRET_VER="\(.*\)"/\1/p' dpi/mesale-dpi)
sum=$(sed -n 's/^ZAPRET_SHA256="\(.*\)"/\1/p' dpi/mesale-dpi)
tarball="vendor/zapret-$zapret.tar.gz"

if [ ! -f "$tarball" ]; then
	mkdir -p vendor
	curl -fL -o "$tarball" "https://github.com/bol-van/zapret/releases/download/$zapret/zapret-$zapret.tar.gz"
fi
echo "$sum  $tarball" | sha256sum -c --quiet -

pkg=build/pkg
rm -rf "$pkg"
mkdir -p "$pkg/DEBIAN"
chmod 755 "$pkg"
install -Dm755 dpi/mesale-dpi "$pkg/usr/bin/mesale-dpi"
install -Dm644 dpi/app.py "$pkg/usr/lib/mesale/dpi/app.py"
install -Dm644 "$tarball" "$pkg/usr/share/mesale-dpi/zapret-$zapret.tar.gz"
for f in zapret.conf resolved.conf networkmanager.conf hosts.txt; do
	install -Dm644 "data/$f" "$pkg/usr/share/mesale-dpi/$f"
done
install -Dm644 data/org.mesale.Dpi.desktop "$pkg/usr/share/applications/org.mesale.Dpi.desktop"
install -Dm644 data/org.mesale.dpi.policy "$pkg/usr/share/polkit-1/actions/org.mesale.dpi.policy"

cat >"$pkg/DEBIAN/control" <<C
Package: mesale-dpi
Version: $version
Architecture: all
Maintainer: Mesale OS <mesale@localhost>
Section: net
Priority: optional
Depends: systemd-resolved, network-manager, nftables, adduser, pkexec, python3, python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1
Description: Mesale Unblock: encrypted DNS and DPI bypass for blocked sites
 DNS over TLS and zapret's DPI bypass, used only for sites the ISP blocks.
C
printf '#!/bin/sh\nset -e\n[ "$1" != configure ] || mesale-dpi install || echo "mesale-dpi: setup failed; run: sudo mesale-dpi install" >&2\n' >"$pkg/DEBIAN/postinst"
printf '#!/bin/sh\n[ "$1" != remove ] || mesale-dpi uninstall || true\n' >"$pkg/DEBIAN/prerm"
chmod 755 "$pkg/DEBIAN/postinst" "$pkg/DEBIAN/prerm"

out="build/mesale-dpi_${version}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$pkg" "$out" >/dev/null
rm -rf "$pkg"
echo "$out"
