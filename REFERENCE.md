# Mugunth Home Network — Complete Reference

> Personal reference for the Airtel ODU + Jio IDU setup at home.
> Last updated: Dec 2026

---

## 1. Network Overview

```
Internet (Jio 5G/4G)
       │
   Airtel ODU (outdoor unit)
   IP: 192.168.10.1  ← admin panel  (changed from 192.168.0.1 after Dec 2026 reboot)
       │  LAN port (Ethernet cable)
       ↓
   Jio IDU (indoor router / AX6000)
   WAN IP: 192.168.10.100  ← static, on ODU's new subnet
   LAN IP: 192.168.1.1     ← your home network gateway
       │
       ├── WiFi 2.4 GHz
       ├── WiFi 5 GHz
       └── Ethernet devices (192.168.1.x)
```

**Connection type:** Double-NAT  
- ODU gives IDU a 192.168.0.x WAN IP via DHCP  
- IDU gives your devices 192.168.1.x LAN IPs  
- Native Jio IPv6 passes through on the WAN side  

---

## 2. Device Credentials

| Device | Access URL | Username | Password |
|--------|-----------|----------|----------|
| Airtel ODU | http://192.168.10.1/dashboard.html | `admin` | `AZYODBAF00044376` (serial) |
| Jio IDU (OpenWrt) | http://192.168.1.1/dashboard.html | `root` | `Admin@123` |
| IDU SSH | `ssh root@192.168.1.1` | `root` | `Admin@123` |
| IDU LuCI (stock UI) | http://192.168.1.1 | `root` / `admin` | `Admin@123` |

> **SSH key:** `C:\Users\kisho\.ssh\idu_rsa`  
> **Flash backup:** `C:\Users\kisho\idu-unlock\JIDU6601-REDHGCK00227275`  
> ⚠️ Keep these private — do NOT push to GitHub.

---

## 3. Custom Dashboard Pages

All pages are live on the IDU router. Access from any device on your home WiFi.

| Page | URL | What it does |
|------|-----|-------------|
| **IDU Dashboard** | http://192.168.1.1/dashboard.html | WAN status, system stats, WiFi info, speedtest, connected clients, WiFi settings editor |
| **ODU Dashboard** | http://192.168.10.1/dashboard.html | Signal (RAT/band), registration, operator, CWMP status, LAN/WAN IPs |
| **NAS File Browser** | http://192.168.1.1/nas.html | Browse, upload, download, delete, rename files on USB drive |

---

## 4. NAS (Network Attached Storage)

### How it works
- Plug any USB drive into the **JioRouter AX6000 USB port**
- It auto-mounts to `/mnt/usb` (via hotplug script)
- SMB (Windows file share) is served by **ksmbd** (kernel SMB server)
- Web file browser is at `http://192.168.1.1/nas.html`

### Access from Windows
```
\\192.168.1.1\USB
```
Open File Explorer → address bar → type the above → press Enter.  
No username/password needed (guest access enabled).

### NAS features (web UI)
- 📂 Browse folders with breadcrumb navigation
- ⬆️ Upload files (drag & drop or click)
- ⬇️ Download files
- ✏️ Rename files/folders
- 🗑️ Delete files/folders
- 📁 Create new folders
- 📊 Disk usage bar (used / free / total)
- 🟢 SMB status badge (shows if ksmbd is running)
- Auto-detects USB insertion (polls every 5 seconds)

### SMB share config
File: `/etc/ksmbd/smb.conf` on the IDU
```ini
[global]
  netbios name = MugunthNAS
  workgroup = WORKGROUP

[USB]
  path = /mnt/usb
  browseable = yes
  writable = yes
  guest ok = yes
```

### ksmbd service commands (SSH into IDU)
```sh
service ksmbd start       # start SMB server
service ksmbd stop        # stop SMB server
service ksmbd restart     # restart
ps | grep ksmbd           # check if running
```

### Auto-mount hotplug script
Location: `/etc/hotplug.d/block/10-usb-mount`  
Runs automatically whenever a USB block device is inserted or removed.

---

## 5. IDU Router Details

| Property | Value |
|----------|-------|
| Model | JioRouter AX6000 (JIDU6601) |
| Firmware | OpenWrt 25.12.7 |
| Package manager | `apk` (apk-tools 3.0.5) |
| Web server | mini_httpd |
| SSH server | Dropbear |
| Kernel | Linux 6.x |

### Installed packages (NAS related)
```
ksmbd-server       — SMB file sharing (ksmbd userspace daemon)
kmod-fs-ksmbd      — ksmbd kernel module
kmod-usb-storage   — USB mass storage support
kmod-fs-ext4       — ext4 filesystem
kmod-fs-ntfs3      — NTFS filesystem (read/write)
kmod-fs-vfat       — FAT32/exFAT filesystem
block-mount        — automount support
nls-*              — character encoding modules for filenames
```

### Useful SSH commands
```sh
# Package management
apk add <package>          # install package
apk list --installed       # list installed packages
apk search <keyword>       # search packages

# WiFi
uci get wireless.@wifi-iface[0].ssid   # get 2.4GHz SSID
uci set wireless.@wifi-iface[0].ssid=MySSID
uci commit wireless
wifi reload

# Network
ubus call network.interface.wan status   # WAN status (JSON)
ip addr                                  # all interfaces
cat /proc/net/dev                        # traffic stats

# System
cat /proc/loadavg          # CPU load
cat /proc/meminfo          # RAM usage
cat /sys/class/thermal/thermal_zone0/temp   # temp (÷1000 = °C)
df -h /mnt/usb             # USB disk usage
```

---

## 6. ODU (Outdoor Unit) Details

| Property | Value |
|----------|-------|
| Model | Airtel ODU (AOD4101ZY) |
| Admin panel | http://192.168.10.1 |
| CGI API | http://192.168.10.1/cgi-bin/odu_api.sh |
| Web server | mini_httpd |

### ODU dashboard fields (from CGI)
| CGI field | Meaning |
|-----------|---------|
| `rat_cur` | Current RAT (e.g. "4/5G NR") |
| `rat_val` | Mode number: 19=Auto, 3=4G only, 11=5G only |
| `uptime_min` | Uptime in minutes |
| `reg` | 2G/3G registration state ("1" = registered) |
| `c5greg` | 5G NR registration state ("1" = registered) |
| `cereg` | 4G LTE registration state ("1" = registered) |
| `clat_ip` | CLAT IPv4 address (non-empty = internet up) |
| `cwmp_enabled` | CWMP/TR-069 state (0 = disabled = good) |
| `wan_ipv6` | WAN IPv6 address |
| `lan_ip` | ODU LAN IP |

---

## 7. Files in This Repo

```
C:\Mugunth\
│
├── dashboard/
│   ├── idu_dashboard.html    ← IDU web dashboard (upload to /www/dashboard.html)
│   ├── odu_dashboard.html    ← ODU web dashboard (upload to /www/dashboard.html on ODU)
│   └── nas.html              ← NAS file browser  (upload to /www/nas.html)
│
├── device/
│   ├── idu_api.sh            ← IDU CGI backend   (upload to /www/cgi-bin/idu_api.sh)
│   └── nas_api.sh            ← NAS CGI backend   (upload to /www/cgi-bin/nas_api.sh)
│
├── scripts/
│   ├── deploy_nas.py         ← Deploy NAS (nas.html + nas_api.sh + idu_dashboard.html)
│   ├── inject_idu_dashboard.py ← Deploy IDU dashboard only
│   ├── _install_nas.py       ← Install ksmbd + USB packages via apk (run once)
│   ├── _fix_odu_api.py       ← Patch ODU CGI (PATH fix + cwmp JSON newline fix)
│   ├── _upload_idu_api.py    ← Upload idu_api.sh to IDU
│   ├── _check_idu_cgi.py     ← Test IDU CGI endpoints
│   ├── _check_nas.py         ← Test NAS CGI endpoints
│   └── _debug_odu.py         ← Debug ODU CGI responses
│
└── refs/                     ← Git submodules (reference repos)
    ├── AOD4101ZY/            ← HelloNetCraft: Airtel ODU info
    ├── idu-unlock/           ← wpfyorg: IDU unlock guide
    ├── Airfiber_Unlock/      ← abhigyan17: Airfiber unlock
    └── unlock-airtel-router/ ← sanidhyy: Airtel router unlock
```

---

## 8. How to Re-deploy After Changes

### Deploy everything to IDU
```powershell
cd C:\Mugunth
python scripts\deploy_nas.py
# Uploads: nas.html, nas_api.sh, idu_dashboard.html
```

### Deploy IDU dashboard only
```powershell
python scripts\inject_idu_dashboard.py
```

### SSH into IDU manually
```powershell
ssh root@192.168.1.1
# password: Admin@123
```

### SSH into ODU manually
```powershell
ssh admin@192.168.10.1
# password: AZYODBAF00044376
```

---

## 9. Known Issues & Fixes Applied

| Issue | Root cause | Fix applied |
|-------|-----------|-------------|
| ODU IP changed to 192.168.10.1 after reboot | ODU firmware reset to new default LAN IP (was 192.168.0.1) | Set IDU WAN static to 192.168.10.100/24, gateway 192.168.10.1 via UCI |
| ODU IPv4 ARP broken after power cycle | ODU ARP responder crashed; only IPv6 NDP worked | Used PC→IDU(SSH)→nc→ODU(SSH) jump chain to diagnose; fixed by correcting WAN subnet |
| ODU dashboard showed all "—" | 3 bugs at once (see below) | Fixed in odu_dashboard.html |
| `fetch()` failed on ODU page | Chromium Private Network Access API blocks fetch() between private IPs | Replaced all `fetch()` with `XMLHttpRequest` |
| `ip` command not found in ODU CGI | mini_httpd runs with minimal PATH, /sbin not included | Added `export PATH=/sbin:/usr/sbin:/bin:/usr/bin:$PATH` to CGI |
| cwmp_enabled broke JSON | `ccctest` output embedded `\n` inside the value | Piped through `tr -d "\r\n"` |
| SFTP fails on IDU Dropbear | Dropbear doesn't support SFTP subsystem | Upload via `cat > /path` over raw SSH exec_command |
| base64 not on IDU busybox | busybox build omits base64 | Send raw binary via stdin instead |
| Shell scripts errored on IDU | Windows CRLF line endings (\\r\\n) in .sh files | Strip in Python: `content.replace(b'\r\n', b'\n')` |
| WiFi settings inputs were white | Browser default styling overriding dark theme | Added `-webkit-box-shadow` autofill override + `appearance:none` |
| `opkg` not found on IDU | OpenWrt 25.12.7 switched to `apk` (Alpine package manager) | Use `apk add` instead |

---

## 10. Repo

**GitHub:** https://github.com/mu-ki/AirtelODU-x-JioIDU
