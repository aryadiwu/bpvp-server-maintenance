from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Admin Portal LSP P2 BPVP Belitung"
admin.site.site_title = "Portal LSP"
admin.site.index_title = "Data master & pengguna"

urlpatterns = [
    path("kelola/", admin.site.urls),
    path("", include("lsp.urls")),
    path("akun/", include("allauth.urls")),
]
