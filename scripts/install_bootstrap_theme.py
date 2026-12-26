#!/usr/bin/env python3
"""
Download and install the LuCI Bootstrap theme on the ODU.

The device has internet via Jio, so we download directly from GitHub.
opkg is not used (package feeds are offline for this firmware variant).

Usage:
    python install_bootstrap_theme.py [--ip 192.168.10.1] [--password YOUR_SERIAL]
"""

import argparse
import sys

DEFAULT_IP = "192.168.10.1"

GITHUB_RAW = "https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02"

TEMPLATE_DIR = "/usr/lib/lua/luci/view/themes/bootstrap"
STATIC_DIR = "/www/luci-static/bootstrap"
RESOURCES_DIR = "/www/luci-static/resources/view/bootstrap"

TEMPLATE_FILES = ["header.htm", "footer.htm", "sysauth.htm"]
STATIC_FILES = ["cascade.css", "mobile.css"]

TEMPLATE_BASE = f"{GITHUB_RAW}/themes/luci-theme-bootstrap/luasrc/view/themes/bootstrap"
STATIC_BASE = f"{GITHUB_RAW}/themes/luci-theme-bootstrap/htdocs/luci-static/bootstrap"
RESOURCES_BASE = f"{GITHUB_RAW}/themes/luci-theme-bootstrap/htdocs/luci-static/resources/view/bootstrap"


def install_theme(ip: str, password: str) -> None:
    try:
        sys.path.insert(0, ".")
        from odu import OduTransport  # type: ignore
    except ImportError:
        print("[!] Could not import OduTransport from odu.py")
        sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    tr = OduTransport(ip=ip, password=password)

    # Create directories
    dirs = [TEMPLATE_DIR, STATIC_DIR, RESOURCES_DIR]
    tr.run(f"mkdir -p {' '.join(dirs)}", timeout=10)
    print("[+] Directories created")

    # Download template files
    print("[*] Downloading Bootstrap theme templates from GitHub ...")
    for f in TEMPLATE_FILES:
        url = f"{TEMPLATE_BASE}/{f}"
        dst = f"{TEMPLATE_DIR}/{f}"
        cmd = f"wget -q -O {dst} '{url}' 2>&1"
        r = tr.run(cmd, timeout=30)
        status = "[+]" if not r.returncode else "[!]"
        print(f"  {status} {f}: {r.stdout.strip() or 'OK' if not r.returncode else r.stderr}")

    # Download static CSS
    print("[*] Downloading Bootstrap CSS ...")
    for f in STATIC_FILES:
        url = f"{STATIC_BASE}/{f}"
        dst = f"{STATIC_DIR}/{f}"
        cmd = f"wget -q -O {dst} '{url}' 2>&1"
        r = tr.run(cmd, timeout=30)
        status = "[+]" if not r.returncode else "[!]"
        print(f"  {status} {f}: {'OK' if not r.returncode else r.stderr}")

    # Download sysauth.js
    print("[*] Downloading sysauth.js ...")
    url = f"{RESOURCES_BASE}/sysauth.js"
    dst = f"{RESOURCES_DIR}/sysauth.js"
    cmd = f"wget -q -O {dst} '{url}' 2>&1"
    r = tr.run(cmd, timeout=30)
    print(f"  {'[+]' if not r.returncode else '[!]'} sysauth.js: {'OK' if not r.returncode else r.stderr}")

    # Restart rpcd to pick up new theme
    tr.run("/etc/init.d/rpcd restart 2>/dev/null || killall rpcd; sleep 1; rpcd &", timeout=15)

    print(f"\n[+] Bootstrap theme installed. Run sync_root_shadow.py then access:")
    print(f"    http://{ip}/cgi-bin/luci/")
    print(f"    Username: root")
    print(f"    Password: (same as admin — device serial number)")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP)
    p.add_argument("--password", required=True)
    args = p.parse_args()
    install_theme(args.ip, args.password)
