"""Pendaftaran akun: siapa pun yang mendaftar sendiri (email atau Google) menjadi ASESI. Asesor/admin dibuat admin."""
from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib.auth.models import Group


def _jadikan_asesi(user):
    if not user.is_staff and not user.groups.exists():
        user.groups.add(Group.objects.get_or_create(name="asesi")[0])


class AkunAdapter(DefaultAccountAdapter):
    def save_user(self, request, user, form, commit=True):
        user = super().save_user(request, user, form, commit)
        _jadikan_asesi(user)
        return user


class SosialAdapter(DefaultSocialAccountAdapter):
    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        _jadikan_asesi(user)
        return user

    def is_auto_signup_allowed(self, request, sociallogin):
        return True
