{
  description = "Mesale Unblock: encrypted DNS and DPI bypass (zapret) for sites the ISP blocks";

  # The same nixpkgs as Mesale OS, which takes this flake as an input
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs =
    { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};

      # Keep in step with ZAPRET_VER and ZAPRET_SHA256 in dpi/mesale-dpi
      zapret = pkgs.fetchurl {
        url = "https://github.com/bol-van/zapret/releases/download/v72.13/zapret-v72.13.tar.gz";
        sha256 = "25c74e6c5f48963fa244c2955e76694a07c39447245a0457e2efdc74b3317e68";
      };

      # The files Mesale Unblock installs, laid out as on the system. Mesale OS copies this
      # tree into its mesale-dpi Debian package.
      tree = pkgs.runCommand "mesale-dpi-tree" { } ''
        install -Dm755 ${./dpi/mesale-dpi} $out/usr/bin/mesale-dpi
        install -Dm644 ${./dpi/app.py} $out/usr/lib/mesale/dpi/app.py
        install -Dm644 ${zapret} $out/usr/share/mesale-dpi/zapret-v72.13.tar.gz
        for f in zapret.conf resolved.conf networkmanager.conf hosts.txt; do
          install -Dm644 ${./data}/$f $out/usr/share/mesale-dpi/$f
        done
        install -Dm644 ${./data/org.mesale.Dpi.desktop} $out/usr/share/applications/org.mesale.Dpi.desktop
        install -Dm644 ${./data/org.mesale.dpi.policy} $out/usr/share/polkit-1/actions/org.mesale.dpi.policy
      '';
    in
    {
      packages.${system} = {
        inherit tree;
        default = tree;
      };

      checks.${system}.tests =
        pkgs.runCommand "mesale-dpi-tests"
          {
            nativeBuildInputs = [
              pkgs.shellcheck
              pkgs.python3
            ];
          }
          ''
            cd ${./.}
            shellcheck -S warning dpi/mesale-dpi tools/*.sh
            python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' dpi/app.py
            # The tarball the tree ships is the one the command checks
            grep -q 'ZAPRET_SHA256="25c74e6c5f48963fa244c2955e76694a07c39447245a0457e2efdc74b3317e68"' dpi/mesale-dpi
            # Without zapret installed, status still answers in valid JSON
            bash dpi/mesale-dpi status --json | python3 -c 'import json, sys; s = json.load(sys.stdin); assert s["installed"] is False'
            touch $out
          '';

      formatter.${system} = pkgs.nixfmt-rfc-style;
    };
}
