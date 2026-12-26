#!/usr/bin/env python3
"""
Deploy the smart LED status script to the ODU.

LED behavior:
  GREEN  = 5G NR connected
  BLUE   = 4G LTE only
  AMBER  = Registered but no internet
  RED    = No signal / not registered

The script runs every 30 seconds via cron.

Usage:
    python deploy_led_status.py [--ip 192.168.10.1] [--password YOUR_SERIAL]
"""

import argparse
import sys
import tempfile
import os

DEFAULT_IP = "192.168.10.1"

LED_SCRIPT = r"""#!/bin/sh
# Smart LED status for Airtel AOD450 / Zyxel NR7002
# Green=5G, Blue=4G, Amber=no-internet, Red=no-signal

set_led() {
    local color="$1"
    echo 0 > /sys/class/leds/led_5g_red/brightness   2>/dev/null
    echo 0 > /sys/class/leds/led_5g_green/brightness 2>/dev/null
    echo 0 > /sys/class/leds/led_5g_blue/brightness  2>/dev/null
    case "$color" in
        green) echo 255 > /sys/class/leds/led_5g_green/brightness 2>/dev/null ;;
        blue)  echo 255 > /sys/class/leds/led_5g_blue/brightness  2>/dev/null ;;
        red)   echo 255 > /sys/class/leds/led_5g_red/brightness   2>/dev/null ;;
        amber) echo 255 > /sys/class/leds/led_5g_red/brightness   2>/dev/null
               echo 128 > /sys/class/leds/led_5g_green/brightness 2>/dev/null ;;
    esac
}

# Read 5G NR registration status
C5GREG_OUT=$(mipc_wan_cli --at_cmd AT+C5GREG? 2>/dev/null | tr -d '\r')
C5GREG_STAT=$(echo "$C5GREG_OUT" | sed -n 's/.*+C5GREG: *[0-9]*,\([0-9]*\).*/\1/p')

# Read 4G LTE registration status
CEREG_OUT=$(mipc_wan_cli --at_cmd AT+CEREG? 2>/dev/null | tr -d '\r')
CEREG_STAT=$(echo "$CEREG_OUT" | sed -n 's/.*+CEREG: *[0-9]*,\([0-9]*\).*/\1/p')

# Read RAT mode
RAT_OUT=$(mipc_wan_cli --nw_get_rat 2>/dev/null | grep -i 'current:' | tr '[:upper:]' '[:lower:]')

# Determine connectivity
ON_5G=0
ON_4G=0

# 5G: stat=1 (registered home) or stat=5 (roaming)
if [ "$C5GREG_STAT" = "1" ] || [ "$C5GREG_STAT" = "5" ]; then
    ON_5G=1
fi

# 4G: stat=1 (registered home) or stat=5 (roaming)
if [ "$CEREG_STAT" = "1" ] || [ "$CEREG_STAT" = "5" ]; then
    ON_4G=1
fi

# Check internet via CLAT (ping IPv4)
INTERNET=0
if ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1; then
    INTERNET=1
fi

# Set LED
if [ "$ON_5G" = "1" ] && [ "$INTERNET" = "1" ]; then
    set_led green
elif [ "$ON_4G" = "1" ] && [ "$INTERNET" = "1" ]; then
    set_led blue
elif [ "$ON_5G" = "1" ] || [ "$ON_4G" = "1" ]; then
    # Registered but no internet
    set_led amber
else
    # No signal
    set_led red
fi
"""

CRON_LINE = "*/1 * * * * for i in 1 2; do /usr/bin/led_status.sh; sleep 30; done"


def deploy_led_status(ip: str, password: str) -> None:
    try:
        sys.path.insert(0, ".")
        from odu import OduTransport  # type: ignore
    except ImportError:
        print("[!] Could not import OduTransport from odu.py")
        sys.exit(1)

    print(f"[*] Connecting to {ip} ...")
    tr = OduTransport(ip=ip, password=password)

    # Write script to temp file and upload
    with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False, newline="\n") as f:
        f.write(LED_SCRIPT)
        tmp_path = f.name

    try:
        print("[*] Uploading led_status.sh ...")
        tr.upload_file(tmp_path, "/usr/bin/led_status.sh")
    finally:
        os.unlink(tmp_path)

    # Make executable
    tr.run("chmod +x /usr/bin/led_status.sh", timeout=10)
    print("[+] /usr/bin/led_status.sh uploaded and chmod +x")

    # Set up cron
    print("[*] Setting up cron job ...")
    cron_cmd = (
        f"mkdir -p /etc/crontabs && "
        f"grep -qF 'led_status' /etc/crontabs/root 2>/dev/null || "
        f"echo '{CRON_LINE}' >> /etc/crontabs/root"
    )
    tr.run(cron_cmd, timeout=10)
    tr.run("crond -b 2>/dev/null; true", timeout=10)
    print("[+] Cron installed (every 30 seconds)")

    # Persist crond in rc.local
    rc_cmd = (
        "grep -q 'crond' /etc/rc.local || "
        "sed -i '/^exit 0/i crond -b' /etc/rc.local"
    )
    tr.run(rc_cmd, timeout=10)

    # Run once immediately
    print("[*] Running led_status.sh once to set initial LED ...")
    r = tr.run("/usr/bin/led_status.sh 2>&1", timeout=20)
    if r.stdout:
        print(r.stdout.strip())
    print("[+] Smart LED deployed successfully!")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=DEFAULT_IP)
    p.add_argument("--password", required=True)
    args = p.parse_args()
    deploy_led_status(args.ip, args.password)
