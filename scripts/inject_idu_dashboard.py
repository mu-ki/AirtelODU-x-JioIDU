#!/usr/bin/env python3
"""
Deploy the Mugunth IDU dashboard to the Jio IDU router (OpenWrt).

Uploads:
  - dashboard/idu_dashboard.html  → /www/dashboard.html
  - device/idu_api.sh             → /www/cgi-bin/idu_api.sh

Usage:
    python inject_idu_dashboard.py [--ip 192.168.1.1] [--password Admin@123]

Run from the C:\\Mugunth directory.
"""

import argparse
import base64
import os
import sys

DEFAULT_IP = "192.168.1.1"
DEFAULT_PASS = "Admin@123"

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASHBOARD_HTML = os.path.join(REPO_ROOT, "dashboard", "idu_dashboard.html")
API_SH = os.path.join(REPO_ROOT, "device", "idu_api.sh")


def ssh_run(ssh, cmd, input_data=None):
    stdin, stdout, stderr = ssh.exec_command(cmd)
    if input_data:
        stdin.write(input_data)
        stdin.channel.shutdown_write()
    out = stdout.read()
    err = stderr.read()
    rc = stdout.channel.recv_exit_status()
    return rc, out, err


def upload_via_b64(ssh, local_path, remote_path):
    with open(local_path, "rb") as f:
        content = f.read()
    b64 = base64.b64encode(content).decode()
    rc, out, err = ssh_run(ssh, f"base64 -d > {remote_path}", b64.encode())
    return rc


def inject(ip: str, password: str) -> None:
    try:
        import paramiko
    except ImportError:
        print("[!] paramiko not installed. Run: pip install paramiko")
        sys.exit(1)

    for path in [DASHBOARD_HTML, API_SH]:
        if not os.path.exists(path):
            print(f"[!] File not found: {path}")
            sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(ip, username="root", password=password, timeout=10, look_for_keys=False)
    print("[+] SSH connected")

    # Upload dashboard HTML
    print("[*] Uploading idu_dashboard.html ...")
    rc = upload_via_b64(ssh, DASHBOARD_HTML, "/www/dashboard.html")
    print(f"  {'[+]' if rc == 0 else '[!]'} /www/dashboard.html (rc={rc})")

    # Upload CGI API
    print("[*] Uploading idu_api.sh ...")
    rc = upload_via_b64(ssh, API_SH, "/www/cgi-bin/idu_api.sh")
    print(f"  {'[+]' if rc == 0 else '[!]'} /www/cgi-bin/idu_api.sh (rc={rc})")

    # Post-upload
    for cmd in [
        "chmod +x /www/cgi-bin/idu_api.sh",
        "ls -la /www/dashboard.html /www/cgi-bin/idu_api.sh",
    ]:
        rc, out, err = ssh_run(ssh, cmd)
        print(f"  $ {cmd}")
        if out:
            print(" ", out.decode().strip())

    ssh.close()
    print(f"\n[+] IDU dashboard deployed!")
    print(f"    URL: http://{ip}/dashboard.html")
    print(f"    CGI: http://{ip}/cgi-bin/idu_api.sh?cmd=status")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP)
    p.add_argument("--password", default=DEFAULT_PASS)
    args = p.parse_args()
    inject(args.ip, args.password)
