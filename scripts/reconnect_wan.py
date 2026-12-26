#!/usr/bin/env python3
"""
Re-establish the Jio data call on the ODU.

After a reboot, the Jio PDN session may drop. This runs the toolkit's
universal_cpe_unlock.sh to restore IPv6 and 464XLAT.

Usage:
    python reconnect_wan.py [--ip 192.168.10.1] [--password YOUR_SERIAL]
"""

import argparse
import sys
import time

DEFAULT_IP = "192.168.10.1"


def reconnect_wan(ip: str, password: str) -> None:
    try:
        sys.path.insert(0, ".")
        from odu import OduTransport  # type: ignore
    except ImportError:
        print("[!] Could not import OduTransport from odu.py")
        sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    tr = OduTransport(ip=ip, password=password)

    # Quick check — is WAN already up?
    r = tr.run("ip addr show dev ccmni1 2>/dev/null", timeout=10)
    if "2409:" in (r.stdout or ""):
        print("[+] ccmni1 already has Jio IPv6 — WAN is up!")
        print(r.stdout.strip())
        verify_connectivity(tr)
        return

    print("[*] Running universal_cpe_unlock.sh (this takes ~30 seconds) ...")
    r = tr.run("/usr/bin/universal_cpe_unlock.sh 2>&1 | tail -40", timeout=90)
    print(r.stdout or "(no output)")

    # Wait for CLAT to establish
    print("[*] Waiting 15s for 464XLAT to come up ...")
    time.sleep(15)

    # Verify
    r2 = tr.run("ip addr show dev ccmni1 2>/dev/null", timeout=10)
    if "2409:" in (r2.stdout or ""):
        print("[+] ccmni1 has Jio IPv6:")
        print(r2.stdout.strip())
    else:
        print("[!] ccmni1 still no IPv6 — may need manual intervention")
        print(r2.stdout or "(no output)")

    r3 = tr.run("ip addr show dev 464-clatd 2>/dev/null", timeout=10)
    if "192.0.0.1" in (r3.stdout or ""):
        print("[+] 464XLAT CLAT interface is up (192.0.0.1)")
    else:
        print("[!] 464-clatd not found — running clat_hotplug.sh ...")
        tr.run("/usr/bin/clat_hotplug.sh 2>&1", timeout=30)
        time.sleep(10)

    verify_connectivity(tr)


def verify_connectivity(tr) -> None:
    print("[*] Testing IPv4 connectivity (8.8.8.8) ...")
    r = tr.run("ping -c 3 -W 3 8.8.8.8 2>&1", timeout=20)
    if "0% packet loss" in (r.stdout or ""):
        print("[+] IPv4 OK — 0% packet loss")
    else:
        print("[!] IPv4 ping result:")
        print(r.stdout or r.stderr or "(empty)")

    print("[*] Testing IPv6 connectivity (2606:4700:4700::1111) ...")
    r2 = tr.run("ping6 -c 3 -W 3 2606:4700:4700::1111 2>&1", timeout=20)
    if "0% packet loss" in (r2.stdout or ""):
        print("[+] IPv6 OK — 0% packet loss")
    else:
        print("[!] IPv6 ping result:")
        print(r2.stdout or r2.stderr or "(empty)")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP)
    p.add_argument("--password", required=True)
    args = p.parse_args()
    reconnect_wan(args.ip, args.password)
