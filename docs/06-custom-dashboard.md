# Custom ODU Dashboard

A dark-themed single-page web app deployed directly to the ODU's flash,
accessible at `http://192.168.10.1/dashboard.html`.

---

## Screenshots / Features

### Sections
1. **Header bar** — Device name, uptime, signal bars icon
2. **Link Status** — Operator, RAT mode, signal (RSRP/SINR), WAN IP, registration state
3. **Live Speedtest** — Cloudflare speed.cloudflare.com (latency, download, upload)
4. **Network Lock** — Toggle RAT mode (Auto / 4G only / 5G only)
5. **APN & Data Settings** — Live APN editor with one-click apply and reconnect
6. **Interfaces & Routes** — Live `ip addr` / `ip route` output
7. **LED Control** — Color swatches (Green / Blue / Amber / Red / White / Off)
8. **CWMP Status** — Shows if ACS is blocked (Airtel remote management disabled)

---

## Files

| File | Deployed to |
|------|-------------|
| `dashboard/odu_dashboard.html` | `/www/dashboard.html` |
| `device/odu_api.sh` | `/www/cgi-bin/odu_api.sh` |
| (symlinks) | `/usr/shared/web/dashboard.html`, `/usr/shared/web/cgi-bin/odu_api.sh` |

---

## CGI API

`/cgi-bin/odu_api.sh?cmd=<command>[&param=<value>]`

| Command | Params | Returns |
|---------|--------|---------|
| `status` | — | JSON: uptime, operator, rat, rsrp, sinr, wan_v6, lan_ip, clat_ip, cwmp |
| `set_rat` | `rat=19\|3\|11` | `{"ok":true}` |
| `set_apn` | `apn=jionet` | `{"ok":true}` |
| `set_led` | `color=green\|blue\|amber\|red\|white\|off` | `{"ok":true}` |
| `reconnect` | — | `{"ok":true}` (triggers `universal_cpe_unlock.sh` in bg) |
| `fix_routes` | — | `{"ok":true}` (triggers `clat_hotplug.sh` in bg) |

---

## Deploy

```powershell
python scripts/inject_dashboard.py
```

The script:
1. Patches `dashboard/odu_dashboard.html` — replaces mock `oduApi()` stub with real `fetch()`
2. Uploads HTML to `/www/dashboard.html` via SCP/SSH
3. Uploads `odu_api.sh` CGI to `/www/cgi-bin/odu_api.sh`, sets `chmod +x`
4. Creates symlinks into `/usr/shared/web/` so mini_httpd serves them
5. Adds persistence to `/etc/rc.local`

---

## Persistence

After reboot, the files are in `/www/` (eMMC overlay — survives reboots). The symlinks are
re-created by `rc.local`:
```sh
[ -e /usr/shared/web/dashboard.html ] || ln -sf /www/dashboard.html /usr/shared/web/dashboard.html
[ -e /usr/shared/web/cgi-bin/odu_api.sh ] || ln -sf /www/cgi-bin/odu_api.sh /usr/shared/web/cgi-bin/odu_api.sh
```

---

## Customization

The dashboard title and appearance:
- Title: **"Mugunth ODU"** — change `DASHBOARD_TITLE` in `odu_dashboard.html` line 7
- Primary color: `#1DB954` (green) — adjust CSS variable `--accent` in `:root`
- Background: `#0d0f14` — adjust `--bg` in `:root`
