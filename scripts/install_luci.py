#!/usr/bin/env python3
"""
Install LuCI on the ODU without opkg (package feeds are offline).

LuCI CGI is already on the device at /www/cgi-bin/luci.
This script symlinks it into mini_httpd's web root (/usr/shared/web/)
so LuCI is accessible at http://192.168.10.1/cgi-bin/luci/

Must be run from the AOD4101ZY directory (uses OduTransport from odu.py).

Usage:
    python install_luci.py [--ip 192.168.10.1] [--password YOUR_SERIAL]
"""

import argparse
import sys

DEFAULT_IP = "192.168.10.1"


def install_luci(ip: str, password: str) -> None:
    try:
        sys.path.insert(0, ".")
        from odu import OduTransport  # type: ignore
    except ImportError:
        print("[!] Could not import OduTransport from odu.py")
        sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    tr = OduTransport(ip=ip, password=password)

    # Check luci CGI exists
    r = tr.run("ls -la /www/cgi-bin/luci 2>&1", timeout=10)
    if "No such" in (r.stdout or ""):
        print("[!] /www/cgi-bin/luci not found — LuCI may not be on this firmware")
        sys.exit(1)
    print(f"[+] Found: {r.stdout.strip()}")

    commands = [
        # Symlink LuCI CGI
        "ln -sf /www/cgi-bin/luci /usr/shared/web/cgi-bin/luci",
        # Symlink static assets
        "ln -sf /www/luci-static /usr/shared/web/luci-static",
        # Create cgi-bin dir if missing
        "mkdir -p /usr/shared/web/cgi-bin",
        # Set UCI theme
        "uci set luci.themes=internal 2>/dev/null || true",
        "uci set luci.themes.Bootstrap='/luci-static/bootstrap' 2>/dev/null || true",
        "uci set luci.main.mediaurlbase='/luci-static/bootstrap' 2>/dev/null || true",
        "uci commit luci 2>/dev/null || true",
        # Restart rpcd
        "/etc/init.d/rpcd restart 2>/dev/null || killall rpcd; sleep 1; rpcd &",
        # Persist symlinks across reboots
        (
            "grep -q 'luci symlink' /etc/rc.local || "
            "sed -i '/^exit 0/i "
            "[ -e /usr/shared/web/cgi-bin/luci ] || ln -sf /www/cgi-bin/luci /usr/shared/web/cgi-bin/luci  # luci symlink"
            "' /etc/rc.local"
        ),
    ]

    for cmd in commands:
        print(f"  $ {cmd[:90]}")
        r = tr.run(cmd, timeout=15)
        if r.stdout and r.stdout.strip():
            print(f"    {r.stdout.strip()[:120]}")

    print(f"\n[+] LuCI symlinked. Now run install_bootstrap_theme.py and sync_root_shadow.py")
    print(f"    Then access: http://{ip}/cgi-bin/luci/")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP)
    p.add_argument("--password", required=True)
    args = p.parse_args()
    install_luci(args.ip, args.password)
