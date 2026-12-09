from .models import peran_user


def peran(request):
    return {"peran": peran_user(request.user)}
