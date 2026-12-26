#!/usr/bin/env python3
"""
Sync admin password hash to root for LuCI login.

LuCI authenticates via rpcd as user 'root'. The device has only 'admin' in /etc/shadow.
This script copies admin's hash to root so LuCI login works with the same password.

Usage:
    python sync_root_shadow.py [--ip 192.168.10.1] [--password YOUR_SERIAL]
"""

import argparse
import sys
import time

DEFAULT_IP = "192.168.10.1"


def sync_root_shadow(ip: str, password: str) -> None:
    try:
        sys.path.insert(0, ".")
        from odu import OduTransport  # type: ignore
    except ImportError:
        print("[!] Could not import OduTransport from odu.py")
        sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    tr = OduTransport(ip=ip, password=password)

    # Read admin hash
    r = tr.run("awk -F: '$1==\"admin\"{print $2}' /etc/shadow", timeout=10)
    admin_hash = (r.stdout or "").strip()
    if not admin_hash or len(admin_hash) < 10:
        print("[!] Could not read admin hash from /etc/shadow")
        print(f"    Got: {repr(admin_hash)}")
        sys.exit(1)
    print(f"[+] Admin hash: {admin_hash[:10]}...")

    # Check if root exists in /etc/shadow
    r2 = tr.run("grep '^root:' /etc/shadow", timeout=10)
    root_line = (r2.stdout or "").strip()

    if root_line:
        print(f"[*] Updating existing root shadow entry ...")
        # Update in place
        cmd = f"sed -i 's|^root:[^:]*:|root:{admin_hash}:|' /etc/shadow"
        tr.run(cmd, timeout=10)
    else:
        print(f"[*] Adding root to /etc/shadow ...")
        cmd = f"echo 'root:{admin_hash}:19000:0:99999:7:::' >> /etc/shadow"
        tr.run(cmd, timeout=10)

    # Check /etc/passwd for root entry
    r3 = tr.run("grep '^root:' /etc/passwd", timeout=10)
    if not (r3.stdout or "").strip():
        print("[*] Adding root to /etc/passwd ...")
        tr.run("echo 'root:x:0:0:root:/root:/bin/sh' >> /etc/passwd", timeout=10)

    # Restart rpcd
    print("[*] Restarting rpcd ...")
    tr.run("/etc/init.d/rpcd restart 2>/dev/null; sleep 2", timeout=20)

    # Verify
    r4 = tr.run("awk -F: '$1==\"root\"{print $2}' /etc/shadow", timeout=10)
    new_hash = (r4.stdout or "").strip()
    if new_hash == admin_hash:
        print("[+] SUCCESS — root shadow hash matches admin hash")
        print(f"    LuCI login: root / (device serial number)")
        print(f"    URL: http://{ip}/cgi-bin/luci/")
    else:
        print(f"[!] Hash mismatch — root hash: {new_hash[:10]}..., admin: {admin_hash[:10]}...")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP)
    p.add_argument("--password", required=True)
    args = p.parse_args()
    sync_root_shadow(args.ip, args.password)
