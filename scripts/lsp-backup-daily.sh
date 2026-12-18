#!/usr/bin/env bash
set -euo pipefail

STAMP="$(date +%Y-%m-%d)"
DEST="/opt/backups/daily/$STAMP"
mkdir -p "$DEST"
chmod 700 /opt/backups/daily "$DEST"

# 1. WordPress LSP DB + full wp volume + host lsp dir
set -a; source /opt/rocky-web/lsp/.env; set +a
docker exec rocky-lsp-db-1 mariadb-dump -u wordpress -p"$WP_DB_PASSWORD" --single-transaction wordpress | gzip -c > "$DEST/wp_db.sql.gz"
docker run --rm -v rocky-lsp_wp:/data:ro -v "$DEST":/out alpine sh -c "tar -czf /out/wp_files.tar.gz -C /data ."
tar -czf "$DEST/wp_host.tar.gz" -C /opt/rocky-web lsp

# 2. Portal LSP DB + private uploaded files volume + source
set -a; source /opt/rocky-web/portal/.env; set +a
docker exec rocky-portal-db-1 pg_dump -U portal portal | gzip -c > "$DEST/portal_db.sql.gz"
docker run --rm -v rocky-portal_privat:/data:ro -v "$DEST":/out alpine sh -c "tar -czf /out/portal_privat.tar.gz -C /data ."
tar -czf "$DEST/portal_src.tar.gz" -C /opt/rocky-web portal

# 3. LMS Moodle DB + moodledata volume
set -a; source /opt/rocky-web/lms/.env; set +a
docker exec rocky-lms-db-1 mariadb-dump -uroot -p"$DB_ROOT_PASSWORD" --single-transaction moodle | gzip -c > "$DEST/lms_db.sql.gz"
docker run --rm -v rocky-lms_moodledata:/data:ro -v "$DEST":/out alpine sh -c "tar -czf /out/lms_moodledata.tar.gz -C /data ."

# 4. Coolify DB + n8n volume
docker exec coolify-db pg_dump -U coolify coolify | gzip -c > "$DEST/coolify_db.sql.gz"
docker run --rm -v fhxvbddaua6u7qvwu68dziub_n8n-data:/data:ro -v "$DEST":/out alpine sh -c "tar -czf /out/n8n_data.tar.gz -C /data ."

# 5. OpenClaw + host apps (Checklist, Linda, Keuangan, LMS) & system configs
if [ -d /root/.openclaw ]; then
  tar --exclude='*/node_modules' --exclude='*/.git' -czf "$DEST/openclaw_workspace.tar.gz" -C /root .openclaw
fi
tar -czf "$DEST/sys_configs.tar.gz" -C / etc/nginx/sites-available etc/letsencrypt etc/fail2ban/jail.d 2>/dev/null || true

# 6. Optional off-site sync if rclone remote 'vpsbackup:' is configured
if command -v rclone >/dev/null 2>&1 && rclone listremotes 2>/dev/null | grep -q '^vpsbackup:$'; then
  rclone copy "$DEST" "vpsbackup:vps-backups/$STAMP" --quiet
fi

# 6a. Off-site sync ke Google Drive via gog CLI (non-fatal)
if [ -x /usr/local/sbin/lsp-backup-offsite.sh ]; then
  /usr/local/sbin/lsp-backup-offsite.sh "$DEST" >> /var/log/lsp-backup-daily.log 2>&1 || true
fi

# 6b. Sync sanitized configs & app source to GitHub (non-fatal)
if [ -x /root/.openclaw/workspace/bpvp-server-maintenance/scripts/sync-configs-to-git.sh ]; then
  /root/.openclaw/workspace/bpvp-server-maintenance/scripts/sync-configs-to-git.sh >> /var/log/lsp-backup-daily.log 2>&1 || true
fi

# 7. Retain last 14 days locally
find /opt/backups/daily -maxdepth 1 -mindepth 1 -type d -mtime +14 -exec rm -rf {} +
echo "[$(date -Is)] Full Backup OK -> $DEST ($(du -sh "$DEST" | cut -f1))" >> /var/log/lsp-backup-daily.log
