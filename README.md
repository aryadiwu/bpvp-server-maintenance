# BPVP Server Maintenance & Automation Suite 🛠️

Repositori ini berisi sekumpulan skrip otomatisasi pemeliharaan server, backup otomatis, notifikasi email SMTP, serta manajemen konfigurasi VPS untuk **BPVP Belitung**.

---

## 📌 Fitur Utama

1. **Backup Automatis (`scripts/backup-services.sh`)**
   - Menghentikan sementara service SQLite (LMS, Keuangan, OpenClaw Chat) untuk konsistensi data.
   - Mengamankan file layanan `systemd` dan konfigurasi Nginx reverse proxy.
   - Mengompresi direktori penting menjadi berkas `.tar.gz` yang aman untuk migrasi/recovery.

2. **Notifikasi Email SMTP (`scripts/send_email.py`)**
   - Skrip Python untuk pengiriman notifikasi email aman via Gmail SMTP tanpa ketergantungan OAuth.

3. **Manajemen Cron & Heartbeat (`config/crontab.sample`)**
   - Pengaturan tugas terjadual untuk pemeliharaan memori harian dan perapihan sistem.

---

## 🚀 Panduan Penggunaan

### 1. Jalankan Backup Manual / Terjadwal
```bash
chmod +x scripts/backup-services.sh
sudo ./scripts/backup-services.sh
```

### 2. Pengiriman Email Notifikasi via Skrip Python
```bash
python3 scripts/send_email.py "penerima@example.com" "Subjek Email" "Isi pesan notifikasi"
```

---

## 📂 Struktur Repositori

```text
.
├── README.md
├── scripts/
│   ├── backup-services.sh    # Skrip backup utama VPS
│   └── send_email.py         # Skrip pengiriman email SMTP
└── config/
    └── crontab.sample        # Contoh jadwal Cron Job
```

---
*Dikelola oleh Arry Trie Adhytia & Arrau (AI Assistant).*
