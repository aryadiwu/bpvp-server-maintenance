"""Alur pendaftaran, login, dan reset kata sandi menggunakan No. HP/WhatsApp + OTP & panel admin WhatsApp Gateway."""
import re

from allauth.account.utils import perform_login
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from .adapters import _jadikan_asesi
from .models import AkunHP, LogAkses, peran_user
from .sms import (
    buat_dan_kirim_otp,
    format_hp_lokal,
    kanal_label,
    kirim_sms,
    normalisasi_hp,
    samarkan_hp,
    verifikasi_otp,
    wa_ambil_qr,
    wa_logout,
    wa_pair_code,
    wa_status,
)

User = get_user_model()

SESSION_DAFTAR = "otp_hp_daftar"
SESSION_MASUK = "otp_hp_masuk"
SESSION_RESET = "otp_hp_reset"
SESSION_TTL_DETIK = 1800  # 30 menit batas sesi form OTP


def _safe_next(request, default_url=None):
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    if nxt.startswith("/") and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return default_url or reverse("beranda")


def _ambil_sesi(request, key):
    data = request.session.get(key)
    if not isinstance(data, dict):
        return None
    dibuat = data.get("ts", 0)
    if timezone.now().timestamp() - float(dibuat) > SESSION_TTL_DETIK:
        request.session.pop(key, None)
        return None
    return data


def _buat_username_hp(hp_normal):
    base = f"hp_{hp_normal}"
    if not User.objects.filter(username=base).exists():
        return base
    i = 2
    while User.objects.filter(username=f"{base}_{i}").exists():
        i += 1
    return f"{base}_{i}"


def _cari_akun_asesi_hp(raw_hp, pesan_bukan_asesi):
    """Validasi nomor HP dan pastikan tertaut ke akun asesi yang aktif."""
    try:
        hp = normalisasi_hp(raw_hp)
    except ValueError as err:
        return None, None, str(err)

    akun = AkunHP.objects.select_related("user").filter(no_hp=hp, terverifikasi=True).first()
    if not akun or not akun.user.is_active:
        return hp, None, "Nomor HP belum terdaftar. Silakan daftar akun asesi terlebih dahulu."
    if peran_user(akun.user) != "asesi":
        return hp, None, pesan_bukan_asesi
    return hp, akun, ""


def proses_daftar_hp(request, post_data=None):
    """Proses 2 langkah daftar asesi dengan No. HP + OTP + Kata Sandi."""
    sesi = _ambil_sesi(request, SESSION_DAFTAR)
    ctx = {
        "step": 2 if sesi else 1,
        "hp_samaran": samarkan_hp(sesi["no_hp"]) if sesi else "",
        "hp_lokal": format_hp_lokal(sesi["no_hp"]) if sesi else "",
        "nama_val": sesi["nama"] if sesi else "",
        "kanal": kanal_label(),
        "error": "",
        "info": "",
        "user": None,
    }
    if post_data is None:
        return ctx

    aksi = (post_data.get("aksi") or "").strip()
    if aksi == "ganti_hp":
        request.session.pop(SESSION_DAFTAR, None)
        ctx.update({"step": 1, "hp_samaran": "", "hp_lokal": "", "nama_val": ""})
        return ctx

    if aksi == "kirim_ulang":
        if not sesi:
            ctx.update({"step": 1, "error": "Sesi pendaftaran berakhir. Silakan isi data kembali."})
            return ctx
        ok, msg = buat_dan_kirim_otp(sesi["no_hp"], "daftar", request=request)
        if ok:
            ctx["info"] = msg
        else:
            ctx["error"] = msg
        return ctx

    if aksi == "verifikasi" or (sesi and "otp" in post_data):
        if not sesi:
            ctx.update({"step": 1, "error": "Sesi pendaftaran berakhir. Silakan isi data kembali."})
            return ctx
        hp = sesi["no_hp"]
        ok, msg = verifikasi_otp(hp, "daftar", post_data.get("otp", ""))
        if not ok:
            ctx["error"] = msg
            return ctx

        with transaction.atomic():
            if AkunHP.objects.select_for_update().filter(no_hp=hp).exists():
                request.session.pop(SESSION_DAFTAR, None)
                ctx.update({"step": 1, "error": "Nomor HP ini baru saja terdaftar. Silakan masuk."})
                return ctx
            parts = sesi["nama"].split(None, 1)
            first_name = parts[0][:150] if parts else ""
            last_name = parts[1][:150] if len(parts) > 1 else ""
            user = User.objects.create(
                username=_buat_username_hp(hp),
                email="",
                first_name=first_name,
                last_name=last_name,
                password=sesi["pw_hash"],
                is_active=True,
            )
            _jadikan_asesi(user)
            AkunHP.objects.create(user=user, no_hp=hp, terverifikasi=True)
            LogAkses.objects.create(user=user, aksi="daftar_hp_otp", objek=samarkan_hp(hp))

        request.session.pop(SESSION_DAFTAR, None)
        ctx["user"] = user
        return ctx

    nama = " ".join((post_data.get("nama_lengkap") or "").split())
    raw_hp = (post_data.get("no_hp") or "").strip()
    pw1 = post_data.get("password1") or ""
    pw2 = post_data.get("password2") or ""
    ctx.update({"nama_val": nama, "hp_lokal": raw_hp})

    if len(nama) < 3:
        ctx["error"] = "Nama lengkap minimal 3 karakter sesuai KTP."
        return ctx
    try:
        hp = normalisasi_hp(raw_hp)
    except ValueError as err:
        ctx["error"] = str(err)
        return ctx

    if AkunHP.objects.filter(no_hp=hp).exists():
        ctx["error"] = "Nomor HP ini sudah terdaftar. Silakan masuk menggunakan No. HP + Kata Sandi atau OTP."
        return ctx
    if pw1 != pw2:
        ctx["error"] = "Konfirmasi kata sandi tidak cocok."
        return ctx
    try:
        validate_password(pw1)
    except ValidationError as err:
        ctx["error"] = " ".join(err.messages)
        return ctx

    ok, msg = buat_dan_kirim_otp(hp, "daftar", request=request)
    if not ok:
        ctx["error"] = msg
        return ctx

    request.session[SESSION_DAFTAR] = {
        "no_hp": hp,
        "nama": nama[:150],
        "pw_hash": make_password(pw1),
        "ts": timezone.now().timestamp(),
    }
    ctx.update({
        "step": 2,
        "hp_samaran": samarkan_hp(hp),
        "hp_lokal": format_hp_lokal(hp),
        "info": msg,
    })
    return ctx


def proses_masuk_hp(request, post_data=None):
    """Proses 2 langkah login asesi dengan No. HP + OTP (tanpa kata sandi)."""
    sesi = _ambil_sesi(request, SESSION_MASUK)
    ctx = {
        "step": 2 if sesi else 1,
        "hp_samaran": samarkan_hp(sesi["no_hp"]) if sesi else "",
        "hp_lokal": format_hp_lokal(sesi["no_hp"]) if sesi else "",
        "kanal": kanal_label(),
        "error": "",
        "info": "",
        "user": None,
    }
    if post_data is None:
        return ctx

    aksi = (post_data.get("aksi") or "").strip()
    if aksi == "ganti_hp":
        request.session.pop(SESSION_MASUK, None)
        ctx.update({"step": 1, "hp_samaran": "", "hp_lokal": ""})
        return ctx

    if aksi == "kirim_ulang":
        if not sesi:
            ctx.update({"step": 1, "error": "Sesi login berakhir. Masukkan nomor HP kembali."})
            return ctx
        ok, msg = buat_dan_kirim_otp(sesi["no_hp"], "masuk", request=request)
        if ok:
            ctx["info"] = msg
        else:
            ctx["error"] = msg
        return ctx

    if aksi == "verifikasi" or (sesi and "otp" in post_data):
        if not sesi:
            ctx.update({"step": 1, "error": "Sesi login berakhir. Masukkan nomor HP kembali."})
            return ctx
        hp = sesi["no_hp"]
        ok, msg = verifikasi_otp(hp, "masuk", post_data.get("otp", ""))
        if not ok:
            ctx["error"] = msg
            return ctx

        akun = AkunHP.objects.select_related("user").filter(no_hp=hp, terverifikasi=True).first()
        if not akun or not akun.user.is_active or peran_user(akun.user) != "asesi":
            request.session.pop(SESSION_MASUK, None)
            ctx.update({"step": 1, "error": "Akun dengan nomor HP ini tidak ditemukan atau tidak valid."})
            return ctx

        request.session.pop(SESSION_MASUK, None)
        LogAkses.objects.create(user=akun.user, aksi="login_hp_otp", objek=samarkan_hp(hp))
        ctx["user"] = akun.user
        return ctx

    raw_hp = (post_data.get("no_hp") or "").strip()
    ctx["hp_lokal"] = raw_hp
    hp, akun, err_msg = _cari_akun_asesi_hp(
        raw_hp,
        "Login OTP khusus untuk asesi. Petugas/asesor silakan masuk dengan username/email & kata sandi.",
    )
    if err_msg:
        ctx["error"] = err_msg
        return ctx

    ok, msg = buat_dan_kirim_otp(hp, "masuk", request=request)
    if not ok:
        ctx["error"] = msg
        return ctx

    request.session[SESSION_MASUK] = {
        "no_hp": hp,
        "ts": timezone.now().timestamp(),
    }
    ctx.update({
        "step": 2,
        "hp_samaran": samarkan_hp(hp),
        "hp_lokal": format_hp_lokal(hp),
        "info": msg,
    })
    return ctx


def proses_reset_hp(request, post_data=None):
    """Proses 2 langkah reset kata sandi asesi dengan No. HP + OTP WhatsApp."""
    sesi = _ambil_sesi(request, SESSION_RESET)
    ctx = {
        "step": 2 if sesi else 1,
        "hp_samaran": samarkan_hp(sesi["no_hp"]) if sesi else "",
        "hp_lokal": format_hp_lokal(sesi["no_hp"]) if sesi else "",
        "kanal": kanal_label(),
        "error": "",
        "info": "",
        "user": None,
    }
    if post_data is None:
        return ctx

    aksi = (post_data.get("aksi") or "").strip()
    if aksi == "ganti_hp":
        request.session.pop(SESSION_RESET, None)
        ctx.update({"step": 1, "hp_samaran": "", "hp_lokal": ""})
        return ctx

    if aksi == "kirim_ulang":
        if not sesi:
            ctx.update({"step": 1, "error": "Sesi reset kata sandi berakhir. Masukkan nomor HP kembali."})
            return ctx
        ok, msg = buat_dan_kirim_otp(sesi["no_hp"], "reset", request=request)
        if ok:
            ctx["info"] = msg
        else:
            ctx["error"] = msg
        return ctx

    if aksi == "verifikasi" or (sesi and "otp" in post_data):
        if not sesi:
            ctx.update({"step": 1, "error": "Sesi reset kata sandi berakhir. Masukkan nomor HP kembali."})
            return ctx
        hp = sesi["no_hp"]
        akun = AkunHP.objects.select_related("user").filter(no_hp=hp, terverifikasi=True).first()
        if not akun or not akun.user.is_active or peran_user(akun.user) != "asesi":
            request.session.pop(SESSION_RESET, None)
            ctx.update({"step": 1, "error": "Akun dengan nomor HP ini tidak ditemukan atau tidak valid."})
            return ctx

        kode_bersih = re.sub(r"\s+", "", str(post_data.get("otp") or "").strip())
        if not (kode_bersih.isdigit() and len(kode_bersih) == 6):
            ctx["error"] = "Masukkan 6 digit kode OTP berupa angka."
            return ctx

        pw1 = post_data.get("password1") or ""
        pw2 = post_data.get("password2") or ""
        if pw1 != pw2:
            ctx["error"] = "Konfirmasi kata sandi baru tidak cocok."
            return ctx
        try:
            validate_password(pw1, user=akun.user)
        except ValidationError as err:
            ctx["error"] = " ".join(err.messages)
            return ctx

        ok, msg = verifikasi_otp(hp, "reset", kode_bersih)
        if not ok:
            ctx["error"] = msg
            return ctx

        with transaction.atomic():
            user = akun.user
            user.set_password(pw1)
            user.save(update_fields=["password"])
            LogAkses.objects.create(user=user, aksi="reset_hp_otp", objek=samarkan_hp(hp))

        request.session.pop(SESSION_RESET, None)
        ctx["user"] = user
        return ctx

    raw_hp = (post_data.get("no_hp") or "").strip()
    ctx["hp_lokal"] = raw_hp
    hp, akun, err_msg = _cari_akun_asesi_hp(
        raw_hp,
        "Reset kata sandi via OTP WhatsApp khusus untuk asesi. Petugas/asesor silakan hubungi Admin LSP.",
    )
    if err_msg:
        ctx["error"] = err_msg
        return ctx

    ok, msg = buat_dan_kirim_otp(hp, "reset", request=request)
    if not ok:
        ctx["error"] = msg
        return ctx

    request.session[SESSION_RESET] = {
        "no_hp": hp,
        "ts": timezone.now().timestamp(),
    }
    ctx.update({
        "step": 2,
        "hp_samaran": samarkan_hp(hp),
        "hp_lokal": format_hp_lokal(hp),
        "info": msg,
    })
    return ctx


def hp_daftar(request):
    """Halaman standalone Daftar Asesi dengan No. HP + OTP."""
    if request.user.is_authenticated:
        return redirect("beranda")
    ctx = proses_daftar_hp(request, request.POST if request.method == "POST" else None)
    if ctx["user"]:
        messages.success(request, "Nomor HP terverifikasi dan akun asesi Anda berhasil dibuat.")
        return perform_login(
            request,
            ctx["user"],
            email_verification="none",
            redirect_url=_safe_next(request),
            signup=True,
        )
    return render(request, "account/hp_daftar.html", {**ctx, "next": _safe_next(request)})


def hp_masuk(request):
    """Halaman standalone Masuk dengan No. HP + OTP."""
    if request.user.is_authenticated:
        return redirect("beranda")
    ctx = proses_masuk_hp(request, request.POST if request.method == "POST" else None)
    if ctx["user"]:
        return perform_login(
            request,
            ctx["user"],
            email_verification="none",
            redirect_url=_safe_next(request),
        )
    return render(request, "account/hp_masuk.html", {**ctx, "next": _safe_next(request)})


def hp_reset(request):
    """Halaman standalone Lupa Kata Sandi dengan No. HP + OTP WhatsApp."""
    if request.user.is_authenticated:
        return redirect("beranda")
    ctx = proses_reset_hp(request, request.POST if request.method == "POST" else None)
    if ctx["user"]:
        messages.success(request, "Kata sandi berhasil diperbarui dan Anda telah masuk ke Portal.")
        return perform_login(
            request,
            ctx["user"],
            email_verification="none",
            redirect_url=_safe_next(request),
        )
    return render(request, "account/hp_reset.html", {**ctx, "next": _safe_next(request)})


@login_required
def wa_gateway(request):
    """Panel Admin LSP untuk menautkan WhatsApp Gateway (QR / Kode Pairing) & uji kirim OTP."""
    if peran_user(request.user) != "admin":
        raise PermissionDenied
    qr_data, qr_durasi, pair_code, no_wa_val, no_uji_val = "", 0, "", "", ""
    if request.method == "POST":
        aksi = request.POST.get("aksi") or ""
        if aksi == "tampilkan_qr":
            qr_data, qr_durasi, err = wa_ambil_qr()
            if err:
                messages.error(request, err)
        elif aksi == "pair_code":
            no_wa_val = (request.POST.get("no_wa") or "").strip()
            pair_code, err = wa_pair_code(no_wa_val)
            if err:
                messages.error(request, err)
            else:
                messages.success(request, "Masukkan kode pairing berikut di WhatsApp -> Perangkat Tertaut -> Tautkan dengan nomor telepon.")
        elif aksi == "uji_kirim":
            no_uji_val = (request.POST.get("no_uji") or "").strip()
            try:
                hp = normalisasi_hp(no_uji_val)
                ok, ket = kirim_sms(hp, "*Portal LSP P2 BPVP Belitung*\nUji coba koneksi WhatsApp Gateway OTP berhasil.")
                if ok:
                    messages.success(request, f"Pesan uji coba terkirim ke {samarkan_hp(hp)}.")
                else:
                    messages.error(request, ket)
            except ValueError as err:
                messages.error(request, str(err))
        elif aksi == "logout_wa":
            ok, msg = wa_logout()
            if ok:
                LogAkses.objects.create(user=request.user, aksi="wa_logout", objek="lsp-otp")
                messages.success(request, msg)
            else:
                messages.error(request, msg)

    st = wa_status()
    return render(request, "lsp/wa_gateway.html", {
        "st": st,
        "qr_data": qr_data,
        "qr_durasi": qr_durasi,
        "pair_code": pair_code,
        "no_wa_val": no_wa_val,
        "no_uji_val": no_uji_val,
    })
