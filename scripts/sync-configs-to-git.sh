#!/usr/bin/env bash
set -euo pipefail

REPO="/root/.openclaw/workspace/bpvp-server-maintenance"
CB="$REPO/config_backups"

mkdir -p "$CB/nginx" "$CB/systemd" "$CB/fail2ban" "$CB/cron" "$CB/iptables" "$CB/docker" "$CB/compose" \
         "$REPO/apps/lsp-wordpress/mu-plugins" "$REPO/apps/lsp-wordpress/dokumen" \
         "$REPO/apps/lsp-portal" "$REPO/scripts"

# 1. Nginx active configs (exclude disabled IP vhost)
rm -f "$CB/nginx/"*
for f in /etc/nginx/sites-enabled/*; do
  [ -e "$f" ] || continue
  cp -L "$f" "$CB/nginx/$(basename "$f")"
done

# 2. Systemd app & infra units (sanitized against accidental env secrets)
for u in openclaw-gateway.service openclaw-chat.service checklist-app.service \
         keuangan.service keuangan-linda.service lms.service vps-status.service \
         fail2ban.service; do
  if systemctl cat "$u" >/dev/null 2>&1; then
    systemctl cat "$u" | sed -E 's/([A-Z0-9_]*(TOKEN|SECRET|KEY|PASS|PASSWORD)[A-Z0-9_]*)=.*/\1=***REDACTED***/Ig' \
      > "$CB/systemd/$u"
  fi
done

# 3. Fail2ban, Cron, Iptables, Docker snapshot & Compose files
[ -f /etc/fail2ban/jail.d/sshd.local ] && cp /etc/fail2ban/jail.d/sshd.local "$CB/fail2ban/sshd.local"
for c in lsp-backup-daily vps-healthcheck certbot; do
  [ -f "/etc/cron.d/$c" ] && cp "/etc/cron.d/$c" "$CB/cron/$c"
done
[ -f /etc/iptables/rules.v4 ] && cp /etc/iptables/rules.v4 "$CB/iptables/rules.v4"
[ -f /etc/iptables/rules.v6 ] && cp /etc/iptables/rules.v6 "$CB/iptables/rules.v6"

docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}' > "$CB/docker/running_containers.txt"
for app in lsp portal lms; do
  [ -f "/opt/rocky-web/$app/docker-compose.yml" ] && cp "/opt/rocky-web/$app/docker-compose.yml" "$CB/compose/$app-docker-compose.yml"
done

# 4. Operational scripts
cp /usr/local/sbin/lsp-backup-daily.sh "$REPO/scripts/lsp-backup-daily.sh"
cp /usr/local/sbin/vps-healthcheck.sh "$REPO/scripts/vps-healthcheck.sh"
[ -f /opt/rocky-web/backup.sh ] && cp /opt/rocky-web/backup.sh "$REPO/scripts/rocky-web-backup.sh"

# 5. LSP WordPress mu-plugins & public PDFs
rsync -a --delete --exclude='*.backup*' --exclude='*.bak*' /opt/rocky-web/lsp/mu-plugins/ "$REPO/apps/lsp-wordpress/mu-plugins/"
if [ -d /opt/rocky-web/lsp/dokumen ]; then
  rsync -a --delete /opt/rocky-web/lsp/dokumen/ "$REPO/apps/lsp-wordpress/dokumen/"
fi

# 6. LSP Portal Django source (strictly excluding .env, db, pycache)
rsync -a --delete \
  --exclude='.env' --exclude='.env.*' --exclude='*.sqlite3' \
  --exclude='__pycache__' --exclude='*.pyc' --exclude='.venv' --exclude='media' \
  /opt/rocky-web/portal/ "$REPO/apps/lsp-portal/"

# 7. Secret safety scan before staging
cd "$REPO"
if find . -path './.git' -prune -o -type f \( -name '.env' -o -name '*.env' -o -name 'admin.txt' -o -name '*.key' -o -name '*.pem' \) -print | grep -q .; then
  echo "ABORT: sensitive filename found in repo!" >&2
  exit 1
fi
if grep -rnE --exclude-dir=.git --exclude='sync-configs-to-git.sh' \
  '(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|WP_DB_PASSWORD=.+|POSTGRES_PASSWORD=.+|DJANGO_SECRET_KEY=.+|GOOGLE_CLIENT_SECRET=.+)' . \
  | grep -v 'DJANGO_SECRET_KEY=build ' ; then
  echo "ABORT: secret pattern matched in files!" >&2
  exit 1
fi

git add -A
if git diff --cached --quiet; then
  echo "[$(date -Is)] No config/code changes to push."
  exit 0
fi

git commit -m "Sync server configs, backup/monitor scripts, and LSP/Portal source ($(date +%Y-%m-%d))"
git push origin main
echo "[$(date -Is)] Synced & pushed to GitHub origin/main."
