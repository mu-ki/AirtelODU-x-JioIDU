#!/bin/sh
# Smart LED status for Airtel AOD450 / Zyxel NR7002
# Deploy to: /usr/bin/led_status.sh
# Run via cron: */1 * * * * for i in 1 2; do /usr/bin/led_status.sh; sleep 30; done
#
# LED colors:
#   GREEN  = 5G NR connected + internet
#   BLUE   = 4G LTE only + internet
#   AMBER  = Registered but no internet
#   RED    = No signal / not registered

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
        white) echo 255 > /sys/class/leds/led_5g_red/brightness   2>/dev/null
               echo 255 > /sys/class/leds/led_5g_green/brightness 2>/dev/null
               echo 255 > /sys/class/leds/led_5g_blue/brightness  2>/dev/null ;;
    esac
}

# Read 5G NR registration status
# NOTE: Do NOT put single quotes around AT command — mipc_wan_cli won't parse them
C5GREG_OUT=$(mipc_wan_cli --at_cmd AT+C5GREG? 2>/dev/null | tr -d '\r')
C5GREG_STAT=$(echo "$C5GREG_OUT" | sed -n 's/.*+C5GREG: *[0-9]*,\([0-9]*\).*/\1/p')

# Read 4G LTE registration status
CEREG_OUT=$(mipc_wan_cli --at_cmd AT+CEREG? 2>/dev/null | tr -d '\r')
CEREG_STAT=$(echo "$CEREG_OUT" | sed -n 's/.*+CEREG: *[0-9]*,\([0-9]*\).*/\1/p')

# Check registration
# stat values: 0=not registered, 1=home, 2=searching, 3=denied, 5=roaming
ON_5G=0
ON_4G=0

[ "$C5GREG_STAT" = "1" ] || [ "$C5GREG_STAT" = "5" ] && ON_5G=1
[ "$CEREG_STAT" = "1" ]  || [ "$CEREG_STAT" = "5" ]  && ON_4G=1

# Check internet via CLAT (ping IPv4 through 464-clatd)
INTERNET=0
if ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1; then
    INTERNET=1
fi

# Decision tree
if [ "$ON_5G" = "1" ] && [ "$INTERNET" = "1" ]; then
    set_led green
elif [ "$ON_4G" = "1" ] && [ "$INTERNET" = "1" ]; then
    set_led blue
elif [ "$ON_5G" = "1" ] || [ "$ON_4G" = "1" ]; then
    # Registered but no internet (CLAT down, PDN issue)
    set_led amber
else
    # No signal or not registered
    set_led red
fi
