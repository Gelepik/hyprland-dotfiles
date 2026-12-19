#!/usr/bin/env bash
export LC_ALL=C
MAX=12   # максимум символов в названии

esc() { local s="$1"; s=${s//\\/\\\\}; s=${s//\"/\\\"}; printf '%s' "$s"; }

st=$(nmcli -t -f TYPE,STATE,CONNECTION dev 2>/dev/null)
line=$(grep -m1 '^wifi:connected' <<< "$st")

if [ -n "$line" ]; then
  name=${line#*:*:}          # убрать "wifi:connected:"
  name=${name//\\:/:}
  short=$name
  [ ${#short} -gt $MAX ] && short="${short:0:$MAX}…"
  printf '{"text":"%s","tooltip":"%s"}\n' "$(esc "$short")" "$(esc "$name")"
elif grep -q '^ethernet:connected' <<< "$st"; then
  echo '{"text":"LAN"}'
else
  echo '{"text":"⚠"}'
fi
