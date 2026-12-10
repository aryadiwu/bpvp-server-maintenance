"""Login/daftar/reset kata sandi dalam pop-up di website LSP (iframe). Hanya boleh dibingkai oleh lsp.bpvpbelitung.my.id."""
from allauth.account import app_settings as account_settings
from allauth.account.forms import LoginForm, SignupForm
from allauth.account.utils import complete_signup, perform_login
from django.conf import settings
from django.shortcuts import render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.clickjacking import xframe_options_exempt

from .otp_views import proses_daftar_hp, proses_masuk_hp, proses_reset_hp

SELESAI = "/akun/popup-selesai/"


def _bingkai(resp):
    resp["Content-Security-Policy"] = "frame-ancestors 'self' " + " ".join(settings.POPUP_FRAME_ANCESTORS)
    return resp


def _simpan_tujuan(request):
    nxt = request.GET.get("next", "")
    if nxt.startswith("/") and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        request.session["popup_next"] = nxt


@xframe_options_exempt
def popup(request):
    _simpan_tujuan(request)
    if request.user.is_authenticated:            # sudah masuk → langsung ke tujuan
        return popup_selesai(request)
    mode = request.POST.get("mode") or request.GET.get("mode", "masuk")
    if mode not in ("masuk", "masuk_otp", "daftar_hp", "daftar", "reset_hp"):
        mode = "masuk"
    login_form, signup_form = LoginForm(request=request), SignupForm()
    hp_daftar_ctx = proses_daftar_hp(request) if mode == "daftar_hp" else {"step": 1, "error": "", "info": ""}
    hp_masuk_ctx = proses_masuk_hp(request) if mode == "masuk_otp" else {"step": 1, "error": "", "info": ""}
    hp_reset_ctx = proses_reset_hp(request) if mode == "reset_hp" else {"step": 1, "error": "", "info": ""}

    if request.method == "POST":
        if mode == "masuk":
            login_form = LoginForm(request.POST, request=request)
            if login_form.is_valid():
                return _bingkai(login_form.login(request, redirect_url=SELESAI))
        elif mode == "daftar":
            signup_form = SignupForm(request.POST)
            if signup_form.is_valid():
                user = signup_form.save(request)
                return _bingkai(complete_signup(request, user, account_settings.EMAIL_VERIFICATION, SELESAI))
        elif mode == "daftar_hp":
            hp_daftar_ctx = proses_daftar_hp(request, request.POST)
            if hp_daftar_ctx.get("user"):
                return _bingkai(perform_login(
                    request,
                    hp_daftar_ctx["user"],
                    email_verification="none",
                    redirect_url=SELESAI,
                    signup=True,
                ))
        elif mode == "masuk_otp":
            hp_masuk_ctx = proses_masuk_hp(request, request.POST)
            if hp_masuk_ctx.get("user"):
                return _bingkai(perform_login(
                    request,
                    hp_masuk_ctx["user"],
                    email_verification="none",
                    redirect_url=SELESAI,
                ))
        elif mode == "reset_hp":
            hp_reset_ctx = proses_reset_hp(request, request.POST)
            if hp_reset_ctx.get("user"):
                return _bingkai(perform_login(
                    request,
                    hp_reset_ctx["user"],
                    email_verification="none",
                    redirect_url=SELESAI,
                ))

    return _bingkai(render(request, "account/popup.html", {
        "mode": mode,
        "login_form": login_form,
        "signup_form": signup_form,
        "hp_daftar": hp_daftar_ctx,
        "hp_masuk": hp_masuk_ctx,
        "hp_reset": hp_reset_ctx,
        "selesai": SELESAI,
    }))


@xframe_options_exempt
def popup_selesai(request):
    """Setelah berhasil: alihkan halaman UTAMA (bukan hanya iframe) ke portal."""
    tujuan = request.session.pop("popup_next", "/")
    if not (tujuan.startswith("/") and url_has_allowed_host_and_scheme(tujuan, allowed_hosts={request.get_host()})):
        tujuan = "/"
    return _bingkai(render(request, "account/popup_selesai.html", {"tujuan": tujuan}))
