"""Backend autentikasi tambahan: memungkinkan login menggunakan No. HP + Kata Sandi."""
from django.contrib.auth.backends import ModelBackend

from .models import AkunHP
from .sms import normalisasi_hp


class NoHPBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        login_val = username or kwargs.get("email") or kwargs.get("login")
        if not login_val or not password:
            return None
        try:
            hp = normalisasi_hp(login_val)
        except ValueError:
            return None
        akun = AkunHP.objects.select_related("user").filter(no_hp=hp, terverifikasi=True).first()
        if not akun:
            return None
        user = akun.user
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
