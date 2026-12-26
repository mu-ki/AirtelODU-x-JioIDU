#!/bin/sh
# ODU CGI API backend for the Mugunth ODU dashboard
# Deploy to: /www/cgi-bin/odu_api.sh  (chmod +x)
# Access via: http://192.168.10.1/cgi-bin/odu_api.sh?cmd=status

echo "Content-Type: application/json"
echo "Access-Control-Allow-Origin: *"
echo ""

# Parse query string
QUERY_STRING="${QUERY_STRING:-}"
get_param() {
    echo "$QUERY_STRING" | tr '&' '\n' | grep "^$1=" | head -1 | cut -d= -f2- | \
        sed 's/+/ /g; s/%\([0-9A-Fa-f][0-9A-Fa-f]\)/\\x\1/g' | xargs -0 printf '%b'
}

CMD=$(get_param cmd)
[ -z "$CMD" ] && CMD="status"

case "$CMD" in
    status)
        # Uptime
        UPTIME_RAW=$(cat /proc/uptime 2>/dev/null | awk '{print $1}')
        UPTIME_SECS=${UPTIME_RAW%.*}
        UPTIME_H=$((UPTIME_SECS / 3600))
        UPTIME_M=$(( (UPTIME_SECS % 3600) / 60 ))
        UPTIME="${UPTIME_H}h ${UPTIME_M}m"

        # RAT mode
        RAT_VAL=$(mipc_wan_cli --nw_get_rat 2>/dev/null | grep -i 'current:' | sed 's/.*current:[[:space:]]*//')
        RAT_MODE=$(mipc_wan_cli --nw_get_rat 2>/dev/null | grep -i 'RAT Mode Value:' | awk '{print $NF}')

        # Registration
        CEREG_OUT=$(mipc_wan_cli --at_cmd AT+CEREG? 2>/dev/null | tr -d '\r')
        CEREG_STAT=$(echo "$CEREG_OUT" | sed -n 's/.*+CEREG: *[0-9]*,\([0-9]*\).*/\1/p')
        C5GREG_OUT=$(mipc_wan_cli --at_cmd AT+C5GREG? 2>/dev/null | tr -d '\r')
        C5GREG_STAT=$(echo "$C5GREG_OUT" | sed -n 's/.*+C5GREG: *[0-9]*,\([0-9]*\).*/\1/p')

        REG_STATE="unregistered"
        [ "$CEREG_STAT" = "1" ] && REG_STATE="registered_4g"
        [ "$CEREG_STAT" = "5" ] && REG_STATE="roaming_4g"
        [ "$C5GREG_STAT" = "1" ] && REG_STATE="registered_5g"
        [ "$C5GREG_STAT" = "5" ] && REG_STATE="roaming_5g"

        # Operator
        OPERATOR=$(mipc_wan_cli --at_cmd AT+COPS? 2>/dev/null | tr -d '\r' | \
            sed -n 's/.*+COPS:.*,"[^"]*","\([^"]*\)".*/\1/p' | head -1)
        [ -z "$OPERATOR" ] && OPERATOR="Unknown"

        # WAN IPv6
        WAN_V6=$(ip addr show dev ccmni1 2>/dev/null | grep 'inet6' | grep -v 'link' | awk '{print $2}' | head -1)
        [ -z "$WAN_V6" ] && WAN_V6="none"

        # LAN IP
        LAN_IP=$(ip addr show dev br0 2>/dev/null | grep 'inet ' | awk '{print $2}' | head -1)

        # CLAT IP
        CLAT_IP=$(ip addr show dev 464-clatd 2>/dev/null | grep 'inet ' | awk '{print $2}' | head -1)
        [ -z "$CLAT_IP" ] && CLAT_IP="none"

        # Internet check
        INTERNET="false"
        ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1 && INTERNET="true"

        # CWMP status
        CWMP_ENABLED=$(ccctest -f /proc/self/fd/0 2>/dev/null <<EOF
RDMNAME config;
REQUEST;
SEL InternetGatewayDevice.ManagementServer;
GET EnableCWMP;
SEND;
EOF
)
        CWMP_VAL=$(echo "$CWMP_ENABLED" | grep -i 'value=' | awk -F= '{print $2}' | tr -d ' ')
        CWMP_STATUS="disabled"
        [ "$CWMP_VAL" = "1" ] && CWMP_STATUS="enabled (WARNING)"

        printf '{"ok":true,"uptime":"%s","rat":"%s","rat_mode":%s,"reg_state":"%s","operator":"%s","wan_v6":"%s","lan_ip":"%s","clat_ip":"%s","internet":%s,"cwmp":"%s"}\n' \
            "$UPTIME" "$RAT_VAL" "${RAT_MODE:-0}" "$REG_STATE" "$OPERATOR" \
            "$WAN_V6" "$LAN_IP" "$CLAT_IP" "$INTERNET" "$CWMP_STATUS"
        ;;

    set_rat)
        RAT=$(get_param rat)
        # Valid values: 3=4G only, 11=5G only, 19=Auto 4G/5G
        case "$RAT" in
            3|11|19)
                mipc_wan_cli --nw_set_rat "$RAT" 2>/dev/null
                sleep 2
                mipc_wan_cli --data_call_act '{"apn":"jionet","ip_type":3,"roaming_type":3,"auth_type":0,"username":"","password":"","bearer_bitmask":"0xfffdffff","mtu":1500,"mode":1}' 2>/dev/null &
                echo '{"ok":true}'
                ;;
            *)
                echo '{"ok":false,"error":"Invalid RAT value. Use 3=4G, 11=5G, 19=Auto"}'
                ;;
        esac
        ;;

    set_apn)
        APN=$(get_param apn)
        if [ -n "$APN" ]; then
            mipc_wan_cli --apn_ia_set "apn=$APN" 2>/dev/null
            sleep 1
            mipc_wan_cli --data_call_act "{\"apn\":\"$APN\",\"ip_type\":3,\"roaming_type\":3,\"auth_type\":0,\"username\":\"\",\"password\":\"\",\"bearer_bitmask\":\"0xfffdffff\",\"mtu\":1500,\"mode\":1}" 2>/dev/null &
            echo '{"ok":true}'
        else
            echo '{"ok":false,"error":"APN parameter required"}'
        fi
        ;;

    set_led)
        COLOR=$(get_param color)
        case "$COLOR" in
            green|blue|red|amber|white|off)
                /usr/bin/set_led.sh "$COLOR" 2>/dev/null
                echo '{"ok":true}'
                ;;
            *)
                echo '{"ok":false,"error":"Invalid color. Use: green, blue, red, amber, white, off"}'
                ;;
        esac
        ;;

    reconnect)
        /usr/bin/universal_cpe_unlock.sh >/tmp/reconnect.log 2>&1 &
        echo '{"ok":true,"message":"Reconnect started in background. Check back in 30 seconds."}'
        ;;

    fix_routes)
        /usr/bin/clat_hotplug.sh >/tmp/clat.log 2>&1 &
        echo '{"ok":true,"message":"CLAT route fix started."}'
        ;;

    interfaces)
        IFACE_DATA=$(ip addr 2>/dev/null | sed 's/"/\\"/g')
        ROUTE_DATA=$(ip route 2>/dev/null | sed 's/"/\\"/g')
        ROUTE6_DATA=$(ip -6 route 2>/dev/null | sed 's/"/\\"/g')
        printf '{"ok":true,"interfaces":"%s","routes":"%s","routes6":"%s"}\n' \
            "$(echo "$IFACE_DATA" | tr '\n' '|')" \
            "$(echo "$ROUTE_DATA" | tr '\n' '|')" \
            "$(echo "$ROUTE6_DATA" | tr '\n' '|')"
        ;;

    *)
        echo '{"ok":false,"error":"Unknown command. Available: status, set_rat, set_apn, set_led, reconnect, fix_routes, interfaces"}'
        ;;
esac
