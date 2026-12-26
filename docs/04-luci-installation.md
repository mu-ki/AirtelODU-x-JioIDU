# LuCI Installation

LuCI (OpenWrt web UI) is **partially pre-installed** on the vendor firmware but `uhttpd` (its web server)
is not. The standard `opkg install luci` doesn't work because the OpenWrt 21.02.7 package feeds
for `aarch64_cortex-a55_neon-vfpv4` are offline. This guide shows the working workaround.

---

## What's Already on the Device

```
/usr/lib/lua/luci/           ← LuCI Lua runtime (dispatcher, CGI launcher, etc.)
/www/cgi-bin/luci            ← LuCI CGI entry point (136 bytes)
/www/luci-static/resources/  ← JS/CSS resources
```

LuCI's backend (`rpcd` with `luci.so`) is running. Only the Bootstrap theme templates are missing.

---

## Installation Steps

### Step 1 — Symlink LuCI CGI into mini_httpd web root

mini_httpd serves from `/usr/shared/web`, not `/www`. Symlink:
```bash
ln -sf /www/cgi-bin/luci /usr/shared/web/cgi-bin/luci
ln -sf /www/luci-static /usr/shared/web/luci-static
```
Or run:
```powershell
python scripts/install_luci.py
```

### Step 2 — Download Bootstrap theme from GitHub

The device has internet (Jio 5G). Download the theme templates directly:
```bash
mkdir -p /usr/lib/lua/luci/view/themes/bootstrap
mkdir -p /www/luci-static/bootstrap

# Template files
cd /usr/lib/lua/luci/view/themes/bootstrap
wget -q https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02/themes/luci-theme-bootstrap/luasrc/view/themes/bootstrap/header.htm
wget -q https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02/themes/luci-theme-bootstrap/luasrc/view/themes/bootstrap/footer.htm
wget -q https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02/themes/luci-theme-bootstrap/luasrc/view/themes/bootstrap/sysauth.htm

# Static assets
cd /www/luci-static/bootstrap
wget -q https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02/themes/luci-theme-bootstrap/htdocs/luci-static/bootstrap/cascade.css
wget -q https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02/themes/luci-theme-bootstrap/htdocs/luci-static/bootstrap/mobile.css

# sysauth.js (new JS-based LuCI needs this)
mkdir -p /www/luci-static/resources/view/bootstrap
wget -q -O /www/luci-static/resources/view/bootstrap/sysauth.js \
  https://raw.githubusercontent.com/openwrt/luci/openwrt-21.02/themes/luci-theme-bootstrap/htdocs/luci-static/resources/view/bootstrap/sysauth.js
```

Or run:
```powershell
python scripts/install_bootstrap_theme.py
```

### Step 3 — Configure UCI theme

```bash
uci set luci.themes=internal
uci set luci.themes.Bootstrap='/luci-static/bootstrap'
uci set luci.main.mediaurlbase='/luci-static/bootstrap'
uci commit luci
```

### Step 4 — Set root password for LuCI login

LuCI authenticates as `root` via rpcd. The device has no `root` user — only `admin` (UID 0).
Sync admin's password hash to root's shadow entry:

```bash
ADMIN_HASH=$(awk -F: '$1=="admin"{print $2}' /etc/shadow)
sed -i "s|^root:[^:]*:|root:${ADMIN_HASH}:|" /etc/shadow
# Add root to /etc/passwd if missing
grep -q '^root:' /etc/passwd || echo "root:x:0:0:root:/root:/bin/sh" >> /etc/passwd
/etc/init.d/rpcd restart
```

Or run:
```powershell
python scripts/sync_root_shadow.py
```

---

## Accessing LuCI

URL: `http://192.168.10.1/cgi-bin/luci/`  
Username: `root`  
Password: *same as admin password (device serial number)*

---

## Persistence Across Reboots

Add to `/etc/rc.local`:
```sh
[ -e /usr/shared/web/cgi-bin/luci ] || ln -sf /www/cgi-bin/luci /usr/shared/web/cgi-bin/luci
[ -e /usr/shared/web/luci-static ] || ln -sf /www/luci-static /usr/shared/web/luci-static
```

---

## LuCI Features Available

The vendor firmware includes custom LuCI modules:
- **Band Manager** — set/lock LTE/NR bands
- **Cell Lock** — lock to specific PCI/EARFCN
- **SMS Gateway** — read/send SMS via device SIM
- **Cellular Status** widget on Overview page
- **CPU & Temperature** widgets
