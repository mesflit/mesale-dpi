# Mesale Unblock

Reach sites your ISP blocks. Two layers, both system wide:

1. **Encrypted DNS.** systemd-resolved talks DNS over TLS to Cloudflare and Quad9 (`DNSOverTLS=yes`, no fallback to plain DNS). ISPs often answer blocked names with the address of a block page; this gets the real address.
2. **DPI bypass.** [zapret](https://github.com/bol-van/zapret)'s `nfqws` with nftables, in `autohostlist` mode: it only touches sites on the list and sites whose connections it sees being cut, and leaves the rest of the traffic alone.

On Mesale OS, install it from Mesale Center (feature "Unblock"). The app is called **Unblock**.

## Command

```sh
mesale-dpi status [--json]
sudo mesale-dpi install | uninstall
sudo mesale-dpi on | off           # DPI bypass
sudo mesale-dpi dns on | off       # encrypted DNS
sudo mesale-dpi add <site>         # subdomains included
sudo mesale-dpi remove <site>
mesale-dpi list
```

The Debian package runs `mesale-dpi install` after it is installed and `mesale-dpi uninstall` before it is removed. Updates keep the site lists and whatever was switched off.

## Files

| Path | What |
|---|---|
| `/opt/zapret` | zapret, marked with `.mesale-dpi`. A `/opt/zapret` installed by hand is moved to `/opt/zapret.backup-<date>`; its site lists are kept |
| `/opt/zapret/ipset/zapret-hosts-user.txt` | Sites added by hand (starts from `data/hosts.txt`) |
| `/opt/zapret/ipset/zapret-hosts-auto.txt` | Sites found automatically, written by the `tpws` user |
| `/etc/systemd/system/zapret.service` | The service |
| `/etc/systemd/resolved.conf.d/zz-mesale-dpi.conf` | DNS over TLS. The `zz-` matters: Mesale OS's `mesale.conf` sets `opportunistic` and the file that sorts last wins |
| `/etc/NetworkManager/conf.d/90-mesale-dpi.conf` | `dns=none`: the ISP's DNS servers from DHCP are not used |

## Layout

- `dpi/mesale-dpi`: the command (bash)
- `dpi/app.py`: the app (GTK 4, libadwaita); changes go through pkexec (`org.mesale.dpi`)
- `data/`: zapret settings, DNS drop-ins, default site list, desktop entry, polkit policy
- `flake.nix`: `tree` is what Mesale OS copies into its `mesale-dpi` package; `nix flake check` runs shellcheck and a few tests
- `tools/build-deb.sh`: a standalone `.deb` without Nix

## Notes

- With encrypted DNS on, some hotel or school networks cannot show their sign-in page. Turn it off in the app for a moment.
- If a site still does not open, `sudo /opt/zapret/blockcheck.sh` finds what works on your ISP. Put the `NFQWS_OPT` it suggests into `data/zapret.conf`.
- zapret is by bol-van, MIT licensed; it is shipped unchanged and checked against its release checksum.
