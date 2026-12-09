#!/bin/bash
# Cadangan harian LMS & LSP → /opt/rocky-web/backup (simpan 7 hari). Dijalankan cron root 02:30.
set -euo pipefail
DEST=/opt/rocky-web/backup; STAMP=$(date +%Y%m%d); mkdir -p "$DEST"; chmod 700 "$DEST"
for app in lms lsp; do
  cd /opt/rocky-web/$app
  set -a; . ./.env; set +a
  db=$([ $app = lms ] && echo moodle || echo wordpress)
  docker compose exec -T db mariadb-dump -uroot -p"$DB_ROOT_PASSWORD" --single-transaction "$db" | gzip > "$DEST/$app-db-$STAMP.sql.gz"
  vol=$([ $app = lms ] && echo rocky-lms_moodledata || echo rocky-lsp_wp)
  docker run --rm -v "$vol":/data:ro -v "$DEST":/out alpine sh -c "tar -czf /out/$app-files-$STAMP.tar.gz -C /data ."
done
cd /opt/rocky-web/portal
docker compose exec -T db pg_dump -U portal portal | gzip > "$DEST/portal-db-$STAMP.sql.gz"
docker run --rm -v rocky-portal_privat:/data:ro -v "$DEST":/out alpine sh -c "tar -czf /out/portal-berkas-$STAMP.tar.gz -C /data ."
find "$DEST" -name "*.gz" -mtime +7 -delete
echo "$(date '+%F %T') cadangan OK" >> "$DEST/backup.log"
