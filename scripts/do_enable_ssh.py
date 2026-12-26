#!/usr/bin/env python3
"""
Enable SSH (Dropbear) on the Airtel AOD450 / Zyxel NR7002 ODU.
Uses the RemMagSSH.cgi endpoint to enable SSH over LAN.

Usage:
    python do_enable_ssh.py [--ip 192.168.10.1] [--password YOUR_SERIAL]

The admin password is the serial number printed on the device label.
"""

import argparse
import hashlib
import re
import socket
import sys
import urllib.parse
import urllib.request

DEFAULT_IP = "192.168.10.1"
DEFAULT_PORT = 80


def md5(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()


def get_url(ip: str, path: str, timeout: int = 10) -> str:
    url = f"http://{ip}{path}"
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def post_url(ip: str, path: str, data: dict, cookies: str = "", timeout: int = 10) -> tuple:
    url = f"http://{ip}{path}"
    encoded = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=encoded, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    if cookies:
        req.add_header("Cookie", cookies)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", errors="replace")
        hdrs = dict(r.headers)
        return body, hdrs


def check_ssh_open(ip: str, port: int = 22, timeout: float = 5.0) -> str | None:
    try:
        with socket.create_connection((ip, port), timeout=timeout) as s:
            banner = s.recv(64).decode("utf-8", errors="replace").strip()
            return banner
    except (OSError, TimeoutError):
        return None


def enable_ssh(ip: str, password: str) -> None:
    print(f"[*] Connecting to {ip} ...")

    # --- Step 1: GET login page, extract SID ---
    login_html = get_url(ip, "/cgi-bin/login.cgi")
    sid_match = re.search(r'id_SID_Reference.*?value=["\']([^"\']+)["\']', login_html)
    if not sid_match:
        # fallback: look for any hidden input
        sid_match = re.search(r'name=["\']SID["\'].*?value=["\']([^"\']+)["\']', login_html)
    if not sid_match:
        print("[!] Could not find SID token in login page — trying without it")
        sid = ""
    else:
        sid = sid_match.group(1)
        print(f"[*] Got SID: {sid[:8]}...")

    # --- Step 2: Compute auth hash ---
    # Airtel login: MD5(password) or MD5(password:sid) depending on firmware
    pw_hash = md5(password)
    pw_hash_with_sid = md5(f"{password}:{sid}") if sid else pw_hash

    # --- Step 3: POST login ---
    login_data = {
        "loginUsername": "admin",
        "loginPassword": pw_hash_with_sid,
        "submitValue": "2",
        "SID_Reference": sid,
    }
    body, hdrs = post_url(ip, "/cgi-bin/login.cgi", login_data)
    # Extract session cookies
    raw_cookies = hdrs.get("Set-Cookie", "")
    cookies = "; ".join(c.split(";")[0] for c in raw_cookies.split(",") if "=" in c.split(";")[0])
    if not cookies:
        print("[!] No cookies after login — credentials may be wrong")
        sys.exit(1)
    print(f"[+] Login OK — cookies: {cookies[:60]}...")

    # --- Step 4: GET RemMagSSH.cgi ---
    req = urllib.request.Request(f"http://{ip}/cgi-bin/RemMagSSH.cgi")
    req.add_header("Cookie", cookies)
    with urllib.request.urlopen(req, timeout=10) as r:
        ssh_html = r.read().decode("utf-8", errors="replace")

    if "SSHservice" not in ssh_html and "RemMagSSH" not in ssh_html:
        print("[!] RemMagSSH.cgi did not return expected form — firmware may differ")
        print(ssh_html[:400])
        sys.exit(1)

    # Extract any hidden fields / CSRF tokens
    csrf_match = re.search(r'name=["\']csrftoken["\'].*?value=["\']([^"\']+)["\']', ssh_html)
    csrf = csrf_match.group(1) if csrf_match else ""

    # --- Step 5: POST to enable SSH ---
    ssh_data: dict = {
        "SSHAccessInterface": "LAN",
        "SSHservicePort": "22",
        "RemMagSSH_H": "1",   # 1 = enable
    }
    if csrf:
        ssh_data["csrftoken"] = csrf

    req2 = urllib.request.Request(
        f"http://{ip}/cgi-bin/RemMagSSH.cgi",
        data=urllib.parse.urlencode(ssh_data).encode(),
        method="POST",
    )
    req2.add_header("Cookie", cookies)
    req2.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urllib.request.urlopen(req2, timeout=10) as r:
        r.read()

    print("[*] SSH enable POST sent — checking port 22 ...")

    # --- Step 6: Verify ---
    import time
    for attempt in range(6):
        time.sleep(2)
        banner = check_ssh_open(ip, 22)
        if banner:
            print(f"[+] SSH port 22 is OPEN! Banner: {banner}")
            print(f"[+] Connect with: ssh -o HostKeyAlgorithms=+ssh-rsa admin@{ip}")
            return
        print(f"    attempt {attempt+1}/6 — still waiting...")

    print("[!] Port 22 still closed after 12 seconds — SSH may need a different approach")
    sys.exit(1)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP, help="ODU LAN IP")
    p.add_argument("--password", required=True, help="Admin password (device serial)")
    args = p.parse_args()
    enable_ssh(args.ip, args.password)
