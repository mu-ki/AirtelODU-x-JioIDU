# Step-by-Step Unlock Guide

## Overview
This guide takes you from a locked Airtel ODU to a fully unlocked device with Jio SIM support,
SSH access, CWMP disabled, and LuCI installed.

---

## Phase 1 — Enable SSH

### Method: RemMagSSH.cgi (no hardware access needed)

The stock Airtel firmware exposes a CGI endpoint to enable SSH from the LAN.

```powershell
# 1. Connect PC directly to ODU via Ethernet
# 2. PC gets DHCP from ODU (192.168.10.100-125)
# 3. Run:
python scripts/do_enable_ssh.py
```

What the script does:
1. `GET /cgi-bin/login.cgi` → extract hidden `id_SID_Reference` SID
2. Compute `MD5(password:sid)` → POST to login.cgi with `submitValue=2`
3. `GET /cgi-bin/RemMagSSH.cgi` → parse form
4. `POST` with `SSHAccessInterface=LAN, SSHservicePort=22, RemMagSSH_H=1`
5. Verify SSH port 22 is open (banner: `SSH-2.0-dropbear_2022.82`)

**Expected output:**
```
[+] Login OK: ['csrftoken', 'COOKIE_SESSION_KEY']
[+] SSH port 22 is OPEN! Banner: SSH-2.0-dropbear_2022.82
[+] Connect with: ssh -o HostKeyAlgorithms=+ssh-rsa admin@192.168.10.1
```

---

## Phase 2 — Disable CWMP/TR-069

### Why?
Airtel's ACS (Auto-Config Server) can push firmware updates, change settings, and re-lock the device remotely.

### Live disable (immediate, lost on reboot):
```bash
ssh admin@192.168.10.1
ccctest -f /proc/self/fd/0 <<'EOF'
RDMNAME config;
REQUEST;
SEL InternetGatewayDevice.ManagementServer;
SET EnableCWMP boolean 0;
SEND;
EOF
```

### Permanent disable (rc.local at boot):
Already handled by the toolkit's `deploy` command. Verifiable via:
```bash
ssh admin@192.168.10.1 "ccctest -f /proc/self/fd/0 <<EOF
RDMNAME config;
REQUEST;
SEL InternetGatewayDevice.ManagementServer;
GET EnableCWMP;
SEND;
EOF"
# Should return: Value=0
```

### ACS DNS sinkhole (belt-and-suspenders):
The toolkit adds to `/etc/dnsmasq.conf`:
```
address=/testacs.airtelbroadband.in/127.0.0.1
address=/verne.corteca.airtelbroadband.in/127.0.0.1
address=/gre.fwabng.airtelbroadband.in/127.0.0.1
```

### Firewall block:
```bash
iptables -I OUTPUT 1 -p tcp --dport 7547 -j DROP
ip6tables -I OUTPUT 1 -p tcp --dport 7547 -j DROP
```

---

## Phase 3 — Deploy AOD4101ZY Toolkit

The [HelloNetCraft/AOD4101ZY](https://github.com/HelloNetCraft/AOD4101ZY) toolkit is an exact match for this hardware.

```powershell
git clone https://github.com/HelloNetCraft/AOD4101ZY
cd AOD4101ZY

# Dry run first (safe)
python odu.py --ip 192.168.10.1 --password YOUR_SERIAL deploy

# Apply (live)
python odu.py --ip 192.168.10.1 --password YOUR_SERIAL deploy --apply
```

The deploy does 6 steps:
1. Neutralize carrier locks, GRE agents, switch QoS caps
2. Enable Dropbear SSH persistence
3. SIM selection, PLMN-lock recovery, data call setup
4. Firewall hardening (LAN-only management, TR-069 block)
5. DNS/DHCP reconfiguration + ACS sinkhole
6. 464XLAT alignment

> ⚠️ **IMPORTANT:** After deploy, the DHCP server is reconfigured to `192.168.0.x` range
> but `br0` stays at `192.168.10.1`. Run `fix_lan_ip.py` to resolve this.
> See [07-errors-and-solutions.md](07-errors-and-solutions.md).

---

## Phase 4 — Verify

```powershell
python odu.py --ip 192.168.10.1 --password YOUR_SERIAL verify
```

Expected: SSH ✓, LAN-only firewall ✓, cellular WAN ✓, DNS ✓, ACS blocked ✓

---

## Summary of What's Unlocked

| Feature | Before | After |
|---------|--------|-------|
| SSH access | ❌ disabled | ✅ Dropbear on port 22 |
| CWMP/ACS | ✅ active (Airtel control) | ❌ disabled + firewalled |
| Carrier lock | Airtel SIM only | ✅ Any SIM (Jio tested) |
| IPv4 internet | Airtel native | ✅ Jio via 464XLAT |
| IPv6 internet | Airtel native | ✅ Jio native |
| LuCI web UI | ❌ | ✅ at /cgi-bin/luci/ |
| Custom dashboard | ❌ | ✅ at /dashboard.html |
