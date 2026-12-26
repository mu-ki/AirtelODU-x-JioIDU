#!/usr/bin/env python3
"""
Deploy the custom Mugunth ODU dashboard to the device.

Uploads:
  - dashboard/odu_dashboard.html → /www/dashboard.html
  - device/odu_api.sh            → /www/cgi-bin/odu_api.sh
  - Symlinks into /usr/shared/web/ for mini_httpd
  - Persists via /etc/rc.local

Usage:
    python inject_dashboard.py [--ip 192.168.10.1] [--password YOUR_SERIAL]
    
Run from the C:\\Mugunth directory.
"""

import argparse
import os
import sys

DEFAULT_IP = "192.168.10.1"

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASHBOARD_HTML = os.path.join(REPO_ROOT, "dashboard", "odu_dashboard.html")
API_SH = os.path.join(REPO_ROOT, "device", "odu_api.sh")


def deploy_dashboard(ip: str, password: str) -> None:
    try:
        sys.path.insert(0, ".")
        from odu import OduTransport  # type: ignore
    except ImportError:
        print("[!] Could not import OduTransport from odu.py")
        print("    Copy this script to your AOD4101ZY directory and run from there,")
        print("    or add AOD4101ZY to PYTHONPATH.")
        sys.exit(1)

    for path in [DASHBOARD_HTML, API_SH]:
        if not os.path.exists(path):
            print(f"[!] File not found: {path}")
            sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    tr = OduTransport(ip=ip, password=password)

    # Upload dashboard HTML
    print(f"[*] Uploading odu_dashboard.html → /www/dashboard.html ...")
    tr.upload_file(DASHBOARD_HTML, "/www/dashboard.html")
    print("[+] HTML uploaded")

    # Upload CGI API
    print(f"[*] Uploading odu_api.sh → /www/cgi-bin/odu_api.sh ...")
    tr.upload_file(API_SH, "/www/cgi-bin/odu_api.sh")
    tr.run("chmod +x /www/cgi-bin/odu_api.sh", timeout=10)
    print("[+] CGI uploaded and chmod +x")

    # Create symlinks in mini_httpd's web root
    print("[*] Creating symlinks in /usr/shared/web/ ...")
    symlink_cmds = [
        "mkdir -p /usr/shared/web/cgi-bin",
        "ln -sf /www/dashboard.html /usr/shared/web/dashboard.html",
        "ln -sf /www/cgi-bin/odu_api.sh /usr/shared/web/cgi-bin/odu_api.sh",
    ]
    for cmd in symlink_cmds:
        tr.run(cmd, timeout=10)

    # Persist symlinks in rc.local
    print("[*] Persisting symlinks in /etc/rc.local ...")
    rc_entries = [
        ("dashboard.html", "ln -sf /www/dashboard.html /usr/shared/web/dashboard.html"),
        ("odu_api.sh", "ln -sf /www/cgi-bin/odu_api.sh /usr/shared/web/cgi-bin/odu_api.sh"),
    ]
    for marker, cmd in rc_entries:
        check = (
            f"grep -q '{marker}' /etc/rc.local || "
            f"sed -i '/^exit 0/i {cmd.replace(\"/\", \"\\/\")}' /etc/rc.local"
        )
        tr.run(check, timeout=10)

    # Verify
    print("[*] Verifying deployment ...")
    r = tr.run("ls -la /usr/shared/web/dashboard.html /usr/shared/web/cgi-bin/odu_api.sh 2>&1", timeout=10)
    print(r.stdout.strip())

    print(f"\n[+] Dashboard deployed successfully!")
    print(f"    URL: http://{ip}/dashboard.html")
    print(f"    CGI: http://{ip}/cgi-bin/odu_api.sh?cmd=status")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP)
    p.add_argument("--password", required=True)
    args = p.parse_args()
    deploy_dashboard(args.ip, args.password)
