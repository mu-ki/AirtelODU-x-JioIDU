#!/bin/sh
# NAS CGI API — file browser backend
# Deploy to: /www/cgi-bin/nas_api.sh
export PATH=/sbin:/usr/sbin:/bin:/usr/bin:$PATH

NAS_ROOT="/mnt/usb"

get_param() {
  val=$(echo "${QUERY_STRING}" | tr '&' '\n' | grep "^$1=" | head -1 | cut -d= -f2-)
  printf '%b' "$(echo "$val" | sed 's/+/ /g; s/%\([0-9A-Fa-f][0-9A-Fa-f]\)/\\x\1/g')"
}

j() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g; s/	/ /g'; }

CMD=$(get_param cmd)
[ -z "$CMD" ] && CMD="list"

# ── DOWNLOAD ─────────────────────────────────────────────────────────────────
if [ "$CMD" = "download" ]; then
  REL=$(get_param path)
  FULL="${NAS_ROOT}/${REL#/}"
  # Sanitize: prevent path traversal
  FULL=$(realpath "$FULL" 2>/dev/null)
  case "$FULL" in
    ${NAS_ROOT}*) ;;
    *) printf 'Status: 403\r\nContent-Type: text/plain\r\n\r\nForbidden'; exit 0 ;;
  esac
  [ -f "$FULL" ] || { printf 'Status: 404\r\nContent-Type: text/plain\r\n\r\nNot found'; exit 0; }
  FNAME=$(basename "$FULL")
  SIZE=$(stat -c%s "$FULL" 2>/dev/null || wc -c < "$FULL")
  printf 'Content-Type: application/octet-stream\r\n'
  printf 'Content-Disposition: attachment; filename="%s"\r\n' "$FNAME"
  printf 'Content-Length: %s\r\n' "$SIZE"
  printf '\r\n'
  cat "$FULL"
  exit 0
fi

# ── UPLOAD ───────────────────────────────────────────────────────────────────
if [ "$CMD" = "upload" ]; then
  DEST=$(get_param path)
  DESTFULL="${NAS_ROOT}/${DEST#/}"
  DESTFULL=$(realpath -m "$DESTFULL" 2>/dev/null || echo "$DESTFULL")
  case "$DESTFULL" in
    ${NAS_ROOT}*) ;;
    *) printf 'Content-Type: application/json\r\n\r\n{"ok":false,"error":"Forbidden"}'; exit 0 ;;
  esac
  printf 'Content-Type: application/json\r\n\r\n'
  mkdir -p "$DESTFULL"
  # Read multipart body — save files
  TMPFILE="/tmp/nas_upload_$$"
  cat > "$TMPFILE"
  # Simple multipart parser: extract filename and content
  BOUNDARY=$(echo "$CONTENT_TYPE" | grep -o 'boundary=[^ ;]*' | cut -d= -f2)
  if [ -n "$BOUNDARY" ]; then
    # Extract filename
    FNAME=$(grep -a "filename=" "$TMPFILE" | head -1 | sed 's/.*filename="\([^"]*\)".*/\1/')
    if [ -n "$FNAME" ]; then
      # Extract content (skip headers, stop at boundary)
      awk "
        /^\r?\$/{found=1; next}
        found && /^--${BOUNDARY}/{exit}
        found{print}
      " "$TMPFILE" > "${DESTFULL}/${FNAME}"
      echo "{\"ok\":true,\"file\":\"$(j "$FNAME")\"}"
    else
      echo '{"ok":false,"error":"No filename in upload"}'
    fi
  else
    echo '{"ok":false,"error":"No boundary in content-type"}'
  fi
  rm -f "$TMPFILE"
  exit 0
fi

# ── JSON responses ────────────────────────────────────────────────────────────
printf 'Content-Type: application/json\r\n'
printf 'Access-Control-Allow-Origin: *\r\n'
printf '\r\n'

case "$CMD" in
  list)
    REL=$(get_param path)
    [ -z "$REL" ] && REL="/"
    FULL="${NAS_ROOT}/${REL#/}"
    FULL=$(realpath -m "$FULL" 2>/dev/null || echo "$FULL")
    case "$FULL" in
      ${NAS_ROOT}*) ;;
      *) echo '{"ok":false,"error":"Forbidden"}'; exit 0 ;;
    esac

    # Check if USB is mounted
    if ! mountpoint -q "$NAS_ROOT" 2>/dev/null && [ -z "$(ls -A $NAS_ROOT 2>/dev/null)" ]; then
      echo '{"ok":false,"error":"no_drive","message":"No USB drive mounted. Plug in a USB drive."}'
      exit 0
    fi

    [ -d "$FULL" ] || { echo '{"ok":false,"error":"Not a directory"}'; exit 0; }

    printf '{"ok":true,"path":"%s","items":[' "$(j "$REL")"
    FIRST=1
    for ITEM in "$FULL"/*/; do
      ITEM="${ITEM%/}"
      [ -e "$ITEM" ] || continue
      NAME=$(basename "$ITEM")
      [ "$FIRST" = "0" ] && printf ','
      FIRST=0
      printf '{"name":"%s","type":"dir","size":0,"mtime":""}' "$(j "$NAME")"
    done
    for ITEM in "$FULL"/*; do
      [ -f "$ITEM" ] || continue
      NAME=$(basename "$ITEM")
      SIZE=$(stat -c%s "$ITEM" 2>/dev/null || echo 0)
      MTIME=$(stat -c%y "$ITEM" 2>/dev/null | cut -c1-16 || echo "")
      [ "$FIRST" = "0" ] && printf ','
      FIRST=0
      EXT=$(echo "$NAME" | grep -o '\.[^.]*$' | tr '[:upper:]' '[:lower:]')
      printf '{"name":"%s","type":"file","ext":"%s","size":%s,"mtime":"%s"}' \
        "$(j "$NAME")" "$(j "$EXT")" "$SIZE" "$(j "$MTIME")"
    done
    echo ']}'
    ;;

  delete)
    REL=$(get_param path)
    FULL="${NAS_ROOT}/${REL#/}"
    FULL=$(realpath "$FULL" 2>/dev/null)
    case "$FULL" in
      ${NAS_ROOT}/*) ;;
      *) echo '{"ok":false,"error":"Forbidden"}'; exit 0 ;;
    esac
    [ -e "$FULL" ] || { echo '{"ok":false,"error":"Not found"}'; exit 0; }
    rm -rf "$FULL" && echo '{"ok":true}' || echo '{"ok":false,"error":"Delete failed"}'
    ;;

  mkdir)
    REL=$(get_param path)
    FULL="${NAS_ROOT}/${REL#/}"
    FULL=$(realpath -m "$FULL" 2>/dev/null || echo "$FULL")
    case "$FULL" in
      ${NAS_ROOT}/*) ;;
      *) echo '{"ok":false,"error":"Forbidden"}'; exit 0 ;;
    esac
    mkdir -p "$FULL" && echo '{"ok":true}' || echo '{"ok":false,"error":"mkdir failed"}'
    ;;

  rename)
    FROM=$(get_param from)
    TO=$(get_param to)
    FROMFULL="${NAS_ROOT}/${FROM#/}"
    TOFULL="${NAS_ROOT}/${TO#/}"
    case "$FROMFULL$TOFULL" in *..*)
      echo '{"ok":false,"error":"Forbidden"}'; exit 0 ;;
    esac
    mv "$FROMFULL" "$TOFULL" && echo '{"ok":true}' || echo '{"ok":false,"error":"Rename failed"}'
    ;;

  diskinfo)
    # Overall disk info
    if mountpoint -q "$NAS_ROOT" 2>/dev/null || [ -n "$(ls -A $NAS_ROOT 2>/dev/null)" ]; then
      TOTAL=$(df -k "$NAS_ROOT" 2>/dev/null | awk 'NR==2{print $2}')
      USED=$(df -k "$NAS_ROOT" 2>/dev/null | awk 'NR==2{print $3}')
      AVAIL=$(df -k "$NAS_ROOT" 2>/dev/null | awk 'NR==2{print $4}')
      PCT=$(df -k "$NAS_ROOT" 2>/dev/null | awk 'NR==2{print $5}' | tr -d '%')
      DEVICE=$(df -k "$NAS_ROOT" 2>/dev/null | awk 'NR==2{print $1}')
      printf '{"ok":true,"mounted":true,"device":"%s","total_kb":%s,"used_kb":%s,"avail_kb":%s,"pct":%s}\n' \
        "$(j "$DEVICE")" "${TOTAL:-0}" "${USED:-0}" "${AVAIL:-0}" "${PCT:-0}"
    else
      echo '{"ok":true,"mounted":false}'
    fi
    ;;

  smb_status)
    RUNNING=$(ps | grep ksmbd.mountd | grep -v grep | wc -l)
    printf '{"ok":true,"running":%s,"share":"\\\\\\\\192.168.1.1\\\\USB"}\n' \
      "$([ "$RUNNING" -gt 0 ] && echo true || echo false)"
    ;;

  *)
    echo '{"ok":false,"error":"Unknown command"}'
    ;;
esac
