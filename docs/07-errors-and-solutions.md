# Errors and Solutions

A complete log of every significant error encountered during the unlock process, with root-cause analysis and fixes.

---

## Error 1 — All Ports Closed After `odu.py deploy`

**Symptom:**
After running `odu.py deploy --apply`, the ODU became completely unreachable:
- SSH: Connection refused
- Ping: No reply
- HTTP: Connection refused

**Root Cause:**
`deploy` reconfigured the DHCP server to serve `192.168.0.x` range (gateway `192.168.0.1`).
The PC received a `192.168.0.100/24` lease — but `br0`'s actual IP was still `192.168.10.1`.
PC's default route pointed to `192.168.0.1` which didn't exist. No IP was reachable.

```
Before deploy:
  br0:    192.168.10.1/24
  DHCP:   192.168.10.100-125, gateway 192.168.10.1  ← consistent

After deploy:
  br0:    192.168.10.1/24   ← NOT changed by deploy
  DHCP:   192.168.0.100-125, gateway 192.168.0.1  ← changed by deploy, but gateway unreachable!
```

**Diagnosis:**
Backup state files (`ip_route_v4.txt`, `udhcpd.conf.bak`) in `AOD4101ZY/diagnostics/` showed
the mismatch.

**Fix Step 1 — Regain Access:**
Manually set PC to static IP `192.168.10.200/24`, gateway `192.168.10.1`:
```
IP:      192.168.10.200
Mask:    255.255.255.0
Gateway: 192.168.10.1
DNS:     1.1.1.1
```
SSH now worked: `ssh -o StrictHostKeyChecking=no admin@192.168.10.1`

**Fix Step 2 — Add secondary IP to `br0`:**
```python
# scripts/fix_lan_ip.py
commands = [
    "ip addr add 192.168.0.1/24 dev br0",
    # Persist:
    "sed -i '/^exit 0/i ip addr add 192.168.0.1/24 dev br0 2>/dev/null || true' /etc/rc.local",
]
```
After fix: `br0` has both `192.168.10.1` AND `192.168.0.1` → both subnets reachable.

**Lesson:** When `odu.py deploy` changes the DHCP subnet, it does NOT change `br0`'s IP.
Always run `fix_lan_ip.py` immediately after deploy.

---

## Error 2 — SSH Heredoc Timed Out

**Symptom:**
```
TimeoutError: Command timed out after 15 seconds
```
When running a large multi-line heredoc over SSH.

**Root Cause:**
The SSH command string was 800+ characters. The odu.py transport wraps it in `cmd.exe /c`
with `SSH_ASKPASS` trick, hitting the Windows command line limit.

**Fix:**
Instead of one giant heredoc, split into multiple individual SSH commands, each small:
```python
commands = [
    "ip addr add 192.168.0.1/24 dev br0",
    "sed -i '/^exit 0/i ...' /etc/rc.local",
]
for cmd in commands:
    result = transport.run(cmd, timeout=15)
```

---

## Error 3 — `scp` Password Prompt Hung on Windows

**Symptom:**
```
scp: Command hung waiting for password input
```
Windows OpenSSH's `scp` does not support `SSHPASS` environment variable.

**Fix:**
Use odu.py's `OduTransport.upload_file()` method which uses `SSH_ASKPASS` trick:
```python
# Creates a temporary .cmd file with the password, sets SSH_ASKPASS
# Then calls scp/ssh with DISPLAY=1 (forces askpass binary)
transport.upload_file(local_path, remote_path)
```

---

## Error 4 — Jio Data Call Dropped After Reboot

**Symptom:**
After reboot, pings to `8.8.8.8` failed. `ip addr show dev ccmni1` showed no IPv6 address.

**Root Cause:**
The `universal_cpe_unlock.sh` data call setup is a one-shot script. After reboot, it doesn't
auto-reconnect because the carrier-side PDN session expired.

**Fix:**
Re-run the unlock script:
```python
# scripts/reconnect_wan.py
transport.run("/usr/bin/universal_cpe_unlock.sh 2>&1 | tail -30", timeout=90)
```

Verifier: Wait 15–20 seconds then check:
```bash
ip addr show dev ccmni1   # Should have 2409:... address
ping -c 3 8.8.8.8         # Should succeed
```

---

## Error 5 — `opkg install luci` 404 Errors

**Symptom:**
```
Downloading https://downloads.openwrt.org/releases/21.02.7/packages/aarch64_cortex-a55_neon-vfpv4/...
wget: server returned error: HTTP/1.1 404 Not Found
```

**Root Cause:**
OpenWrt 21.02.7 for `aarch64_cortex-a55_neon-vfpv4` is an unusual architecture target. The
pre-built `.ipk` packages for this exact variant are not in the CDN anymore.

**Fix:**
LuCI CGI is already on the device at `/www/cgi-bin/luci`. Use symlinks instead of opkg:
1. Symlink into mini_httpd's web root
2. Download only Bootstrap theme files from GitHub (smaller download, no package manager)

See [04-luci-installation.md](04-luci-installation.md) for the complete workaround.

---

## Error 6 — LuCI Shows "No Valid Theme Found"

**Symptom:**
Navigating to `/cgi-bin/luci/` showed a plain white page with:
```
No valid theme found, please check your configuration.
```

**Root Cause:**
`/usr/lib/lua/luci/view/themes/bootstrap/` directory was missing or empty.

**Fix:**
Download the Bootstrap theme `header.htm`, `footer.htm`, `sysauth.htm` from GitHub:
```python
# scripts/install_bootstrap_theme.py
GITHUB_RAW = "https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02"
files = ["header.htm", "footer.htm", "sysauth.htm"]
# downloads to /usr/lib/lua/luci/view/themes/bootstrap/
```

---

## Error 7 — LuCI "403 Forbidden" on Login Page

**Symptom:**
LuCI login page showed but clicking Login returned HTTP 403.
Browser console showed: `GET /luci-static/resources/view/bootstrap/sysauth.js 403`

**Root Cause:**
`sysauth.js` was missing from `/www/luci-static/resources/view/bootstrap/`.

**Fix:**
Download from GitHub:
```bash
wget -O /www/luci-static/resources/view/bootstrap/sysauth.js \
  https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02/themes/luci-theme-bootstrap/htdocs/luci-static/resources/view/bootstrap/sysauth.js
```

---

## Error 8 — LuCI "Invalid Username or Password"

**Symptom:**
LuCI login page accepted `root` + correct password but showed:
```
Invalid username or password!
```

**Root Cause:**
rpcd's LuCI auth plugin authenticates against `/etc/shadow` for user `root`.
The device has only `admin` in `/etc/shadow` and no `root` entry.

**Fix:**
Copy admin's hash to root (see `scripts/sync_root_shadow.py`):
```bash
ADMIN_HASH=$(awk -F: '$1=="admin"{print $2}' /etc/shadow)
sed -i "s|^root:[^:]*:|root:${ADMIN_HASH}:|" /etc/shadow
# or if root line doesn't exist:
echo "root:${ADMIN_HASH}:19000:0:99999:7:::" >> /etc/shadow
grep -q '^root:' /etc/passwd || echo "root:x:0:0:root:/root:/bin/sh" >> /etc/passwd
/etc/init.d/rpcd restart
```

---

## Error 9 — Smart LED Not Changing

**Symptom:**
LED stayed solid white/blue regardless of network state.

**Root Cause:**
`mipc_wan_cli --at_cmd 'AT+CEREG?'` with **single quotes** returned empty output.
The shell treated the single-quoted string as a single argument including the quotes in
the AT command string, which the modem didn't recognise.

**Fix:**
Remove single quotes from AT commands:
```sh
# WRONG:
mipc_wan_cli --at_cmd 'AT+CEREG?'   # → empty output

# CORRECT:
mipc_wan_cli --at_cmd AT+CEREG?     # → +CEREG: 0,1
```

---

## Error 10 — Dashboard Shows "OFFLINE"

**Symptom:**
Navigating to `http://192.168.10.1/dashboard.html` showed all values as "OFFLINE".

**Root Cause:**
PC was set to static IP `192.168.10.200/24` from the earlier recovery step. The dashboard
was served from `192.168.10.1` but PC's gateway/DNS settings might differ.

**Fix:**
Reset PC to DHCP. After DHCP lease from ODU (should be `192.168.0.100/24`), the dashboard
at `http://192.168.0.1/dashboard.html` or `http://192.168.10.1/dashboard.html` both work.

---

## Quick Reference — Recovery Commands

```bash
# If completely locked out, set PC static IP:
# IP: 192.168.10.200, Mask: 255.255.255.0, GW: 192.168.10.1

# Fix LAN IP mismatch:
python scripts/fix_lan_ip.py

# Re-establish Jio data call:
python scripts/reconnect_wan.py

# Restart web server on ODU:
ssh admin@192.168.10.1 "killall mini_httpd; mini_httpd -C /etc/mini_httpd1.conf"

# Restart rpcd (LuCI auth):
ssh admin@192.168.10.1 "/etc/init.d/rpcd restart"
```
