#!/usr/bin/env bash
set -uo pipefail

ISSUES=()

# 1. Check Docker containers
for c in rocky-portal-web-1 rocky-portal-db-1 rocky-lsp-wordpress-1 rocky-lsp-db-1 \
         rocky-lms-moodle-1 rocky-lms-db-1 rocky-lms-cron-1 n8n-direct \
         coolify coolify-db coolify-redis 9router; do
  st="$(docker inspect -f '{{.State.Running}}' "$c" 2>/dev/null || echo 'missing')"
  if [ "$st" != "true" ]; then
    ISSUES+=("container $c status=$st")
  fi
done

# 2. Check systemd services
for s in nginx docker fail2ban openclaw-gateway openclaw-chat checklist-app keuangan keuangan-linda lms; do
  if ! systemctl is-active --quiet "$s"; then
    ISSUES+=("service $s inactive")
  fi
done

# 3. Check root disk usage < 85%
USE_PCT="$(df -P / | awk 'NR==2 {gsub("%",""); print $5}')"
if [ "${USE_PCT:-0}" -ge 85 ]; then
  ISSUES+=("disk / usage=${USE_PCT}%")
fi

# 4. Log result (and alert via Telegram if configured in portal .env)
STAMP="$(date -Is)"
if [ "${#ISSUES[@]}" -eq 0 ]; then
  echo "[$STAMP] OK (disk=${USE_PCT}%)" >> /var/log/vps-healthcheck.log
else
  MSG="ALERT VPS: ${ISSUES[*]}"
  echo "[$STAMP] $MSG" >> /var/log/vps-healthcheck.log
  if [ -f /opt/rocky-web/portal/.env ]; then
    set -a; source /opt/rocky-web/portal/.env; set +a
    if [ -n "${PORTAL_TELEGRAM_TOKEN:-}" ] && [ -n "${PORTAL_TELEGRAM_CHAT_ID:-}" ]; then
      curl -s -X POST "https://api.telegram.org/bot${PORTAL_TELEGRAM_TOKEN}/sendMessage" \
        -d "chat_id=${PORTAL_TELEGRAM_CHAT_ID}" \
        --data-urlencode "text=$MSG" >/dev/null || true
    fi
  fi
fi

# Keep log under 500 lines
if [ -f /var/log/vps-healthcheck.log ] && [ "$(wc -l < /var/log/vps-healthcheck.log)" -gt 500 ]; then
  tail -n 300 /var/log/vps-healthcheck.log > /var/log/vps-healthcheck.log.tmp && mv /var/log/vps-healthcheck.log.tmp /var/log/vps-healthcheck.log
fi
