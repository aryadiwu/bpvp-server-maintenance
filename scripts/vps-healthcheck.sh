#!/usr/bin/env bash
set -uo pipefail

ISSUES=()

# 1. Check Docker containers
for c in rocky-portal-web-1 rocky-portal-db-1 rocky-lsp-wordpress-1 rocky-lsp-db-1 \
         rocky-lms-moodle-1 rocky-lms-db-1 rocky-lms-cron-1 rocky-wa-gateway \
         n8n-direct coolify coolify-db coolify-redis 9router; do
  st="$(docker inspect -f '{{.State.Running}}' "$c" 2>/dev/null || echo 'missing')"
  if [ "$st" != "true" ]; then
    ISSUES+=("container $c status=$st")
  fi
done

# 2. Check systemd services
for s in nginx docker fail2ban openclaw-gateway openclaw-chat checklist-app keuangan keuangan-linda; do
  if ! systemctl is-active --quiet "$s"; then
    ISSUES+=("service $s inactive")
  fi
done

# 3. Check root disk usage < 85%
USE_PCT="$(df -P / | awk 'NR==2 {gsub("%",""); print $5}')"
if [ "${USE_PCT:-0}" -ge 85 ]; then
  ISSUES+=("disk / usage=${USE_PCT}%")
fi


# 3b. Check Portal HTTP, 9router API, and WA Gateway state
PORTAL_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 6 -H 'Host: portal.lsp.bpvpbelitung.my.id' http://127.0.0.1:18830/api/statistik.json || echo 000)"
if [ "$PORTAL_CODE" != "200" ]; then
  ISSUES+=("portal HTTP=$PORTAL_CODE")
fi
ROUTER_CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:20128/ || echo 000)"
if [ "$ROUTER_CODE" = "000" ]; then
  ISSUES+=("9router unreachable")
fi
WA_STATE_ERR="$(python3 -c '
import base64, json, urllib.request
env = {}
for l in open("/opt/rocky-web/portal/.env"):
    if "=" in l and not l.strip().startswith("#"):
        k, v = l.strip().split("=", 1)
        env[k] = v.strip().strip("\"\x27")
tok = base64.b64encode(f"{env.get(\"WA_GATEWAY_USER\",\"\")}:{env.get(\"WA_GATEWAY_PASS\",\"\")}".encode()).decode()
req = urllib.request.Request("http://127.0.0.1:18840/app/devices", headers={"Authorization": "Basic " + tok})
try:
    d = json.loads(urllib.request.urlopen(req, timeout=6).read())
    devs = d.get("results", [])
    if not devs or not any(bool(x.get("jid")) or str(x.get("state","")).lower() in ("logged_in","connected") for x in devs):
        print("WA_DISCONNECTED")
except Exception as e:
    print("WA_ERR")
' 2>/dev/null || true)"
if [ -n "$WA_STATE_ERR" ]; then
  ISSUES+=("$WA_STATE_ERR")
fi

# 4. Log result; on issue, consult n8n -> Arrau OpenClaw and send Telegram alert
STAMP="$(date -Is)"
if [ "${#ISSUES[@]}" -eq 0 ]; then
  echo "[$STAMP] OK (disk=${USE_PCT}%)" >> /var/log/vps-healthcheck.log
else
  MSG="ALERT VPS ($STAMP): ${ISSUES[*]} (disk=${USE_PCT}%)"
  echo "[$STAMP] $MSG" >> /var/log/vps-healthcheck.log

  ARRAU_REPLY=""
  PAYLOAD="$(python3 -c 'import json,sys; print(json.dumps({"source":"vps-healthcheck","timestamp":sys.argv[1],"issues":sys.argv[2],"disk_pct":sys.argv[3]}))' "$STAMP" "${ISSUES[*]}" "${USE_PCT:-0}")"
  N8N_RESP="$(curl -s --max-time 45 -X POST "http://127.0.0.1:5678/webhook/bpvp-alert" -H "Content-Type: application/json" -d "$PAYLOAD" || true)"
  if [ -n "$N8N_RESP" ]; then
    ARRAU_REPLY="$(python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); print(d.get("reply",""))' <<<"$N8N_RESP" 2>/dev/null || true)"
  fi

  FULL_TEXT="$MSG"
  if [ -n "$ARRAU_REPLY" ]; then
    FULL_TEXT="$MSG"$'\n\n'"Analisis Arrau:"$'\n'"$ARRAU_REPLY"
  fi

  TG_TOKEN=""
  TG_CHAT=""
  if [ -f /opt/rocky-web/portal/.env ]; then
    set -a; source /opt/rocky-web/portal/.env; set +a
    TG_TOKEN="${PORTAL_TELEGRAM_TOKEN:-}"
    TG_CHAT="${PORTAL_TELEGRAM_CHAT_ID:-}"
  fi
  if [ -z "$TG_TOKEN" ] && [ -f /root/.openclaw/secrets.json ]; then
    TG_TOKEN="$(python3 -c 'import json; print(json.load(open("/root/.openclaw/secrets.json")).get("telegram_main_bot_token",""))' 2>/dev/null || true)"
    TG_CHAT="${TG_CHAT:-8207555075}"
  fi
  if [ -n "$TG_TOKEN" ] && [ -n "$TG_CHAT" ]; then
    curl -s -X POST "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" \
      -d "chat_id=${TG_CHAT}" \
      --data-urlencode "text=$FULL_TEXT" >/dev/null || true
  fi
fi

# Keep log under 500 lines
if [ -f /var/log/vps-healthcheck.log ] && [ "$(wc -l < /var/log/vps-healthcheck.log)" -gt 500 ]; then
  tail -n 300 /var/log/vps-healthcheck.log > /var/log/vps-healthcheck.log.tmp && mv /var/log/vps-healthcheck.log.tmp /var/log/vps-healthcheck.log
fi
