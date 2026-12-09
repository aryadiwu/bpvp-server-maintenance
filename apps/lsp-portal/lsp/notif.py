"""Notifikasi: email ke asesi (bila SMTP diatur) dan Telegram ke admin (bot Rocky, opsional)."""
import logging
import threading

import requests
from django.conf import settings
from django.core.mail import send_mail

log = logging.getLogger("lsp")


def email(ke, subjek, isi):
    if not ke:
        return
    try:
        send_mail(subjek, isi, None, [ke], fail_silently=False)
    except Exception as err:
        log.warning("email gagal ke %s: %s", ke, type(err).__name__)


def admin(teks):
    if not (settings.TELEGRAM_TOKEN and settings.TELEGRAM_CHAT_ID):
        return

    def kirim():
        try:
            requests.post(f"https://api.telegram.org/bot{settings.TELEGRAM_TOKEN}/sendMessage",
                          json={"chat_id": settings.TELEGRAM_CHAT_ID, "text": f"🎓 Portal LSP: {teks}"}, timeout=15)
        except requests.RequestException:
            pass
    threading.Thread(target=kirim, daemon=True).start()
