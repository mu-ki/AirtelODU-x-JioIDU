# Smart LED Status

The AOD450 / NR7002 has an RGB LED array controlled via sysfs at:
```
/sys/class/leds/led_5g_red/brightness
/sys/class/leds/led_5g_green/brightness
/sys/class/leds/led_5g_blue/brightness
```

---

## LED Color Scheme

| Condition | Color | Meaning |
|-----------|-------|---------|
| Registered on 5G NR | 🟢 Green | 5G connected |
| Registered on 4G LTE only | 🔵 Blue | 4G connected |
| Registered but no internet (no CLAT/WAN) | 🟡 Amber | Backhaul issue |
| Not registered (no signal) | 🔴 Red | No signal |

---

## LED Control Script

The `/usr/bin/set_led.sh` script on the device:
```bash
#!/bin/sh
# set_led.sh <color>
# Colors: green, blue, amber, red, white, off

COLOR=${1:-off}

# Turn all off first
echo 0 > /sys/class/leds/led_5g_red/brightness
echo 0 > /sys/class/leds/led_5g_green/brightness
echo 0 > /sys/class/leds/led_5g_blue/brightness

case "$COLOR" in
  green)  echo 255 > /sys/class/leds/led_5g_green/brightness ;;
  blue)   echo 255 > /sys/class/leds/led_5g_blue/brightness ;;
  red)    echo 255 > /sys/class/leds/led_5g_red/brightness ;;
  amber)  echo 255 > /sys/class/leds/led_5g_red/brightness
          echo 128 > /sys/class/leds/led_5g_green/brightness ;;
  white)  echo 255 > /sys/class/leds/led_5g_red/brightness
          echo 255 > /sys/class/leds/led_5g_green/brightness
          echo 255 > /sys/class/leds/led_5g_blue/brightness ;;
  off)    ;; # already off
esac
```

---

## Automatic Status Script

`/usr/bin/led_status.sh` reads modem registers and updates the LED every 30 seconds via cron.

**How it works:**

1. Reads `AT+C5GREG?` via `mipc_wan_cli --at_cmd AT+C5GREG?`
   - `+C5GREG: 0,1` → stat=1 means registered on 5G
2. Reads `AT+CEREG?` via `mipc_wan_cli --at_cmd AT+CEREG?`
   - `+CEREG: 0,1` → stat=1 means registered on 4G
3. Checks `mipc_wan_cli --nw_get_rat` for `Current:` line
4. Checks internet by pinging `1.1.1.1` via CLAT
5. Sets LED color accordingly

**Deploy:**
```powershell
python scripts/deploy_led_status.py
```

**Cron entry added (`/etc/crontabs/root`):**
```
*/1 * * * * for i in 1 2; do /usr/bin/led_status.sh; sleep 30; done
```
(Runs at 0s and 30s each minute)

**Persist on reboot (`/etc/rc.local`):**
```sh
crond -b
/usr/bin/led_status.sh &
```

---

## Troubleshooting

### LED not changing
```bash
# Check if cron is running
ps | grep crond

# Start cron if missing
crond -b

# Run manually
/usr/bin/led_status.sh

# Test AT commands
mipc_wan_cli --at_cmd AT+CEREG?
mipc_wan_cli --at_cmd AT+C5GREG?
mipc_wan_cli --nw_get_rat
```

### Common AT command pitfalls
- ❌ `mipc_wan_cli --at_cmd 'AT+CEREG?'` (single quotes BREAK this tool)
- ✅ `mipc_wan_cli --at_cmd AT+CEREG?` (no quotes around AT command)
