#!/usr/bin/env python3
"""
Fix LAN IP mismatch after `odu.py deploy`.

After deploy, DHCP serves 192.168.0.x but br0 is still 192.168.10.1.
This script adds 192.168.0.1/24 as a secondary IP on br0 and persists it.

Requirements:
  - AOD4101ZY toolkit in PYTHONPATH or same directory
  - PC must be reachable on 192.168.10.1 (set PC static IP 192.168.10.200/24 if needed)

Usage:
    python fix_lan_ip.py [--ip 192.168.10.1] [--password YOUR_SERIAL]
"""

import argparse
import sys
import time

DEFAULT_IP = "192.168.10.1"


def fix_lan_ip(ip: str, password: str) -> None:
    # Try to import odu.py transport
    try:
        sys.path.insert(0, ".")
        from odu import OduTransport  # type: ignore
    except ImportError:
        print("[!] Could not import OduTransport from odu.py")
        print("    Make sure this script is run from the AOD4101ZY directory,")
        print("    or copy odu.py alongside this script.")
        sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    tr = OduTransport(ip=ip, password=password)

    # Check current br0 IPs
    r = tr.run("ip addr show dev br0", timeout=10)
    print(f"[*] Current br0 state:\n{r.stdout.strip()}")

    if "192.168.0.1/24" in (r.stdout or ""):
        print("[+] 192.168.0.1/24 already on br0 — nothing to do")
        return

    commands = [
        # Add secondary IP immediately
        "ip addr add 192.168.0.1/24 dev br0 2>/dev/null || true",
        # Remove any hard-coded IP binding in mini_httpd (allows it to listen on both)
        "sed -i '/^host=/d' /etc/mini_httpd1.conf 2>/dev/null || true",
        # Persist across reboots
        (
            "grep -q '192.168.0.1' /etc/rc.local || "
            "sed -i '/^exit 0/i ip addr add 192.168.0.1\\/24 dev br0 2>\\/dev\\/null || true' /etc/rc.local"
        ),
        # Restart web server so it listens on new IP too
        "killall mini_httpd 2>/dev/null; sleep 1; mini_httpd -C /etc/mini_httpd1.conf",
    ]

    for cmd in commands:
        print(f"  $ {cmd[:80]}...")
        r = tr.run(cmd, timeout=15)
        if r.returncode and r.returncode not in (0, 1):
            print(f"  [!] Exit code {r.returncode}: {r.stderr or ''}")

    time.sleep(2)

    # Verify
    r = tr.run("ip addr show dev br0", timeout=10)
    if "192.168.0.1" in (r.stdout or ""):
        print("[+] SUCCESS — br0 now has 192.168.0.1/24")
        print("    You can switch PC back to DHCP — it will get 192.168.0.100/24")
        print(f"    ODU now reachable at both http://192.168.10.1/ and http://192.168.0.1/")
    else:
        print("[!] 192.168.0.1 not found in br0 after fix — check manually")
        print(r.stdout)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP, help="ODU LAN IP (default: 192.168.10.1)")
    p.add_argument("--password", required=True, help="Admin password")
    args = p.parse_args()
    fix_lan_ip(args.ip, args.password)
