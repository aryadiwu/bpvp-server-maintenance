#!/bin/bash
# Skrip Auto-Backup untuk Migrasi Layanan Arry ke Oracle Cloud
set -e

BACKUP_DIR="/root/backup_migration"
BACKUP_FILE="/root/backup-arry-server.tar.gz"

echo "=== [1/5] MENGHENTIKAN LAYANAN SEMENTARA ==="
# Menghentikan service agar file database SQLite (lms.db dan keuangan.db) tidak dalam kondisi terlock/menulis
sudo systemctl stop keuangan.service || true
sudo systemctl stop lms.service || true
sudo systemctl stop openclaw-chat.service || true

echo "=== [2/5] MENYALIN KONFIGURASI SISTEM ==="
mkdir -p "$BACKUP_DIR/systemd/system"
mkdir -p "$BACKUP_DIR/systemd/user"
mkdir -p "$BACKUP_DIR/nginx"
mkdir -p "$BACKUP_DIR/bin"

# Salin service files
cp /etc/systemd/system/keuangan.service "$BACKUP_DIR/systemd/system/" || true
cp /etc/systemd/system/lms.service "$BACKUP_DIR/systemd/system/" || true
cp /etc/systemd/system/openclaw-chat.service "$BACKUP_DIR/systemd/system/" || true
cp /etc/systemd/system/openclaw-port-guard.service "$BACKUP_DIR/systemd/system/" || true
cp /root/.config/systemd/user/openclaw-gateway.service "$BACKUP_DIR/systemd/user/" || true

# Salin nginx config
cp /etc/nginx/sites-available/keuangan.arrytrieadhytia.my.id "$BACKUP_DIR/nginx/" || true
cp /etc/nginx/sites-available/lms.arrytrieadhytia.my.id "$BACKUP_DIR/nginx/" || true
cp /etc/nginx/sites-available/openclaw.arrytrieadhytia.my.id "$BACKUP_DIR/nginx/" || true
cp /etc/nginx/sites-available/router.arrytrieadhytia.my.id "$BACKUP_DIR/nginx/" || true

# Salin firewall port guard script
cp /usr/local/bin/openclaw-port-guard.sh "$BACKUP_DIR/bin/" || true

echo "=== [3/5] MENGOMPRESI DATA KE TAR.GZ ==="
# Kompresi folder /root/.openclaw dan folder backup_migration dengan pengecualian node_modules, cache, logs
sudo tar -zcvf "$BACKUP_FILE" \
  --exclude="node_modules" \
  --exclude="*node_modules*" \
  --exclude="/root/.openclaw/cache" \
  --exclude="/root/.openclaw/logs" \
  --exclude="/root/.openclaw/browser" \
  /root/.openclaw \
  "$BACKUP_DIR"

echo "=== [4/5] MENYALAKAN KEMBALI LAYANAN ==="
sudo systemctl start keuangan.service || true
sudo systemctl start lms.service || true
sudo systemctl start openclaw-chat.service || true

echo "=== [5/5] MEMBERSIHKAN DIREKTORI SEMENTARA ==="
rm -rf "$BACKUP_DIR"

echo "=========================================="
echo "PROSES BACKUP BERHASIL!"
echo "File hasil backup: $BACKUP_FILE"
du -sh "$BACKUP_FILE"
echo "=========================================="
