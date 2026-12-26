# Hardware Overview

## Device Identification

| Field | Value |
|-------|-------|
| Airtel name | AOD450 / AOD4101ZY |
| OEM | Zyxel NR7002 / MitraStar F4101 |
| SoC | MediaTek MT6890 / T750 (ARM64 / aarch64) |
| Modem | Quectel RG500L-ARS (CCCI/MIPC interface) |
| Firmware base | OpenWrt 21.02.7 (r16847-f8282da11e) |
| Kernel | 5.4.238-svn29805 |
| Flash | eMMC with 10.4 MB overlay partition |
| Switch | AN8855 (5-port Gigabit) |

## Default Network Config
- **LAN IP:** `192.168.10.1`
- **DHCP range:** `192.168.10.100–125`
- **Admin username:** `admin`
- **Admin password:** Serial number printed on device label (e.g. `AZYODBAF00044376`)

## Key Binaries on Device
| Binary | Purpose |
|--------|---------|
| `/usr/bin/mipc_wan_cli` | Modem control (data calls, AT commands, SIM) |
| `/usr/bin/ccctest` | Read/write TR-069 / RDM parameters |
| `/usr/bin/hachi` | Watchdog — reboots if `cm` or `ztr69` disappear |
| `/usr/bin/ztr69` | TR-069 CWMP client (Airtel ACS agent) |
| `/usr/sbin/dropbear` | SSH server (Dropbear 2022.82) |
| `/usr/bin/mini_httpd` | Stock web server (serves `/usr/shared/web`) |
| `/usr/bin/set_led.sh` | RGB LED control via sysfs |

## Important Paths
| Path | Purpose |
|------|---------|
| `/etc/IPP_file/udhcpd.conf` | DHCP server config |
| `/etc/dnsmasq.conf` | DNS config |
| `/etc/rc.local` | Startup scripts |
| `/etc/mycert/ssh.rsa` | Dropbear host key |
| `/sys/class/leds/led_5g_{red,green,blue}/brightness` | LED control |
| `/proc/uptime` | System uptime |
| `/www/` | OpenWrt web root (LuCI files) |
| `/usr/shared/web/` | Stock Airtel web root (mini_httpd) |

## SSH Access
SSH is **not enabled by default**. Enable via:
1. Web UI: `http://192.168.10.1/cgi-bin/RemMagSSH.cgi` (after login)
2. Script: `python scripts/do_enable_ssh.py`

After enabling:
```bash
ssh -o HostKeyAlgorithms=+ssh-rsa admin@192.168.10.1
# or
ssh -o StrictHostKeyChecking=no admin@192.168.10.1
```
