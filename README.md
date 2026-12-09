# BPVP Server Maintenance & Automation Suite

Repositori konfigurasi, skrip pemeliharaan otomatis, dan salinan kode aplikasi non-rahasia untuk VPS BPVP Belitung (`161.118.217.118`).

> **Catatan Keamanan:** File `.env`, kata sandi, private key SSL, serta dump database/berkas pribadi (`.sql.gz`, `.tar.gz`) **tidak pernah** disimpan di repositori ini. Backup data penuh terenkapsulasi tersimpan secara lokal di `/opt/backups/daily/` (retensi 14 hari) dan dapat disinkronkan via `rclone`.

## Struktur

- `config_backups/nginx/` — Konfigurasi virtual host Nginx aktif (`/etc/nginx/sites-enabled/`)
- `config_backups/systemd/` — Unit service `systemd` (`openclaw-gateway`, `openclaw-chat`, `checklist-app`, `keuangan`, `keuangan-linda`, `lms`, `fail2ban`, dll.)
- `config_backups/fail2ban/` & `iptables/` — Aturan proteksi SSH & firewall `INPUT`/`DOCKER-USER`
- `config_backups/cron/` & `compose/` — Jadwal cron harian, healthcheck, dan file `docker-compose.yml`
- `scripts/lsp-backup-daily.sh` — Backup harian terpadu seluruh DB & volume VPS (`/opt/backups/daily/`)
- `scripts/vps-healthcheck.sh` — Monitor kesehatan container, service `systemd`, dan disk tiap 15 menit
- `scripts/sync-configs-to-git.sh` — Sinkronisasi otomatis konfigurasi & source code aman ke GitHub (dengan pemindaian rahasia sebelum commit)
- `apps/lsp-wordpress/` — `mu-plugins` dan dokumen PDF publik Website LSP P2 BPVP Belitung
- `apps/lsp-portal/` — Source code Portal Sertifikasi Django (tanpa `.env`/data privat)
