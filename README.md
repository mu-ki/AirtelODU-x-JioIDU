# Airtel AOD450 ODU Unlock + Jio SIM Setup

> **Hardware:** Airtel AOD450 / Zyxel NR7002 / MitraStar F4101 · MediaTek T750 · OpenWrt 21.02.7  
> **Goal:** Carrier-unlock, insert Jio SIM, get full IPv4+IPv6 internet, disable ACS, install LuCI, custom dashboard

---

## What This Repo Does

| Feature | Status |
|---------|--------|
| SSH root access via RemMagSSH.cgi | ✅ |
| Disable Airtel CWMP/TR-069 ACS permanently | ✅ |
| Jio SIM support (no carrier lock) | ✅ |
| IPv6 + 464XLAT (IPv4 over Jio's IPv6-only network) | ✅ |
| LuCI web UI (OpenWrt dashboard) | ✅ |
| Smart LED status (5G=green, 4G=blue, no-net=amber, no-sig=red) | ✅ |
| Custom ODU dashboard with live speedtest | ✅ |

---

## Quick Start

### Prerequisites
- Windows PC with Python 3.10+, OpenSSH client
- Ethernet cable connected directly to ODU LAN port
- ODU admin password (printed on device label — same as serial number)

### Step 1 — Enable SSH
```powershell
cd scripts
python do_enable_ssh.py
```

### Step 2 — Deploy full toolkit (AOD4101ZY)
```powershell
# Clone the toolkit (separate repo)
git clone https://github.com/HelloNetCraft/AOD4101ZY
cd AOD4101ZY
python odu.py --ip 192.168.10.1 --password YOUR_SERIAL deploy --apply
```

### Step 3 — Insert Jio SIM and reconnect
```powershell
python scripts/reconnect_wan.py
```

### Step 4 — Install LuCI
```powershell
python scripts/install_luci.py
python scripts/install_bootstrap_theme.py
python scripts/sync_root_shadow.py
```

### Step 5 — Smart LED + Dashboard
```powershell
python scripts/deploy_led_status.py
python scripts/inject_dashboard.py
```

**Dashboard URL:** `http://192.168.10.1/dashboard.html`  
**LuCI URL:** `http://192.168.10.1/cgi-bin/luci/`

---

## Directory Structure

```
├── docs/                        # Step-by-step guides
│   ├── 01-hardware-overview.md
│   ├── 02-step-by-step-unlock.md
│   ├── 03-jio-sim-setup.md
│   ├── 04-luci-installation.md
│   ├── 05-smart-led.md
│   ├── 06-custom-dashboard.md
│   └── 07-errors-and-solutions.md
├── scripts/                     # Python scripts (run from Windows PC)
│   ├── do_enable_ssh.py         # Enable SSH via web UI CGI
│   ├── fix_lan_ip.py            # Fix IP mismatch after deploy
│   ├── reconnect_wan.py         # Re-establish Jio data call
│   ├── install_luci.py          # Install LuCI web UI
│   ├── install_bootstrap_theme.py
│   ├── sync_root_shadow.py      # Set LuCI root password
│   ├── deploy_led_status.py     # Smart LED cron script
│   └── inject_dashboard.py      # Deploy custom dashboard
├── device/                      # Shell scripts deployed to ODU
│   ├── led_status.sh            # Smart LED (runs every 30s)
│   └── odu_api.sh               # CGI backend for dashboard
└── dashboard/
    └── odu_dashboard.html       # Custom web dashboard
```

---

## Network Architecture

```
PC (192.168.0.100/24)
  │
  └─ Ethernet ──► ODU br0 (192.168.10.1 / 192.168.0.1)
                      │
                      └─ ccmni1 (Jio 5G IPv6-only)
                              │
                              └─ 464-clatd (CLAT) ──► IPv4 internet
                                     IPv6 ──────────► IPv6 internet
```

## Jio Network Details
- **PLMN:** 405869 (Jio India)
- **APN:** `jionet`
- **IP Type:** IPv6-only on cellular (ccmni1)
- **IPv4:** Via 464XLAT (CLAT at `192.0.0.1/32`)
- **DNS:** Auto via DHCP/RA + fallback `1.1.1.1`, `8.8.8.8`

---

## License
MIT — use freely, no warranty.
