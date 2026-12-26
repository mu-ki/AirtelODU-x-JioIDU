#!/bin/sh
# IDU CGI API backend for Mugunth IDU dashboard
# Deploy to: /www/cgi-bin/idu_api.sh  (chmod +x)

echo "Content-Type: application/json"
echo "Access-Control-Allow-Origin: *"
echo ""

get_param() {
  echo "${QUERY_STRING}" | tr '&' '\n' | grep "^$1=" | head -1 | cut -d= -f2-
}

CMD=$(get_param cmd)
[ -z "$CMD" ] && CMD="status"

j() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }

case "$CMD" in
  status)
    # Uptime
    UPTIME_RAW=$(awk '{print int($1)}' /proc/uptime)
    UPTIME_H=$((UPTIME_RAW / 3600))
    UPTIME_M=$(( (UPTIME_RAW % 3600) / 60 ))
    UPTIME="${UPTIME_H}h ${UPTIME_M}m"

    # Load average (instant, no sleep needed)
    LOAD=$(awk '{print $1}' /proc/loadavg)
    CPUS=$(grep -c '^processor' /proc/cpuinfo)
    CPU_PCT=$(awk "BEGIN{v=$LOAD/$CPUS*100; if(v>100)v=100; printf \"%.1f\",v}")

    # Memory
    MEM_TOTAL=$(awk '/MemTotal/{print $2}' /proc/meminfo)
    MEM_AVAIL=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
    MEM_USED=$((MEM_TOTAL - MEM_AVAIL))
    MEM_PCT=$(awk "BEGIN{printf \"%.0f\", ($MEM_USED/$MEM_TOTAL)*100}")
    MEM_USED_MB="${MEM_USED} kB"
    MEM_TOTAL_MB="${MEM_TOTAL} kB"

    # WAN via ubus (parse with grep/awk — no jsonfilter needed)
    WAN_RAW=$(ubus call network.interface.wan status 2>/dev/null)
    WAN_IPV4=$(echo "$WAN_RAW" | grep -o '"address": *"[0-9.]*"' | head -1 | grep -o '[0-9.]*\.[0-9.]*\.[0-9.]*\.[0-9.]*')
    WAN_GW=$(echo "$WAN_RAW" | grep '"nexthop"' | head -1 | grep -o '"[0-9.]*\.[0-9.]*\.[0-9.]*\.[0-9.]*"' | tr -d '"')
    WAN_DNS=$(echo "$WAN_RAW" | grep '"dns-server"' -A5 | grep '"[0-9]' | head -1 | grep -o '"[0-9.]*"' | tr -d '"')
    WAN_UP_RAW=$(echo "$WAN_RAW" | grep '"uptime"' | grep -o '[0-9]*')
    if [ -n "$WAN_UP_RAW" ] && [ "$WAN_UP_RAW" -gt 0 ] 2>/dev/null; then
      WH=$((WAN_UP_RAW / 3600)); WM=$(( (WAN_UP_RAW % 3600) / 60 ))
      WAN_UPTIME="${WH}h ${WM}m"
    else
      WAN_UPTIME="—"
    fi

    WAN6_RAW=$(ubus call network.interface.wan6 status 2>/dev/null)
    WAN_IPV6=$(ip addr show dev wan 2>/dev/null | grep 'inet6 2409' | awk '{print $2}' | head -1)
    [ -z "$WAN_IPV6" ] && WAN_IPV6=$(echo "$WAN6_RAW" | grep -o '"address": *"2409[^"]*"' | head -1 | grep -o '2409[^"]*')

    # Internet check
    INTERNET=false
    ping -c 1 -W 2 8.8.8.8 >/dev/null 2>&1 && INTERNET=true

    # Temperature
    TEMP=""
    for f in /sys/class/thermal/thermal_zone*/temp; do
      [ -f "$f" ] && T=$(cat "$f") && TEMP=$(awk "BEGIN{printf \"%.1f\", $T/1000}") && break
    done

    # Kernel
    KERNEL=$(uname -r)

    # WiFi via iwinfo
    SSID_24=""; CH_24=""; MODE_24=""; CLIENTS_24=0
    SSID_5="";  CH_5="";  MODE_5="";  CLIENTS_5=0
    for iface in $(iwinfo 2>/dev/null | grep -o '^[a-z][a-z0-9_-]*'); do
      INFO=$(iwinfo "$iface" info 2>/dev/null)
      FREQ=$(echo "$INFO" | grep -o '[0-9.]*\.[0-9]* GHz' | head -1)
      SSID=$(echo "$INFO" | grep 'ESSID:' | sed 's/.*ESSID: *"\([^"]*\)".*/\1/')
      CH=$(echo "$INFO" | grep -o 'Channel: *[0-9]*' | awk '{print $2}')
      MODE=$(echo "$INFO" | grep -o 'HT Mode: *[^ ]*' | awk '{print $3}')
      ASSOC=$(iwinfo "$iface" assoclist 2>/dev/null | grep -c 'dBm')
      echo "$FREQ" | grep -q '^2\.' && { SSID_24="$SSID"; CH_24="$CH"; MODE_24="${MODE:-HE}"; CLIENTS_24=$ASSOC; }
      echo "$FREQ" | grep -q '^5\.' && { SSID_5="$SSID";  CH_5="$CH";  MODE_5="${MODE:-HE}";  CLIENTS_5=$ASSOC; }
    done

    printf '{"ok":true,"uptime":"%s","internet":%s,"wan_ipv4":"%s","wan_ipv6":"%s","wan_gw":"%s","wan_dns":"%s","wan_uptime":"%s","cpu_pct":"%s","mem_pct":"%s","mem_used":"%s","mem_total":"%s","temp":"%s","kernel":"%s","wifi":{"ssid_24":"%s","ch_24":"%s","mode_24":"%s","clients_24":%s,"ssid_5":"%s","ch_5":"%s","mode_5":"%s","clients_5":%s}}\n' \
      "$(j "$UPTIME")" "$INTERNET" \
      "$(j "${WAN_IPV4:-none}")" "$(j "${WAN_IPV6:-none}")" "$(j "${WAN_GW:-—}")" "$(j "${WAN_DNS:-—}")" "$(j "$WAN_UPTIME")" \
      "$CPU_PCT" "$MEM_PCT" "$(j "$MEM_USED_MB")" "$(j "$MEM_TOTAL_MB")" "$(j "${TEMP:-—}")" "$(j "$KERNEL")" \
      "$(j "$SSID_24")" "$CH_24" "$MODE_24" "${CLIENTS_24:-0}" \
      "$(j "$SSID_5")"  "$CH_5"  "$MODE_5"  "${CLIENTS_5:-0}"
    ;;

  clients)
    LEASES_FILE="/tmp/dhcp.leases"
    if [ ! -f "$LEASES_FILE" ]; then
      echo '{"ok":true,"clients":[]}'
      exit 0
    fi
    CLIENTS_JSON=""
    NOW=$(date +%s)
    while read -r EXPIRES MAC IP HOSTNAME _; do
      if [ "$EXPIRES" -gt 0 ] 2>/dev/null; then
        REMAINING=$((EXPIRES - NOW))
        [ "$REMAINING" -gt 0 ] && EXP="${REMAINING}s" || EXP="expired"
      else
        EXP="static"
      fi
      [ "$HOSTNAME" = "*" ] && HOSTNAME=""
      CLIENTS_JSON="${CLIENTS_JSON}{\"mac\":\"$MAC\",\"ip\":\"$IP\",\"hostname\":\"$HOSTNAME\",\"iface\":\"br-lan\",\"expires\":\"$EXP\"},"
    done < "$LEASES_FILE"
    CLIENTS_JSON="${CLIENTS_JSON%,}"
    echo "{\"ok\":true,\"clients\":[${CLIENTS_JSON}]}"
    ;;

  restart_wifi)
    wifi down 2>/dev/null; sleep 2; wifi up 2>/dev/null &
    echo '{"ok":true,"message":"WiFi restarting..."}'
    ;;

  restart_wan)
    ifdown wan 2>/dev/null; sleep 2; ifup wan 2>/dev/null &
    echo '{"ok":true,"message":"WAN restarting..."}'
    ;;

  flush_dns)
    /etc/init.d/dnsmasq restart 2>/dev/null
    echo '{"ok":true,"message":"DNS flushed"}'
    ;;

  clear_leases)
    echo "" > /tmp/dhcp.leases 2>/dev/null
    /etc/init.d/dnsmasq restart 2>/dev/null
    echo '{"ok":true,"message":"DHCP leases cleared"}'
    ;;

  get_wifi)
    # Read UCI wireless config
    # Find interface indices for 2.4GHz and 5GHz
    IDX_24=""; IDX_5=""
    i=0
    while true; do
      FREQ=$(uci get wireless.@wifi-device[$i].band 2>/dev/null)
      [ -z "$FREQ" ] && break
      echo "$FREQ" | grep -qi '2g\|2\.4' && IDX_24=$i
      echo "$FREQ" | grep -qi '5g'       && IDX_5=$i
      i=$((i+1))
    done
    # Fallback: use hwmode
    if [ -z "$IDX_24" ] && [ -z "$IDX_5" ]; then
      i=0
      while true; do
        HW=$(uci get wireless.@wifi-device[$i].hwmode 2>/dev/null)
        [ -z "$HW" ] && break
        echo "$HW" | grep -q '11g\|11n\|g$' && IDX_24=$i
        echo "$HW" | grep -q 'a$\|11a\|11ac\|11ax' && IDX_5=$i
        i=$((i+1))
      done
    fi
    # Defaults
    [ -z "$IDX_24" ] && IDX_24=0
    [ -z "$IDX_5"  ] && IDX_5=1

    # Find wifi-iface for each device
    IFACE_IDX_24=0; IFACE_IDX_5=0
    i=0
    while true; do
      DEV=$(uci get wireless.@wifi-iface[$i].device 2>/dev/null)
      [ -z "$DEV" ] && break
      echo "$DEV" | grep -q "radio$IDX_24" && IFACE_IDX_24=$i
      echo "$DEV" | grep -q "radio$IDX_5"  && IFACE_IDX_5=$i
      i=$((i+1))
    done

    SSID_24=$(uci get wireless.@wifi-iface[$IFACE_IDX_24].ssid 2>/dev/null)
    PASS_24=$(uci get wireless.@wifi-iface[$IFACE_IDX_24].key  2>/dev/null)
    CH_24=$(uci get wireless.@wifi-device[$IDX_24].channel 2>/dev/null)
    DIS_24=$(uci get wireless.@wifi-iface[$IFACE_IDX_24].disabled 2>/dev/null)
    EN_24=true; [ "$DIS_24" = "1" ] && EN_24=false

    SSID_5=$(uci get wireless.@wifi-iface[$IFACE_IDX_5].ssid 2>/dev/null)
    PASS_5=$(uci get wireless.@wifi-iface[$IFACE_IDX_5].key  2>/dev/null)
    CH_5=$(uci get wireless.@wifi-device[$IDX_5].channel 2>/dev/null)
    DIS_5=$(uci get wireless.@wifi-iface[$IFACE_IDX_5].disabled 2>/dev/null)
    EN_5=true; [ "$DIS_5" = "1" ] && EN_5=false

    printf '{"ok":true,"ssid_24":"%s","pass_24":"%s","ch_24":"%s","enabled_24":%s,"ssid_5":"%s","pass_5":"%s","ch_5":"%s","enabled_5":%s}\n' \
      "$(j "$SSID_24")" "$(j "$PASS_24")" "$(j "${CH_24:-auto}")" "$EN_24" \
      "$(j "$SSID_5")"  "$(j "$PASS_5")"  "$(j "${CH_5:-auto}")"  "$EN_5"
    ;;

  set_wifi)
    BAND=$(get_param band)
    SSID=$(get_param ssid)
    PASS=$(get_param pass)
    CH=$(get_param ch)
    ENABLED=$(get_param enabled)

    [ -z "$SSID" ] && echo '{"ok":false,"error":"SSID required"}' && exit 0

    # Find the right interface index
    IFACE_IDX=0; i=0
    while true; do
      DEV=$(uci get wireless.@wifi-iface[$i].device 2>/dev/null)
      [ -z "$DEV" ] && break
      if [ "$BAND" = "24" ]; then
        echo "$DEV" | grep -qE 'radio0|phy0' && IFACE_IDX=$i && break
      else
        echo "$DEV" | grep -qE 'radio1|phy1' && IFACE_IDX=$i && break
      fi
      i=$((i+1))
    done

    # Find device index
    DEV_IDX=0
    [ "$BAND" = "5" ] && DEV_IDX=1

    uci set "wireless.@wifi-iface[$IFACE_IDX].ssid=$SSID"
    [ -n "$PASS" ] && [ ${#PASS} -ge 8 ] && {
      uci set "wireless.@wifi-iface[$IFACE_IDX].encryption=psk2"
      uci set "wireless.@wifi-iface[$IFACE_IDX].key=$PASS"
    }
    [ "$CH" = "auto" ] && CH="auto"
    [ -n "$CH" ] && uci set "wireless.@wifi-device[$DEV_IDX].channel=$CH"
    if [ "$ENABLED" = "1" ]; then
      uci delete "wireless.@wifi-iface[$IFACE_IDX].disabled" 2>/dev/null || true
    else
      uci set "wireless.@wifi-iface[$IFACE_IDX].disabled=1"
    fi
    uci commit wireless
    wifi reload &
    echo '{"ok":true,"message":"WiFi settings applied, reloading..."}'
    ;;

  reboot)
    echo '{"ok":true,"message":"Rebooting..."}'
    sleep 2; reboot &
    ;;

  *)
    echo '{"ok":false,"error":"Unknown command"}'
    ;;
esac
