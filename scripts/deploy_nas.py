#!/usr/bin/env python3
"""
Deploy NAS file browser to the Jio IDU router (OpenWrt).

Uploads:
  - dashboard/nas.html         → /www/nas.html
  - device/nas_api.sh          → /www/cgi-bin/nas_api.sh
  - dashboard/idu_dashboard.html → /www/dashboard.html  (updated with NAS link)

Usage:
    python deploy_nas.py [--ip 192.168.1.1] [--password Admin@123]

Run from the C:\\Mugunth directory.
"""

import argparse
import os
import sys
import time

DEFAULT_IP   = "192.168.1.1"
DEFAULT_PASS = "Admin@123"

REPO_ROOT   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAS_HTML    = os.path.join(REPO_ROOT, "dashboard", "nas.html")
NAS_API_SH  = os.path.join(REPO_ROOT, "device",    "nas_api.sh")
IDU_HTML    = os.path.join(REPO_ROOT, "dashboard", "idu_dashboard.html")


# ── SSH helpers ──────────────────────────────────────────────────────────────

def ssh_run(ssh, cmd, check=True):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=15)
    out = stdout.read()
    err = stderr.read()
    rc  = stdout.channel.recv_exit_status()
    if check and rc != 0:
        print(f"  [!] cmd failed (rc={rc}): {cmd}")
        if err:
            print("  stderr:", err.decode(errors='replace').strip())
    return rc, out, err


def upload_file(ssh, local_path, remote_path):
    """Upload via raw 'cat > path' — works on Dropbear/busybox, no SFTP/base64 needed."""
    with open(local_path, "rb") as f:
        content = f.read()

    # Normalise line endings (Windows → Unix)
    content = content.replace(b'\r\n', b'\n').replace(b'\r', b'\n')

    transport = ssh.get_transport()
    chan = transport.open_session()
    chan.exec_command(f'cat > {remote_path}')
    chan.sendall(content)
    chan.shutdown_write()

    # Drain output
    while not chan.closed:
        if chan.recv_ready():
            chan.recv(4096)
        if chan.recv_stderr_ready():
            chan.recv_stderr(4096)
        if chan.exit_status_ready():
            break
        time.sleep(0.05)

    rc = chan.recv_exit_status()
    chan.close()
    return rc


# ── Main ──────────────────────────────────────────────────────────────────────

def deploy(ip: str, password: str) -> None:
    try:
        import paramiko
    except ImportError:
        print("[!] paramiko not installed.  Run: pip install paramiko")
        sys.exit(1)

    files_to_upload = [
        (NAS_HTML,   "/www/nas.html"),
        (NAS_API_SH, "/www/cgi-bin/nas_api.sh"),
        (IDU_HTML,   "/www/dashboard.html"),
    ]

    for local, _ in files_to_upload:
        if not os.path.exists(local):
            print(f"[!] File not found: {local}")
            sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(ip, username="root", password=password, timeout=10, look_for_keys=False)
    print("[+] SSH connected\n")

    for local, remote in files_to_upload:
        name = os.path.basename(local)
        size = os.path.getsize(local)
        print(f"[*] Uploading {name} ({size:,} bytes) → {remote}")
        rc = upload_file(ssh, local, remote)
        if rc == 0:
            print(f"  [+] OK")
        else:
            print(f"  [!] Upload may have failed (rc={rc})")

    print("\n[*] Setting permissions ...")
    ssh_run(ssh, "chmod +x /www/cgi-bin/nas_api.sh /www/cgi-bin/idu_api.sh 2>/dev/null; true")

    print("[*] Verifying files ...")
    rc, out, _ = ssh_run(ssh, "ls -la /www/nas.html /www/cgi-bin/nas_api.sh")
    if out:
        for line in out.decode(errors='replace').strip().splitlines():
            print(" ", line)

    print("\n[*] Checking ksmbd status ...")
    rc, out, _ = ssh_run(ssh, "ps | grep ksmbd | grep -v grep", check=False)
    if out.strip():
        print("  [+] ksmbd is running:")
        for line in out.decode(errors='replace').strip().splitlines():
            print("    ", line)
    else:
        print("  [!] ksmbd not detected — start it with: service ksmbd start")

    print("\n[*] Creating /mnt/usb if missing ...")
    ssh_run(ssh, "mkdir -p /mnt/usb")

    ssh.close()

    print(f"""
[+] NAS deployed!
    NAS Browser : http://{ip}/nas.html
    NAS API     : http://{ip}/cgi-bin/nas_api.sh?cmd=diskinfo
    IDU Dashboard: http://{ip}/dashboard.html
    SMB share   : \\\\{ip}\\USB
""")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip",       default=DEFAULT_IP)
    p.add_argument("--password", default=DEFAULT_PASS)
    args = p.parse_args()
    deploy(args.ip, args.password)
