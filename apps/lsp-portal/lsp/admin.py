from django.contrib import admin

from .models import APL02, Aduan, AkunHP, AsesmenUnit, BuktiAsesmen, Elemen, Keputusan, KodeOTP, Persyaratan, Petugas, TUK, Dokumen, Jadwal, LogAkses, Pendaftaran, ProfilAsesi, ProfilAsesor, Skema, TokenPendaftaran, Unit, peran_user


class AsesmenInline(admin.TabularInline):
    model = AsesmenUnit
    extra = 0


class UnitInline(admin.TabularInline):
    model = Unit
    extra = 0


class PersyaratanInline(admin.TabularInline):
    model = Persyaratan
    extra = 0


@admin.register(Skema)
class SkemaAdmin(admin.ModelAdmin):
    list_display = ("urutan", "nama", "nomor", "jenis", "aktif", "n_unit", "muk_perlu_diperiksa")
    list_editable = ("aktif",)
    inlines = [UnitInline, PersyaratanInline]

    def n_unit(self, obj):
        return obj.unit.count()
    n_unit.short_description = "Unit"


class TokenInline(admin.TabularInline):
    model = TokenPendaftaran
    extra = 0
    fields = ("kode", "pendaftaran", "digunakan_pada")
    readonly_fields = ("kode", "pendaftaran", "digunakan_pada")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Jadwal)
class JadwalAdmin(admin.ModelAdmin):
    list_display = ("skema", "mulai", "selesai", "tuk", "kuota", "terisi", "token_tersisa", "status", "publik")
    list_filter = ("status", "publik", "skema")
    filter_horizontal = ("asesor",)
    actions = ("generate_16_token",)

    def get_inlines(self, request, obj=None):
        if obj and (request.user.is_superuser or peran_user(request.user) == "admin"):
            return [TokenInline]
        return []

    def token_tersisa(self, obj):
        tot = obj.token_pendaftaran.count()
        free = obj.token_pendaftaran.filter(pendaftaran__isnull=True).count()
        return f"{free}/{tot}"
    token_tersisa.short_description = "Token tersedia"

    @admin.action(description="Generate 16 token pendaftaran tambahan")
    def generate_16_token(self, request, queryset):
        if not (request.user.is_superuser or peran_user(request.user) == "admin"):
            return
        for j in queryset:
            j.buat_token(16)


@admin.register(TokenPendaftaran)
class TokenPendaftaranAdmin(admin.ModelAdmin):
    list_display = ("kode", "jadwal", "pendaftaran", "digunakan_pada", "dibuat")
    list_filter = ("jadwal", ("pendaftaran", admin.EmptyFieldListFilter))
    search_fields = ("kode", "pendaftaran__asesi__nama_lengkap")
    readonly_fields = ("jadwal", "kode", "pendaftaran", "dibuat", "digunakan_pada")

    def _is_admin_lsp(self, request):
        return request.user.is_authenticated and (request.user.is_superuser or peran_user(request.user) == "admin")

    def has_module_permission(self, request):
        return self._is_admin_lsp(request)

    def has_view_permission(self, request, obj=None):
        return self._is_admin_lsp(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return self._is_admin_lsp(request)


@admin.register(ProfilAsesor)
class ProfilAsesorAdmin(admin.ModelAdmin):
    list_display = ("__str__", "no_met", "berlaku_sampai")
    filter_horizontal = ("skema",)


@admin.register(ProfilAsesi)
class ProfilAsesiAdmin(admin.ModelAdmin):
    list_display = ("nama_lengkap", "nik_tersamar", "telepon", "pendidikan")
    search_fields = ("nama_lengkap", "user__email")
    exclude = ("nik",)          # NIK lengkap hanya di halaman verifikasi (tercatat di log akses)
    readonly_fields = ("nik_tersamar", "setuju_data")


@admin.register(Pendaftaran)
class PendaftaranAdmin(admin.ModelAdmin):
    list_display = ("asesi", "jadwal", "status", "rekomendasi_apl02", "asesor", "diajukan")
    list_filter = ("status", "jadwal__skema")
    inlines = [AsesmenInline]


admin.site.register(TUK)
admin.site.register(Dokumen, list_display=("asesi", "jenis", "status", "diunggah"), list_filter=("status", "jenis"))
admin.site.register(APL02, list_display=("pendaftaran", "unit", "kompeten"))
admin.site.register(LogAkses, list_display=("waktu", "user", "aksi", "objek"), list_filter=("aksi",))


@admin.register(Keputusan)
class KeputusanAdmin(admin.ModelAdmin):
    list_display = ("pendaftaran", "hasil", "tanggal", "no_sertifikat", "diputuskan_oleh")
    list_filter = ("hasil",)
    search_fields = ("no_sertifikat", "pendaftaran__asesi__nama_lengkap")


@admin.register(Aduan)
class AduanAdmin(admin.ModelAdmin):
    list_display = ("dibuat", "jenis", "pengaju", "status")
    list_filter = ("jenis", "status")


admin.site.register(BuktiAsesmen)


@admin.register(Elemen)
class ElemenAdmin(admin.ModelAdmin):
    list_display = ("unit", "urutan", "judul")
    list_filter = ("unit__skema",)
    search_fields = ("judul", "unit__kode")


admin.site.register(Petugas)


@admin.register(AkunHP)
class AkunHPAdmin(admin.ModelAdmin):
    list_display = ("tampil_lokal", "user", "terverifikasi", "dibuat")
    search_fields = ("no_hp", "user__username", "user__first_name", "user__last_name")
    list_filter = ("terverifikasi",)


@admin.register(KodeOTP)
class KodeOTPAdmin(admin.ModelAdmin):
    list_display = ("no_hp", "tujuan", "percobaan", "dibuat", "kadaluwarsa", "dipakai_pada")
    list_filter = ("tujuan",)
    readonly_fields = ("no_hp", "tujuan", "percobaan", "dibuat", "kadaluwarsa", "dipakai_pada", "ip_address")
    exclude = ("kode_hash",)

    def has_add_permission(self, request):
        return False
