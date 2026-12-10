"""Helper nomor HP & pengiriman OTP via WhatsApp Gateway (GoWA) atau SMS Gateway (Zenziva / Twilio / console)."""
import base64
import logging
import re
import secrets
from datetime import timedelta
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

log = logging.getLogger("lsp")


def normalisasi_hp(raw):
    """Normalisasi nomor HP Indonesia/internasional ke format digit 628... (tanpa +)."""
    s = re.sub(r"[\s\-\.\(\)\u200e\u200f]", "", str(raw or "").strip())
    if s.startswith("+"):
        s = s[1:]
    if not s.isdigit():
        raise ValueError("Nomor HP/WhatsApp hanya boleh berisi angka (contoh: 081234567890).")
    if s.startswith("08"):
        s = "62" + s[1:]
    elif s.startswith("8") and 9 <= len(s) <= 13:
        s = "62" + s
    elif s.startswith("0"):
        raise ValueError("Gunakan nomor HP/WhatsApp aktif (08...) atau awali kode negara (+62).")
    if not (10 <= len(s) <= 15):
        raise ValueError("Panjang nomor HP/WhatsApp tidak valid (10–15 digit).")
    if s.startswith("62") and not s.startswith("628"):
        raise ValueError("Gunakan nomor HP seluler Indonesia yang valid (08...).")
    return s


def format_hp_lokal(hp_normal):
    """Ubah 628... menjadi 08... untuk tampilan dan Zenziva."""
    s = str(hp_normal or "")
    if s.startswith("628"):
        return "0" + s[2:]
    return s


def format_hp_e164(hp_normal):
    """Ubah 628... menjadi +628... untuk Twilio."""
    s = str(hp_normal or "").lstrip("+")
    return f"+{s}" if s else ""


def samarkan_hp(hp_normal):
    """Tampilkan nomor HP tersamar, mis. 0812••••7890."""
    lokal = format_hp_lokal(hp_normal)
    if len(lokal) <= 6:
        return lokal
    return f"{lokal[:4]}••••{lokal[-4:]}"


def sms_provider_aktif():
    """Tentukan provider OTP aktif (whatsapp / zenziva / twilio / console)."""
    prov = (getattr(settings, "SMS_PROVIDER", "") or "").strip().lower()
    if prov in ("whatsapp", "zenziva", "twilio", "console"):
        return prov
    if getattr(settings, "DEBUG", False):
        return "console"
    return ""


def kanal_label():
    return "WhatsApp" if sms_provider_aktif() == "whatsapp" else "SMS"


def sms_terkonfigurasi():
    prov = sms_provider_aktif()
    if prov == "whatsapp":
        return bool(getattr(settings, "WA_GATEWAY_URL", ""))
    if prov == "zenziva":
        return bool(getattr(settings, "SMS_ZENZIVA_USERKEY", "") and getattr(settings, "SMS_ZENZIVA_PASSKEY", ""))
    if prov == "twilio":
        return bool(
            getattr(settings, "TWILIO_ACCOUNT_SID", "")
            and getattr(settings, "TWILIO_AUTH_TOKEN", "")
            and getattr(settings, "TWILIO_FROM_NUMBER", "")
        )
    return prov == "console"


def _wa_config():
    url = (getattr(settings, "WA_GATEWAY_URL", "") or "").rstrip("/")
    user = getattr(settings, "WA_GATEWAY_USER", "") or ""
    pw = getattr(settings, "WA_GATEWAY_PASS", "") or ""
    dev = getattr(settings, "WA_DEVICE_ID", "lsp-otp") or "lsp-otp"
    return url, (user, pw) if user else None, dev


def _wa_req(method, path, with_device=True, **kwargs):
    url, auth, dev = _wa_config()
    if not url:
        return None, "WA_GATEWAY_URL belum diatur."
    headers = dict(kwargs.pop("headers", {}) or {})
    if with_device:
        headers["X-Device-Id"] = dev
    try:
        resp = requests.request(method, f"{url}{path}", auth=auth, headers=headers, timeout=15, **kwargs)
        return resp, ""
    except requests.RequestException as err:
        log.warning("WA Gateway request error %s %s: %s", method, path, type(err).__name__)
        return None, "Tidak dapat terhubung ke layanan WhatsApp Gateway di server."


def wa_pastikan_device():
    """Pastikan device ID terdaftar di GoWA."""
    _, _, dev = _wa_config()
    resp, err = _wa_req("GET", "/devices", with_device=False)
    if resp is None:
        return False, err
    try:
        data = resp.json()
    except Exception:
        return False, f"Respons WhatsApp Gateway tidak valid ({resp.status_code})."
    results = data.get("results") or []
    if any(d.get("id") == dev for d in results):
        return True, results
    r2, err2 = _wa_req("POST", "/devices", with_device=False, json={"device_id": dev})
    if r2 is None:
        return False, err2
    if r2.ok:
        return True, [{"id": dev, "state": "disconnected"}]
    return False, f"Gagal mendaftarkan perangkat WhatsApp ({r2.status_code})."


def wa_status():
    """Ambil status koneksi perangkat WhatsApp Gateway untuk halaman Admin."""
    url, _, dev = _wa_config()
    if not url:
        return {"terkonfigurasi": False, "terhubung": False, "state": "unconfigured", "jid": "", "error": "WA_GATEWAY_URL belum diatur."}
    ok, info = wa_pastikan_device()
    if not ok:
        return {"terkonfigurasi": True, "terhubung": False, "state": "error", "jid": "", "error": info}
    dev_info = next((d for d in info if d.get("id") == dev), {})
    state = (dev_info.get("state") or "disconnected").lower()
    jid = dev_info.get("jid") or ""
    # Cek juga /app/devices untuk detail JID bila sudah login
    r_app, _ = _wa_req("GET", "/app/devices")
    if r_app is not None and r_app.ok:
        try:
            res = (r_app.json().get("results") or [{}])[0]
            jid = res.get("jid") or jid
        except Exception:
            pass
    terhubung = bool(jid) or state == "logged_in"
    return {"terkonfigurasi": True, "terhubung": terhubung, "state": state, "jid": jid, "device_id": dev, "error": ""}


def wa_ambil_qr():
    """Minta QR Code login baru dari GoWA sebagai data URI PNG (base64)."""
    ok, err = wa_pastikan_device()
    if not ok:
        return None, 0, err
    resp, req_err = _wa_req("GET", "/app/login")
    if resp is None:
        return None, 0, req_err
    try:
        data = resp.json()
    except Exception:
        return None, 0, f"Respons QR tidak valid ({resp.status_code})."
    if not resp.ok:
        return None, 0, data.get("message") or f"Gagal membuat QR ({resp.status_code})."
    res = data.get("results") or {}
    qr_link = res.get("qr_link") or ""
    durasi = int(res.get("qr_duration") or 30)
    if not qr_link:
        return None, 0, "QR Code belum tersedia (mungkin perangkat sudah terhubung)."
    parsed = urlparse(qr_link)
    rel_path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
    img_resp, img_err = _wa_req("GET", rel_path, with_device=False)
    if img_resp is None or not img_resp.ok:
        return None, 0, img_err or f"Gagal mengunduh gambar QR ({img_resp.status_code if img_resp else '-'})."
    b64 = base64.b64encode(img_resp.content).decode("ascii")
    return f"data:image/png;base64,{b64}", durasi, ""


def wa_pair_code(raw_hp):
    """Minta kode pairing 8 karakter untuk menautkan WhatsApp tanpa scan kamera."""
    try:
        hp = normalisasi_hp(raw_hp)
    except ValueError as err:
        return "", str(err)
    ok, err = wa_pastikan_device()
    if not ok:
        return "", err
    resp, req_err = _wa_req("GET", "/app/login-with-code", params={"phone": hp})
    if resp is None:
        return "", req_err
    try:
        data = resp.json()
    except Exception:
        return "", f"Respons pair code tidak valid ({resp.status_code})."
    if not resp.ok:
        return "", data.get("message") or f"Gagal membuat kode pairing ({resp.status_code})."
    code = (data.get("results") or {}).get("pair_code") or ""
    return code, "" if code else "Kode pairing tidak tersedia."


def wa_logout():
    resp, req_err = _wa_req("GET", "/app/logout")
    if resp is None:
        return False, req_err
    if resp.ok:
        return True, "Perangkat WhatsApp diputuskan."
    return False, f"Gagal memutus perangkat ({resp.status_code})."


def kirim_sms(hp_normal, pesan):
    """Kirim pesan OTP ke nomor HP via WhatsApp Gateway / SMS Gateway."""
    prov = sms_provider_aktif()
    if not prov:
        return False, "Layanan OTP belum dikonfigurasi oleh Admin LSP. Gunakan Masuk dengan Google/Email atau hubungi sekretariat."

    if prov == "console":
        log.info("[OTP-CONSOLE] ke=%s pesan=%s", samarkan_hp(hp_normal), pesan)
        return True, "console"

    if prov == "whatsapp":
        url, _, _ = _wa_config()
        if not url:
            return False, "Layanan WhatsApp Gateway belum dikonfigurasi oleh Admin LSP."
        resp, err = _wa_req("POST", "/send/message", json={"phone": hp_normal, "message": pesan})
        if resp is None:
            return False, "Gangguan koneksi ke WhatsApp Gateway. Coba lagi atau gunakan Google/Email."
        try:
            data = resp.json()
        except Exception:
            data = {}
        if resp.ok and data.get("code") == "SUCCESS":
            return True, "whatsapp"
        code = str(data.get("code") or "")
        msg_srv = str(data.get("message") or "")
        log.warning("WA Gateway send gagal (%s): %s %s", resp.status_code, code, msg_srv)
        if code == "AUTHENTICATION_ERROR" or "not connect" in msg_srv.lower():
            return False, "WhatsApp Gateway LSP belum terhubung. Admin LSP perlu scan QR di menu WhatsApp OTP."
        if "not registered" in msg_srv.lower() or "on whatsapp" in msg_srv.lower():
            return False, "Nomor ini belum terdaftar di WhatsApp. Pastikan nomor WhatsApp aktif Anda sudah benar."
        return False, "Gagal mengirim kode OTP ke WhatsApp. Periksa nomor atau coba beberapa saat lagi."

    if prov == "zenziva":
        userkey = getattr(settings, "SMS_ZENZIVA_USERKEY", "")
        passkey = getattr(settings, "SMS_ZENZIVA_PASSKEY", "")
        endpoint = getattr(settings, "SMS_ZENZIVA_ENDPOINT", "https://console.zenziva.net/reguler/api/sendsms/")
        if not (userkey and passkey):
            return False, "Kredensial SMS Zenziva belum lengkap di konfigurasi server."
        try:
            resp = requests.post(
                endpoint,
                data={
                    "userkey": userkey,
                    "passkey": passkey,
                    "to": format_hp_lokal(hp_normal),
                    "message": pesan,
                },
                timeout=15,
            )
            data = resp.json() if "json" in resp.headers.get("content-type", "").lower() else {}
            status_val = str(data.get("status", "")).strip()
            if resp.ok and (status_val in ("1", "0", "") or "success" in str(data).lower()):
                if status_val and status_val not in ("1", "0"):
                    return False, f"Gagal mengirim SMS OTP ({data.get('text') or status_val})."
                return True, "zenziva"
            return False, f"Gagal mengirim SMS OTP ({data.get('text') or resp.status_code})."
        except requests.RequestException as err:
            log.warning("SMS Zenziva error ke %s: %s", samarkan_hp(hp_normal), type(err).__name__)
            return False, "Gangguan koneksi ke layanan SMS Zenziva. Coba beberapa saat lagi."

    if prov == "twilio":
        sid = getattr(settings, "TWILIO_ACCOUNT_SID", "")
        token = getattr(settings, "TWILIO_AUTH_TOKEN", "")
        sender = getattr(settings, "TWILIO_FROM_NUMBER", "")
        if not (sid and token and sender):
            return False, "Kredensial SMS Twilio belum lengkap di konfigurasi server."
        try:
            resp = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                auth=(sid, token),
                data={
                    "To": format_hp_e164(hp_normal),
                    "From": sender,
                    "Body": pesan,
                },
                timeout=15,
            )
            if resp.status_code in (200, 201):
                return True, "twilio"
            log.warning("SMS Twilio error %s", resp.status_code)
            return False, "Gagal mengirim SMS OTP melalui gateway Twilio."
        except requests.RequestException as err:
            log.warning("SMS Twilio error ke %s: %s", samarkan_hp(hp_normal), type(err).__name__)
            return False, "Gangguan koneksi ke layanan SMS Twilio. Coba beberapa saat lagi."

    return False, "Provider OTP tidak dikenali."


def _client_ip(request):
    if not request:
        return None
    fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if fwd:
        return fwd.split(",")[0].strip()[:45]
    return (request.META.get("REMOTE_ADDR") or "")[:45] or None


def buat_dan_kirim_otp(hp_normal, tujuan, request=None):
    """Buat OTP 6 digit dengan proteksi cooldown & rate limit, lalu kirim via WhatsApp/SMS."""
    from .models import KodeOTP

    now = timezone.now()
    cooldown = int(getattr(settings, "OTP_RESEND_COOLDOWN", 60))
    expiry = int(getattr(settings, "OTP_EXPIRY_SECONDS", 300))
    ip = _client_ip(request)

    terbaru = KodeOTP.objects.filter(no_hp=hp_normal, tujuan=tujuan).order_by("-dibuat").first()
    if terbaru:
        selisih = (now - terbaru.dibuat).total_seconds()
        if selisih < cooldown:
            sisa = int(cooldown - selisih) + 1
            return False, f"Tunggu {sisa} detik sebelum meminta kode OTP baru."

    sejam_lalu = now - timedelta(hours=1)
    if KodeOTP.objects.filter(no_hp=hp_normal, dibuat__gte=sejam_lalu).count() >= 5:
        return False, "Batas permintaan OTP untuk nomor ini tercapai (maks. 5 kali/jam). Coba lagi nanti."
    if ip and KodeOTP.objects.filter(ip_address=ip, dibuat__gte=sejam_lalu).count() >= 15:
        return False, "Terlalu banyak permintaan OTP dari perangkat ini. Coba lagi nanti."

    kode = f"{secrets.randbelow(1_000_000):06d}"
    KodeOTP.objects.filter(no_hp=hp_normal, tujuan=tujuan, dipakai_pada__isnull=True).update(kadaluwarsa=now)
    otp_obj = KodeOTP.objects.create(
        no_hp=hp_normal,
        tujuan=tujuan,
        kode_hash=make_password(kode),
        kadaluwarsa=now + timedelta(seconds=expiry),
        ip_address=ip,
    )

    menit = max(1, expiry // 60)
    label_tujuan = {"daftar": "Pendaftaran Akun", "masuk": "Masuk Portal", "reset": "Reset Kata Sandi"}.get(tujuan, "Verifikasi")
    if sms_provider_aktif() == "whatsapp":
        pesan = (
            f"*Portal LSP P2 BPVP Belitung*\n"
            f"Kode OTP ({label_tujuan}): *{kode}*\n"
            f"Berlaku {menit} menit. Jangan bagikan kode ini kepada siapa pun."
        )
    else:
        pesan = f"Kode OTP Portal LSP P2 BPVP Belitung: {kode}. Berlaku {menit} menit. Jangan bagikan ke siapa pun."

    ok, ket = kirim_sms(hp_normal, pesan)
    if not ok:
        otp_obj.delete()
        return False, ket
    return True, f"Kode OTP 6 digit telah dikirim via {kanal_label()} ke {samarkan_hp(hp_normal)}."


def verifikasi_otp(hp_normal, tujuan, kode_input):
    """Verifikasi kode OTP 6 digit untuk nomor HP & tujuan tertentu."""
    from .models import KodeOTP

    kode_bersih = re.sub(r"\s+", "", str(kode_input or "").strip())
    if not (kode_bersih.isdigit() and len(kode_bersih) == 6):
        return False, "Masukkan 6 digit kode OTP berupa angka."

    now = timezone.now()
    maks = int(getattr(settings, "OTP_MAX_ATTEMPTS", 5))
    otp_obj = KodeOTP.objects.filter(
        no_hp=hp_normal, tujuan=tujuan, dipakai_pada__isnull=True
    ).order_by("-dibuat").first()

    if not otp_obj:
        return False, "Kode OTP tidak ditemukan. Silakan minta kode OTP baru."
    if otp_obj.kadaluwarsa <= now:
        return False, "Kode OTP sudah kedaluwarsa. Silakan kirim ulang kode OTP."
    if otp_obj.percobaan >= maks:
        return False, "Batas percobaan kode OTP habis. Silakan minta kode OTP baru."

    otp_obj.percobaan += 1
    if check_password(kode_bersih, otp_obj.kode_hash):
        otp_obj.dipakai_pada = now
        otp_obj.save(update_fields=["percobaan", "dipakai_pada"])
        return True, "OK"

    otp_obj.save(update_fields=["percobaan"])
    if otp_obj.percobaan >= maks:
        return False, "Kode OTP salah terlalu banyak kali. Silakan minta kode OTP baru."
    sisa = maks - otp_obj.percobaan
    return False, f"Kode OTP tidak sesuai. Sisa percobaan: {sisa}."
